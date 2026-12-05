"""Packaging contracts and executable samples, not an LLM quality evaluation."""

import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

import jsonschema
import yaml

from prd_twin.model import load_model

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
                    self.assertNotRegex(text, r'/(?:Users|home)/[^/\s]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')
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
        for directory in ('skill-repo', 'skill-monorepo', 'skill-code-only', 'skill-repo-update/expected',
                          'skill-requirements', 'skill-packages', 'skill-external'):
            fixture = yaml.safe_load((FIXTURES / directory / '.prd-twin/profile.yaml').read_text())
            self.assertEqual(profile['node_kinds'], fixture['node_kinds'], directory)
            self.assertEqual(profile['relation_kinds'], fixture['relation_kinds'], directory)
        self.assertEqual({name for name, mapping in profile['node_kinds'].items()
                          if mapping['core'] == 'DataStore'}, {'database', 'bucket', 'cache'})
        rows = re.findall(r'^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|',
                          template.with_name('kinds.md').read_text(), re.MULTILINE)
        catalog = dict(rows)
        self.assertEqual(len(rows), len(catalog), 'Duplicate catalog names')
        self.assertEqual(catalog, {name: mapping['core'] for name, mapping in profile['node_kinds'].items()})
        for name, mapping in profile['relation_kinds'].items():
            self.assertEqual(name, mapping['core'])


class SkillCliMixin:
    def cli(self, root, *args):
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', *args, '--root', str(root)],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout


