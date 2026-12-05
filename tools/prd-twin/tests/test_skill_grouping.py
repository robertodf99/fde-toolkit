"""Generated acceptance manifests for skill grouping, not a discovery engine."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

from prd_twin.model import load_model
from test_skills import FIXTURES, SKILLS, SkillCliMixin


class GroupingFixtureTests(SkillCliMixin, unittest.TestCase):
    def test_owner_limit_flat_directory_and_legacy_siblings(self):
        cases = yaml.safe_load((FIXTURES / 'skill-grouping.yaml').read_text())['cases']
        catalog = (SKILLS / 'prd-twin-index/references/kinds.md').read_text()
        self.assertIn('more than **40 eligible Components**', catalog)
        update = (SKILLS / 'prd-twin-update/SKILL.md').read_text()
        self.assertIn('If existing siblings are ungrouped, add the new node ungrouped', update)
        for case in cases:
            with self.subTest(case=case['name']), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                manifest = root / '.prd-twin'
                (manifest / 'components').mkdir(parents=True)
                shutil.copyfile(SKILLS / 'prd-twin-index/references/profile.yaml', manifest / 'profile.yaml')
                (manifest / 'requirements.yaml').write_text('version: 1\n')
                paths = []
                for owner, count in case['directories'].items():
                    for index in range(count):
                        path = 'services/{}/worker_{:02}.py'.format(owner, index)
                        source = root / path
                        source.parent.mkdir(parents=True, exist_ok=True)
                        source.write_text('def run():\n    return {}\n'.format(index))
                        paths.append(path)
                for index in range(case['excluded_helpers']):
                    source = root / 'helpers' / 'format_{}.py'.format(index)
                    source.parent.mkdir(exist_ok=True)
                    source.write_text('def format_value(value):\n    return str(value)\n')
                (root / 'entry.py').write_text('\n'.join(
                    'from {} import run as service_{}'.format(path[:-3].replace('/', '.'), index)
                    for index, path in enumerate(paths)) + '\n\ndef entry():\n' + '\n'.join(
                    '    service_{}()'.format(index) for index in range(len(paths))) + '\n')
                members = {}
                for path in paths:
                    source = Path(path)
                    grouped = case['expected_layout'] in ('directories', 'mixed') and source.parent.name not in case.get('ungrouped_directories', [])
                    slug = source.parent.name if grouped else (
                        source.parent.name + '-' + source.stem.replace('_', '-'))
                    members.setdefault('api.' + slug, []).append(path)

                def write_manifest(selected):
                    nodes = [dict(id='api.api', kind='service', name='api', description='Deploy the synthetic service.'),
                             dict(id='api.entry', kind='router', name='entry', description='Invoke service operations.', paths=['entry.py'])]
                    relations = [{'from': 'api.entry', 'kind': 'runs_in', 'to': 'api.api'}]
                    for node_id, evidence in selected.items():
                        nodes.append(dict(id=node_id, kind='component', name=node_id.split('.')[1],
                                          description='Perform the evidenced service operations.', paths=evidence))
                        relations.extend([{'from': 'api.entry', 'kind': 'calls', 'to': node_id},
                                          {'from': node_id, 'kind': 'runs_in', 'to': 'api.api'}])
                    data = dict(version=1, domain='api', nodes=sorted(nodes, key=lambda n: n['id']),
                                relations=sorted(relations, key=lambda e: (e['from'], e['kind'], e['to'])))
                    (manifest / 'components/api.yaml').write_text(yaml.safe_dump(data, sort_keys=False))

                before = {}
                if 'existing_ungrouped' in case:
                    old_members = dict(list(members.items())[:case['existing_ungrouped']])
                    write_manifest(old_members)
                    self.cli(root, 'check', '--strict')
                    before = {n.id: n for n in load_model(root).nodes}
                write_manifest(members)
                self.cli(root, 'check', '--strict')
                model = load_model(root)
                components = [n for n in model.nodes if n.core == 'Component']
                self.assertEqual(len(components), case['expected_components'])
                self.assertEqual(sorted(path for n in components for path in n.paths), sorted(paths))
                if case['expected_layout'] == 'directories':
                    self.assertGreater(len(paths), 40)
                    self.assertEqual(len(components), len(case['directories']))
                    self.assertTrue(all(len({Path(p).parent for p in n.paths}) == 1 for n in components))
                    self.assertEqual(case['report'], 'grouped')
                elif case['expected_layout'] == 'mixed':
                    for owner, count in case['directories'].items():
                        owned = [n for n in components if Path(n.paths[0]).parent.name == owner]
                        if owner in case['ungrouped_directories']:
                            self.assertEqual(len(owned), count)
                            self.assertTrue(all(len(n.paths) == 1 for n in owned))
                        else:
                            self.assertEqual(len(owned), 1)
                            self.assertEqual(len(owned[0].paths), count)
                else:
                    self.assertTrue(all(len(n.paths) == 1 for n in components))
                    if case['report'] == 'flat-directory-exception':
                        self.assertEqual(len(case['directories']), 1)
                        self.assertGreater(len(paths), 40)
                    elif case['report'] == 'none':
                        self.assertEqual(len(paths), 40)
                if before:
                    after = {n.id: n for n in model.nodes}
                    self.assertTrue(all(after[node_id] == node for node_id, node in before.items()))
                    self.assertEqual(len(set(after) - set(before)), 1)
                    self.assertEqual(case['report'], 'propose-grouping')

    def test_staged_unknown_endpoint_exits_nonzero_until_domain_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(FIXTURES / 'skill-packages', root)
            domain = root / '.prd-twin/components/services.yaml'
            saved = domain.read_bytes()
            domain.unlink()
            result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'check', '--root', str(root)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Unknown relation endpoint', result.stderr)
            domain.write_bytes(saved)
            self.cli(root, 'check', '--strict')
