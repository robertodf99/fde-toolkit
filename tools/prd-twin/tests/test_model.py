from pathlib import Path
import tempfile
import unittest
import yaml

from prd_twin.model import load_model, ManifestError


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / '.prd-twin'
        (self.manifest / 'components').mkdir(parents=True)
        self.write('profile.yaml', {'version': 1, 'name': 'small', 'node_kinds': {'service': {'core': 'Component'}}, 'relation_kinds': {'http_call': {'core': 'calls'}}})
        self.write('requirements.yaml', {'version': 1, 'documents': [], 'modules': [], 'requirements': []})
        self.write('components/app.yaml', {'version': 1, 'domain': 'app', 'nodes': [{'id': 'app.service', 'kind': 'service', 'name': 'Service', 'description': 'A service'}], 'relations': [{'from': 'app.service', 'to': 'app.service', 'kind': 'http_call'}]})

    def write(self, name, data):
        (self.manifest / name).write_text(yaml.safe_dump(data))

    def test_profile_aliases_map_to_core_node_and_relation_kinds(self):
        model = load_model(self.root)
        self.assertEqual((model.nodes[0].kind, model.nodes[0].core), ('service', 'Component'))
        self.assertEqual((model.edges[0].kind, model.edges[0].core), ('http_call', 'calls'))
        self.assertEqual(model.nodes[0].source_file, '.prd-twin/components/app.yaml')

    def test_reports_yaml_and_schema_errors_with_source_files(self):
        (self.manifest / 'profile.yaml').write_text('name: [')
        self.write('requirements.yaml', {'version': 7})
        with self.assertRaises(ManifestError) as caught:
            load_model(self.root)
        self.assertTrue(any(i.file == '.prd-twin/profile.yaml' for i in caught.exception.issues))
        self.assertTrue(any(i.file == '.prd-twin/requirements.yaml' for i in caught.exception.issues))
        self.assertTrue(all(i.level == 'error' for i in caught.exception.issues))

    def test_rejects_duplicate_yaml_keys_instead_of_silently_overwriting(self):
        (self.manifest / 'profile.yaml').write_text('version: 1\nversion: 2\n')
        with self.assertRaises(ManifestError) as caught:
            load_model(self.root)
        self.assertIn('duplicate', str(caught.exception))
