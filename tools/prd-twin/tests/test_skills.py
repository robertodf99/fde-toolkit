"""Packaging contracts and executable examples, not an LLM quality evaluation."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import jsonschema
import yaml

MODULE = Path(__file__).resolve().parents[1]
SKILLS = MODULE / 'skills'
FIXTURES = MODULE / 'tests/fixtures'


class SkillPackagingTests(unittest.TestCase):
    def test_skill_metadata_links_and_privacy(self):
        for name in ('prd-twin-index', 'prd-twin-update'):
            with self.subTest(skill=name):
                root = SKILLS / name
                self.assertTrue((root / 'SKILL.md').is_file(), name)
                content = (root / 'SKILL.md').read_text()
                frontmatter = yaml.safe_load(content.split('---', 2)[1])
                self.assertEqual(frontmatter['name'], name)
                self.assertTrue(frontmatter['description'].startswith('Use when'))
                metadata = yaml.safe_load((root / 'agents/openai.yaml').read_text())
                self.assertIn('$' + name, metadata['interface']['default_prompt'])
                for path in root.rglob('*'):
                    if not path.is_file():
                        continue
                    text = path.read_text()
                    self.assertNotRegex(text, r'/Users/|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')
                    for term in os.environ.get('PRD_TWIN_PRIVATE_TERMS', '').split(','):
                        if term.strip():
                            self.assertNotIn(term.strip().lower(), text.lower())
                    if path.suffix == '.md':
                        for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', text):
                            if '://' not in link and not link.startswith('#'):
                                self.assertTrue((path.parent / link.split('#')[0]).exists(), link)

    def test_catalog_matches_closed_schema_and_fixture(self):
        template = SKILLS / 'prd-twin-index/references/profile.yaml'
        self.assertTrue(template.is_file())
        profile = yaml.safe_load(template.read_text())
        schema = json.loads((MODULE / 'src/prd_twin/schemas/profile.schema.json').read_text())
        jsonschema.validate(profile, schema)
        fixture = yaml.safe_load((FIXTURES / 'skill-repo/.prd-twin/profile.yaml').read_text())
        self.assertEqual(profile['node_kinds'], fixture['node_kinds'])
        self.assertEqual(profile['relation_kinds'], fixture['relation_kinds'])
        rows = re.findall(r'^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|',
                          template.with_name('kinds.md').read_text(), re.MULTILINE)
        catalog = dict(rows)
        self.assertEqual(len(rows), len(catalog), 'Duplicate catalog names')
        self.assertEqual(catalog, {name: mapping['core'] for name, mapping in profile['node_kinds'].items()})
        for name, mapping in profile['relation_kinds'].items():
            self.assertEqual(name, mapping['core'])


class SkillFixtureTests(unittest.TestCase):
    def cli(self, root, *args):
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', *args, '--root', str(root)],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_bootstrap_expected_manifest_and_outputs(self):
        source = FIXTURES / 'skill-repo'
        self.assertTrue((source / '.prd-twin/requirements.yaml').is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            self.cli(root, 'check', '--strict')
            self.assertIn('{"orders"}:::Entrypoint', self.cli(root, 'export', '--mermaid', '--requirement', 'F1'))
            output = Path(self.cli(root, 'view').strip())
            self.assertTrue(output.is_file())

    def test_bootstrap_realizations_include_written_stores_and_exclude_deployables(self):
        root = FIXTURES / 'skill-repo/.prd-twin'
        requirements = yaml.safe_load((root / 'requirements.yaml').read_text())
        self.assertEqual({r['id']: r['realized_by'] for r in requirements['requirements']}, {
            'F1': ['api.order-service', 'api.orders', 'data.jobs', 'data.orders'],
            'UC06': ['data.jobs', 'data.orders', 'external.model', 'worker.classify',
                     'worker.enrichment', 'worker.jobs'],
            'M3.R1': ['api.audit', 'data.orders'],
        })

    def test_incremental_nodes_and_relations_use_bootstrap_order(self):
        root = FIXTURES / 'skill-repo-update/expected/.prd-twin/components'
        for path in root.glob('*.yaml'):
            with self.subTest(path=path.name):
                domain = yaml.safe_load(path.read_text())
                ids = [node['id'] for node in domain['nodes']]
                self.assertEqual(ids, sorted(ids))
                relations = [(r['from'], r['kind'], r['to']) for r in domain['relations']]
                self.assertEqual(relations, sorted(relations))

    def test_incremental_example_patch_preserves_unrelated_files(self):
        source = FIXTURES / 'skill-repo'
        update = FIXTURES / 'skill-repo-update'
        self.assertTrue((update / 'feature.diff').is_file())
        self.assertTrue((update / 'twin.diff').is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            before = {p.relative_to(root): p.read_bytes() for p in (root / '.prd-twin').rglob('*.yaml')}
            for name in ('feature.diff', 'twin.diff'):
                result = subprocess.run(['git', 'apply', str(update / name)], cwd=root,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.cli(root, 'check', '--strict')
            expected = update / 'expected/.prd-twin'
            self.assertTrue(expected.is_dir())
            actual_paths = {p.relative_to(root / '.prd-twin') for p in (root / '.prd-twin').rglob('*.yaml')}
            self.assertEqual(actual_paths, {p.relative_to(expected) for p in expected.rglob('*.yaml')})
            changed = set()
            for path, content in before.items():
                if (root / path).read_bytes() != content:
                    changed.add(str(path))
            self.assertEqual(changed, {'.prd-twin/requirements.yaml', '.prd-twin/components/api.yaml'})
            for path in expected.rglob('*.yaml'):
                self.assertEqual(path.read_bytes(), (root / '.prd-twin' / path.relative_to(expected)).read_bytes())
            diagram = self.cli(root, 'export', '--mermaid', '--requirement', 'F1')
            self.assertIn('("confirmation"):::Component', diagram)
