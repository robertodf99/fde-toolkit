from pathlib import Path
import tempfile
import unittest

from helpers import copy_example, mutate
from prd_twin.model import load_model, ManifestError
from prd_twin.check import check


class CheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_example(Path(temp.name) / 'repo')

    def issues(self):
        try:
            return check(load_model(self.root))
        except ManifestError as error:
            return error.issues

    def test_example_has_no_errors_or_warnings(self):
        self.assertEqual(self.issues(), [])

    def test_rejects_bad_schema_core_kinds_and_unknown_fields(self):
        for change in [lambda d: d.update(version=2), lambda d: d['node_kinds']['service'].update(core='Class'), lambda d: d.update(extra=True)]:
            with self.subTest(change=change):
                original = (self.root / '.prd-twin/profile.yaml').read_text()
                mutate(self.root, 'profile.yaml', change)
                self.assertTrue(any(i.level == 'error' and i.file.endswith('profile.yaml') for i in self.issues()))
                (self.root / '.prd-twin/profile.yaml').write_text(original)

    def test_rejects_unknown_kinds_relations_and_dangling_endpoints(self):
        cases = [
            (lambda d: d['nodes'][0].update(kind='unknown'), 'Unknown node kind'),
            (lambda d: d['relations'][0].update(kind='unknown'), 'Unknown relation kind'),
            (lambda d: d['relations'][0].update(to='missing'), 'Unknown relation endpoint'),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                path = self.root / '.prd-twin/components/api.yaml'
                original = path.read_text()
                mutate(self.root, 'components/api.yaml', change)
                self.assertTrue(any(message in i.msg for i in self.issues()))
                path.write_text(original)

    def test_rejects_each_dangling_prd_reference(self):
        cases = [
            (lambda d: d['requirements'][0].update(realized_by=['missing']), 'Unknown realized_by'),
            (lambda d: d['requirements'][0].update(module='missing'), 'Unknown module'),
            (lambda d: d['modules'][0].update(document='missing'), 'Unknown document'),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                path = self.root / '.prd-twin/requirements.yaml'
                original = path.read_text()
                mutate(self.root, 'requirements.yaml', change)
                self.assertTrue(any(message in i.msg for i in self.issues()))
                path.write_text(original)

    def test_ids_are_unique_across_files_and_prd_namespaces(self):
        mutate(self.root, 'components/api.yaml', lambda d: d['nodes'][0].update(id='F1'))
        self.assertTrue(any('Duplicate id' in i.msg for i in self.issues()))

    def test_missing_document_and_node_paths_are_errors(self):
        (self.root / 'apps/api/README.md').unlink()
        (self.root / 'apps/api').rmdir()
        (self.root / 'docs/prd.md').unlink()
        issues = self.issues()
        self.assertTrue(any('apps/api' in i.msg and i.level == 'error' for i in issues))
        self.assertTrue(any('docs/prd.md' in i.msg and i.level == 'error' for i in issues))

    def test_paths_must_remain_inside_the_repository(self):
        mutate(self.root, 'components/api.yaml', lambda d: d['nodes'][0].update(paths=['../']))
        self.assertTrue(any('relative to root' in i.msg for i in self.issues()))

    def test_unrealized_orphan_and_multiple_deployments_are_warnings(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(realized_by=[]))
        def change(data):
            data['nodes'].append({'id': 'unused', 'kind': 'service', 'name': 'Unused', 'description': ''})
            data['relations'].append({'from': 'api.documents-router', 'to': 'extraction.worker', 'kind': 'runs_in'})
        mutate(self.root, 'components/api.yaml', change)
        issues = self.issues()
        for message in ['no realization', 'Orphan node', 'more than one runs_in']:
            self.assertTrue(any(i.level == 'warning' and message in i.msg for i in issues), message)
        self.assertFalse(any(i.level == 'error' for i in issues))


    def test_runs_in_to_non_deployable_is_a_warning(self):
        mutate(self.root, 'components/api.yaml', lambda d: d['relations'][0].update(to='ingestion.jobs'))
        issues = self.issues()
        self.assertTrue(any(i.level == 'warning' and i.msg == 'runs_in target ingestion.jobs is not a Deployable' for i in issues))
        self.assertFalse(any(i.level == 'error' for i in issues))
