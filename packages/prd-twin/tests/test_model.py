from pathlib import Path
import tempfile
import unittest
import yaml

from prd_twin.model import load_model, ManifestError
from helpers import sample_flow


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

    def test_document_and_module_descriptions_are_loaded_or_default_to_empty(self):
        for description in (None, 'Covers item intake. Connects upload and extraction.'):
            with self.subTest(description=description):
                document = {'id': 'PRD-1', 'title': 'Items', 'path': 'docs/prd.md'}
                module = {'id': 'M-1', 'name': 'Intake', 'document': 'PRD-1'}
                if description is not None:
                    document['description'] = module['description'] = description
                self.write('requirements.yaml', {'version': 1, 'documents': [document], 'modules': [module]})
                model = load_model(self.root)
                self.assertEqual(model.documents[0].description, description or '')
                self.assertEqual(model.modules[0].description, description or '')

    def test_document_and_module_descriptions_reject_empty_or_non_string_values(self):
        for collection in ('documents', 'modules'):
            for description in ('', None, 42):
                with self.subTest(collection=collection, description=description):
                    record = ({'id': 'PRD-1', 'title': 'Items', 'path': 'docs/prd.md'}
                              if collection == 'documents' else {'id': 'M-1', 'name': 'Intake'})
                    record['description'] = description
                    self.write('requirements.yaml', {'version': 1, collection: [record]})
                    with self.assertRaises(ManifestError):
                        load_model(self.root)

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

    def test_flow_resolves_profile_alias_and_defaults_optional_paths(self):
        step = dict(sample_flow()[0], kind='http_call')
        step.pop('paths')
        self.write('requirements.yaml', {'version': 1, 'requirements': [
            {'id': 'cap.upload', 'title': 'Upload', 'description': '', 'realized_by': [],
             'source': 'inferred', 'paths': ['app.py'], 'flow': [step]}]})
        requirement = load_model(self.root).requirements[0]
        self.assertEqual((requirement.flow[0].from_id, requirement.flow[0].to_id,
                          requirement.flow[0].kind, requirement.flow[0].core,
                          requirement.flow[0].paths),
                         ('web.router', 'web.handler', 'http_call', 'calls', []))
        self.assertEqual(requirement.flow[0].label, step['label'])

    def test_flow_schema_rejects_empty_malformed_or_extra_fields(self):
        step = sample_flow()[0]
        invalid = [[], [dict(step, label='')], [dict(step, label='   ')],
                   [dict(step, other=True)], [dict(step, paths=[''])],
                   [dict(step, paths=['apps/api', 'apps/api'])],
                   [dict(step, **{'from': 'bad id'})], [dict(step, kind=42)],
                   [dict(step, paths='apps/api')]]
        invalid.extend([[{k: v for k, v in step.items() if k != key}]
                        for key in ('from', 'to', 'kind', 'label')])
        for flow in invalid:
            with self.subTest(flow=flow):
                self.write('requirements.yaml', {'version': 1, 'requirements': [
                    {'id': 'FR-1', 'title': 'Upload', 'description': '', 'realized_by': [], 'flow': flow}]})
                with self.assertRaises(ManifestError):
                    load_model(self.root)