class SkillFixtureTests(SkillCliMixin, unittest.TestCase):
    def test_explicit_ids_lead_the_normalized_item_and_have_a_separator(self):
        reference = (SKILLS / 'prd-twin-index/references/requirements.md').read_text()
        pattern = re.search(r'```regex\n([^\n]+)\n```', reference)
        self.assertIsNotNone(pattern, 'Publish the anchored explicit-ID pattern.')
        common_prefixes = {'FR', 'NFR', 'REQ', 'US', 'AC', 'BR'}
        self.assertTrue(all('`' + prefix + '`' in reference for prefix in common_prefixes))
        cases = yaml.safe_load((FIXTURES / 'skill-requirements/id-cases.yaml').read_text())
        for case in cases:
            with self.subTest(item=case['item']):
                match = re.match(pattern.group(1), case['item'])
                candidate = match.group(1) if match else None
                peers = [re.match(pattern.group(1), item) for item in case.get('peers', [])]
                prefix = re.match(r'[A-Z]+', candidate).group() if candidate else None
                established = prefix in common_prefixes or any(
                    peer and re.match(r'[A-Z]+', peer.group(1)).group() == prefix for peer in peers)
                self.assertEqual(candidate if established else None, case['id'])

    def test_requirement_sections_fold_bullets_but_preserve_explicit_items(self):
        root = FIXTURES / 'skill-requirements'
        model = load_model(root)
        self.cli(root, 'check', '--strict')
        documents = {d.id: d.path for d in model.documents}
        self.assertEqual(list(documents.values()), ['docs/01-sections.md', 'docs/02-explicit.md'])
        by_document = {document: [] for document in documents}
        modules = {m.id: m for m in model.modules}
        for requirement in model.requirements:
            by_document[modules[requirement.module].document].append(requirement)
            self.assertEqual(requirement.scope, 'architecture')
            self.assertEqual(requirement.realized_by, ['api.items'])
        self.assertEqual([r.title for r in by_document['PRD-1']], ['Item lifecycle', 'Activity history'])
        self.assertEqual([r.id for r in by_document['PRD-1']], ['M-1.R1', 'M-1.R2'])
        self.assertEqual([m.name for m in model.modules if m.document == 'PRD-1'], ['Requirements'])
        self.assertEqual([r.id for r in by_document['PRD-2']], ['FR-1', 'FR-2', 'AC-1', 'AC-2'])
        self.assertIn('duplicate', by_document['PRD-1'][0].description)
        self.assertIn('newest', by_document['PRD-1'][1].description)
        selection = yaml.safe_load((root / 'selection.yaml').read_text())
        self.assertEqual(selection['confirmed'], list(documents.values()))
        self.assertEqual({d['path'] for d in selection['excluded']},
                         {'docs/feature-guide.md', 'docs/setup.md'})
        for excluded in selection['excluded']:
            self.assertTrue((root / excluded['path']).is_file())
            self.assertTrue(excluded['reason'])
        self.cli(root, 'view')
        self.cli(root, 'export', '--mermaid', '--requirement', 'M-1.R1')

    def test_each_fixture_realization_cites_executable_code_evidence(self):
        root = FIXTURES / 'skill-requirements'
        model = load_model(root)
        report = yaml.safe_load((root / 'bootstrap-report.yaml').read_text())
        self.assertEqual(report['document_counts'], {'PRD-1': 2, 'PRD-2': 4})
        expected = {(r.id, node) for r in model.requirements for node in r.realized_by}
        self.assertEqual({(e['requirement'], e['node']) for e in report['realization_evidence']}, expected)
        api = runpy.run_path(str(root / 'src/items.py'))
        for evidence in report['realization_evidence']:
            self.assertEqual(evidence['path'], 'src/items.py')
            node = next(n for n in model.nodes if n.id == evidence['node'])
            self.assertIn(evidence['path'], node.paths)
            self.assertTrue(callable(api[evidence['symbol']]))
        store, activity = {}, []
        api['create_item'](store, activity, 'item-a', 'Alpha', visible=True)
        api['create_item'](store, activity, 'item-b', 'Beta', visible=False)
        self.assertEqual(api['list_visible_items'](store), [{'key': 'item-a', 'label': 'Alpha'}])
        with self.assertRaises(ValueError):
            api['create_item'](store, activity, 'item-a', 'Duplicate')
        updated = api['update_item'](store, activity, 'item-a', 'Updated')
        self.assertEqual(updated['label'], 'Updated')
        self.assertEqual(api['get_item'](store, 'item-a'), updated)
        with self.assertRaises(KeyError):
            api['get_item'](store, 'absent')
        self.assertEqual([event['action'] for event in api['list_activity'](activity, 'item-a')],
                         ['updated', 'created'])

    def test_confirmed_prd_selection_is_the_document_source_of_truth(self):
        selection_path = FIXTURES / 'skill-repo-selection.yaml'
        self.assertTrue(selection_path.is_file())
        selection = yaml.safe_load(selection_path.read_text())
        source = FIXTURES / 'skill-repo'
        documents = yaml.safe_load((source / '.prd-twin/requirements.yaml').read_text())['documents']
        self.assertEqual([d['path'] for d in documents], selection['confirmed'])
        proposed = {item['path'] for item in selection['proposal']}
        self.assertIn('docs/requirements/README.md', proposed - set(selection['confirmed']))
        for item in selection['proposal'] + selection['excluded']:
            self.assertTrue((source / item['path']).is_file())
            self.assertTrue(item['reason'].strip())
        self.assertFalse({item['path'] for item in selection['excluded']} & set(selection['confirmed']))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            for args in (['git', 'init', '--quiet'], ['git', 'add', '--', '.']):
                result = subprocess.run(args, cwd=root, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            for inputs in selection['explicit_inputs']:
                args = ['git', 'ls-files', '--', *inputs.get('paths', inputs.get('globs', []))]
                result = subprocess.run(args, cwd=root, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(sorted(result.stdout.splitlines()), selection['confirmed'])

    def test_prd_named_tables_stay_in_the_logical_database(self):
        root = FIXTURES / 'skill-repo'
        model = load_model(root)
        stores = {node.id: node.kind for node in model.nodes if node.core == 'DataStore'}
        self.assertEqual(stores, {'data.items': 'database'})
        queue = next(node for node in model.nodes if node.id == 'data.jobs')
        self.assertEqual((queue.kind, queue.core), ('table_queue', 'Queue'))
        self.assertNotIn('data.audit', {node.id for node in model.nodes})

    def test_bootstrap_expected_manifest_and_outputs(self):
        source = FIXTURES / 'skill-repo'
        self.assertTrue((source / '.prd-twin/requirements.yaml').is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            self.cli(root, 'check', '--strict')
            self.assertIn('{"items"}:::Entrypoint', self.cli(root, 'export', '--mermaid', '--requirement', 'FR-1'))
            output = Path(self.cli(root, 'view').strip())
            self.assertTrue(output.is_file())

    def test_bootstrap_realizations_include_written_stores_and_exclude_deployables(self):
        root = FIXTURES / 'skill-repo/.prd-twin'
        requirements = yaml.safe_load((root / 'requirements.yaml').read_text())
        self.assertEqual({r['id']: r['realized_by'] for r in requirements['requirements']}, {
            'FR-1': ['api.item-service', 'api.items', 'data.jobs', 'data.items'],
            'REQ-2': ['data.jobs', 'data.items', 'external.model', 'worker.classify',
                     'worker.enrichment'],
            'M-3.R1': ['api.audit', 'data.items'],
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

    def test_incremental_unsorted_lists_append_and_preserve_existing_order(self):
        source = FIXTURES / 'skill-repo'
        update = FIXTURES / 'skill-repo-update'
        self.assertTrue((update / 'unsorted-api.yaml').is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            target = root / '.prd-twin/components/api.yaml'
            shutil.copyfile(update / 'unsorted-api.yaml', target)
            before_text = target.read_text()
            before = yaml.safe_load(before_text)
            unrelated = {p.relative_to(root): p.read_bytes() for p in (root / '.prd-twin').rglob('*.yaml')
                         if p.name not in ('api.yaml', 'requirements.yaml')}
            for name in ('feature.diff', 'unsorted-twin.diff'):
                result = subprocess.run(['git', 'apply', str(update / name)], cwd=root,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.cli(root, 'check', '--strict')
            after_text = target.read_text()
            after = yaml.safe_load(after_text)
            old_nodes, old_relations = before_text.split('relations:\n', 1)
            new_nodes, new_relations = after_text.split('relations:\n', 1)
            self.assertTrue(new_nodes.startswith(old_nodes))
            self.assertTrue(new_relations.startswith(old_relations))
            self.assertEqual(after['nodes'][:-1], before['nodes'])
            self.assertEqual(after['nodes'][-1]['id'], 'api.confirmation')
            self.assertEqual(after['relations'][:-3], before['relations'])
            self.assertEqual(after['relations'][-3:], [
                {'from': 'api.confirmation', 'to': 'api.api', 'kind': 'runs_in'},
                {'from': 'api.confirmation', 'to': 'data.items', 'kind': 'writes'},
                {'from': 'api.items', 'to': 'api.confirmation', 'kind': 'calls'},
            ])
            for path, content in unrelated.items():
                self.assertEqual((root / path).read_bytes(), content)

    def test_incremental_sample_patch_preserves_unrelated_files(self):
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
            diagram = self.cli(root, 'export', '--mermaid', '--requirement', 'FR-1')
            self.assertIn('("confirmation"):::Component', diagram)


class MonorepoSkillFixtureTests(SkillCliMixin, unittest.TestCase):
    # These are acceptance samples for the skills, not a code-discovery engine.
    def monorepo(self):
        root = FIXTURES / 'skill-monorepo'
        self.assertTrue((root / '.prd-twin/requirements.yaml').is_file())
        return root, load_model(root)

    def test_bootstrap_node_paths_are_sorted_bytewise(self):
        for fixture in ('skill-repo', 'skill-monorepo', 'skill-code-only', 'skill-requirements', 'skill-packages'):
            model = load_model(FIXTURES / fixture)
            for node in model.nodes:
                with self.subTest(fixture=fixture, node=node.id):
                    self.assertEqual(node.paths, sorted(node.paths, key=lambda p: p.encode('utf-8')))

    def test_components_are_trimmed_and_shared_packages_have_no_deployment(self):
        root, model = self.monorepo()
        self.cli(root, 'check', '--strict')
        components = {n.id: n for n in model.nodes if n.core == 'Component'}
        self.assertEqual(set(components), {'api.intake',
                                          'services.processing', 'web.notice-dispatch'})
        realized = {node for r in model.requirements for node in r.realized_by}
        entrypoints = {n.id for n in model.nodes if n.core == 'Entrypoint'}
        direct_calls = {e.to_id for e in model.edges if e.core == 'calls' and e.from_id in entrypoints}
        self.assertTrue(set(components) <= realized | direct_calls)
        self.assertIn('web.notice-dispatch', direct_calls - realized)
        self.assertIn('services.processing', realized - direct_calls)
        for node_id in ('api.intake', 'services.processing'):
            self.assertFalse(any(e.core == 'runs_in' and e.from_id == node_id for e in model.edges))
            node = components[node_id]
            self.assertEqual(node.source_file, '.prd-twin/components/' + node.domain + '.yaml')
        intake_callers = {e.from_id for e in model.edges if e.core == 'calls'
                         and e.to_id == 'api.intake'}
        self.assertEqual(intake_callers, {'jobs.poller', 'web.webhook'})
        excluded = {'item-helper', 'item-utils', 'item-repository', 'item-dto',
                    'item-mapper', 'model-client', 'delivery-client', 'item-formatter', 'item-validator'}
        self.assertFalse(excluded & {n.id.split('.')[-1] for n in model.nodes})
        self.assertTrue(any(e.from_id == 'services.processing' and e.to_id == 'external.model'
                            and e.core == 'calls' for e in model.edges))

    def test_transitive_shared_prompt_and_single_consumer_package_ownership(self):
        root, model = self.monorepo()
        by_id = {node.id: node for node in model.nodes}
        self.assertIn('prompts.extract', by_id)
        prompt = by_id['prompts.extract']
        self.assertEqual(prompt.core, 'Prompt')
        self.assertEqual(prompt.source_file, '.prd-twin/components/prompts.yaml')
        self.assertEqual(prompt.paths, ['prompts/extract.md'])
        self.assertFalse(any(e.core == 'runs_in' and e.from_id == prompt.id for e in model.edges))
        self.assertTrue(any(e.from_id == 'services.processing' and e.to_id == prompt.id
                            and e.core == 'reads' for e in model.edges))
        receipt = by_id['web.notice-dispatch']
        self.assertEqual(receipt.paths, ['packages/notifications/notice-dispatch.ts'])
        self.assertEqual(receipt.source_file, '.prd-twin/components/web.yaml')
        self.assertFalse((root / '.prd-twin/components/notifications.yaml').exists())
        self.assertTrue(any(e.core == 'runs_in' and e.from_id == receipt.id and e.to_id == 'web.web'
                            for e in model.edges))

    def test_deployable_names_and_kind_collisions_keep_semantic_ids(self):
        _, model = self.monorepo()
        self.assertEqual({n.id for n in model.nodes if n.core == 'Deployable'}, {'jobs.jobs', 'web.web'})
        self.assertEqual({n.id: n.core for n in model.nodes if n.domain == 'data'}, {
            'data.assets-bucket': 'DataStore', 'data.assets-database': 'DataStore'})
        self.assertEqual({n.id: n.kind for n in model.nodes if n.domain == 'data'}, {
            'data.assets-bucket': 'bucket', 'data.assets-database': 'database'})
        self.assertFalse(any('packages-' in n.id or 'apps-' in n.id or '${' in n.id or '{{' in n.id
                             for n in model.nodes))
        web = next(n for n in model.nodes if n.id == 'web.web')
        self.assertIn('deploy/environments.yaml', web.paths)
        self.assertIn('apps/frontend/Dockerfile', web.paths)
        # A datastore's own name wins over the web service name in its descriptor.
        self.assertNotIn('data.web', {n.id for n in model.nodes})

    def test_two_documents_for_one_feature_only_prefix_real_requirement_collisions(self):
        _, model = self.monorepo()
        self.assertEqual([d.id for d in model.documents], ['PRD-1', 'PRD-2'])
        self.assertTrue(all(d.title.startswith('Feature-7 ') for d in model.documents))
        self.assertEqual({r.id for r in model.requirements}, {'PRD-1.FR-1', 'FR-2', 'PRD-2.FR-1', 'NFR-1'})
        by_id = {r.id: r for r in model.requirements}
        self.assertIn('web.webhook', by_id['PRD-1.FR-1'].realized_by)
        self.assertFalse({'web.webhook', 'jobs.poller'} & set(by_id['FR-2'].realized_by))
        self.assertFalse(any(node.startswith('data.') for node in by_id['PRD-1.FR-1'].realized_by))
        self.assertTrue({'data.assets-bucket', 'data.assets-database'} <= set(by_id['FR-2'].realized_by))

    def test_new_consumer_reports_ownership_move_and_keeps_existing_siblings(self):
        source = FIXTURES / 'skill-monorepo'
        update = FIXTURES / 'skill-monorepo-update'
        self.assertTrue((update / 'feature.diff').is_file())
        self.assertTrue((update / 'twin.diff').is_file())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(source, root)
            before = load_model(root)
            before_bytes = {p.relative_to(root): p.read_bytes() for p in (root / '.prd-twin').rglob('*.yaml')}
            for name in ('feature.diff', 'twin.diff'):
                result = subprocess.run(['git', 'apply', str(update / name)], cwd=root,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.cli(root, 'check', '--strict')
            after = load_model(root)
            self.assertEqual(after.documents, before.documents)
            before_nodes = {n.id: n for n in before.nodes}
            after_nodes = {n.id: n for n in after.nodes}
            for node_id, node in before_nodes.items():
                self.assertEqual(after_nodes[node_id], node)
            old_edges = {(e.from_id, e.kind, e.to_id) for e in before.edges}
            new_edges = {(e.from_id, e.kind, e.to_id) for e in after.edges}
            self.assertTrue(old_edges <= new_edges)
            self.assertTrue(all(edge[0] in {'jobs.notice-job', 'web.reminder'} for edge in new_edges - old_edges))
            self.assertEqual(set(after_nodes) - set(before_nodes), {'jobs.notice-job', 'web.reminder'})
            self.assertEqual(after_nodes['web.reminder'].source_file, '.prd-twin/components/web.yaml')
            self.assertTrue(any(e.from_id == 'jobs.notice-job' and e.to_id == 'web.notice-dispatch'
                                and e.kind == 'calls' for e in after.edges))
            self.assertFalse((root / '.prd-twin/components/notifications.yaml').exists())
            self.assertFalse(any(e.from_id == 'web.reminder' and e.core == 'runs_in' for e in after.edges))
            changed = {str(path) for path, content in before_bytes.items() if (root / path).read_bytes() != content}
            self.assertEqual(changed, {'.prd-twin/components/jobs.yaml', '.prd-twin/components/web.yaml',
                                       '.prd-twin/requirements.yaml'})
            receipt = before_nodes['web.notice-dispatch']
            # Existing node bytes stay intact even inside a file receiving a sibling.
            original = (source / receipt.source_file).read_text()
            block = original.split('- id: web.notice-dispatch\n', 1)[1].split('- id: ', 1)[0]
            self.assertIn('- id: web.notice-dispatch\n' + block, (root / receipt.source_file).read_text())
            self.assertTrue((update / 'ownership-notes.md').is_file())

    def test_code_only_fixture_has_evidenced_capabilities_and_closed_core_kinds(self):
        root = FIXTURES / 'skill-code-only'
        self.assertTrue((root / '.prd-twin/requirements.yaml').is_file())
        model = load_model(root)
        self.cli(root, 'check', '--strict')
        self.assertEqual((model.documents, model.modules), ([], []))
        self.assertEqual({r.id for r in model.requirements},
                         {'cap.manage-items', 'cap.transfer-items', 'cap.observe-events'})
        interfaces = {
            'cap.manage-items': ['apps/web/routes/items.tsx', 'contracts/Items.sol', 'sdk/src/index.ts'],
            'cap.transfer-items': ['apps/web/routes/items.tsx', 'contracts/Transfers.sol', 'sdk/src/index.ts'],
            'cap.observe-events': ['sdk/src/index.ts'],
        }
        nodes = {node.id: node for node in model.nodes}
        for requirement in model.requirements:
            self.assertEqual(requirement.source, 'inferred')
            self.assertRegex(requirement.id, r'^cap\.[a-z0-9-]+$')
            self.assertTrue(requirement.paths)
            self.assertTrue(requirement.realized_by)
            self.assertIsNone(requirement.module)
            self.assertEqual(requirement.paths, interfaces[requirement.id])
            entrypoints = {node_id for node_id in requirement.realized_by if nodes[node_id].core == 'Entrypoint'}
            expected = {'sdk.public'} if requirement.id == 'cap.observe-events' else {'sdk.public', 'web.items'}
            self.assertEqual(entrypoints, expected)
        kinds = {node.kind for node in model.nodes}
        self.assertTrue({'contract', 'facet', 'frontend', 'library', 'public_api', 'blockchain'} <= kinds)
        for node in model.nodes:
            if node.kind == 'facet':
                self.assertTrue(any(e.from_id == node.id and e.to_id == 'system.system'
                                    and e.kind == 'runs_in' for e in model.edges))
        self.cli(root, 'view')
        self.assertIn('inferred', self.cli(root, 'export', '--mermaid', '--requirement', 'cap.manage-items'))

    def test_published_facade_and_private_package_ownership(self):
        root = FIXTURES / 'skill-packages'
        model = load_model(root)
        self.cli(root, 'check', '--strict')
        nodes = {node.id: node for node in model.nodes}
        self.assertEqual({n.id for n in model.nodes if n.core == 'Deployable'},
                         {'web.web', 'jobs.jobs', 'sdk.sdk'})
        self.assertEqual(nodes['sdk.sdk'].kind, 'library')
        self.assertEqual(nodes['sdk.item-api'].kind, 'public_api')
        self.assertEqual(nodes['sdk.item-api'].name, 'ItemApi')
        self.assertEqual(nodes['services.item-processor'].domain, 'services')
        self.assertEqual(nodes['web.build-notice'].domain, 'web')
        hosting = {(e.from_id, e.to_id) for e in model.edges if e.core == 'runs_in'}
        self.assertIn(('sdk.item-api', 'sdk.sdk'), hosting)
        self.assertIn(('web.build-notice', 'web.web'), hosting)
        self.assertFalse(any(source == 'services.item-processor' for source, _ in hosting))
        callers = {e.from_id for e in model.edges if e.core == 'calls'
                   and e.to_id == 'services.item-processor'}
        self.assertEqual(callers, {'sdk.item-api', 'jobs.sync'})
        facade = (root / 'packages/sdk/src/index.ts').read_text()
        self.assertIn('ItemProcessor as ItemApi', facade)
        self.assertFalse((root / '.prd-twin/components/notices.yaml').exists())
        self.assertFalse(any(n.core == 'DataStore' for n in model.nodes))
        self.assertIn('archive-unused', (root / 'deploy/resources.yaml').read_text())
        for package in ('notices', 'services'):
            manifest = json.loads((root / 'packages' / package / 'package.json').read_text())
            self.assertTrue(manifest['private'])
            self.assertIn('exports', manifest)
            self.assertNotIn('publishConfig', manifest)
        published = json.loads((root / 'packages/sdk/package.json').read_text())
        self.assertFalse(published['private'])
        self.assertEqual(published['publishConfig']['access'], 'public')
        self.cli(root, 'view')
        self.cli(root, 'export', '--mermaid')

    def test_contract_system_factory_type_and_deployed_link_library_boundaries(self):
        root = FIXTURES / 'skill-code-only'
        model = load_model(root)
        self.cli(root, 'check', '--strict')
        contracts = {n.id for n in model.nodes if n.kind == 'contract'}
        self.assertEqual(contracts, {'system.system', 'vault-factory.vault-factory',
                                     'item-vault.item-vault', 'linked-math.linked-math'})
        facets = {n.id for n in model.nodes if n.kind == 'facet'}
        self.assertEqual(facets, {'system.items', 'system.transfers'})
        self.assertTrue(all(any(e.from_id == facet and e.to_id == 'system.system' and e.core == 'runs_in'
                                for e in model.edges) for facet in facets))
        self.assertTrue(any(e.from_id == 'vault-factory.vault-factory' and e.to_id == 'item-vault.item-vault'
                            and e.core == 'calls' for e in model.edges))
        factory = (root / 'contracts/VaultFactory.sol').read_text()
        self.assertEqual(factory.count('new ItemVault('), 2)
        linked = next(n for n in model.nodes if n.id == 'linked-math.linked-math')
        self.assertEqual(linked.core, 'Deployable')
        self.assertIn('library LinkedMath', (root / 'contracts/LinkedMath.sol').read_text())
