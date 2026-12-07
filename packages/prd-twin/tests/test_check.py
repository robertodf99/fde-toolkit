from pathlib import Path
import tempfile
import unittest

from helpers import copy_fixture, mutate, sample_flow
from prd_twin.model import load_model, ManifestError
from prd_twin.check import check


class CheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def issues(self):
        try:
            return check(load_model(self.root))
        except ManifestError as error:
            return error.issues

    def test_each_non_logic_realization_warns_for_documents_and_inferred_capabilities(self):
        targets = [('data.store', 'DataStore'), ('data.blobs', 'DataStore'),
                   ('data.jobs', 'Queue'), ('sync.external-api', 'External'),
                   ('worker.prompt', 'Prompt'), ('web.api', 'Deployable')]
        for source in ('document', 'inferred'):
            with self.subTest(source=source):
                model = load_model(self.root)
                requirement = model.requirements[0]
                model.requirements = [requirement]
                requirement.source = source
                if source == 'inferred':
                    requirement.id = 'cap.manage-items'
                    requirement.module = None
                    requirement.paths = ['apps/api']
                requirement.realized_by = [id for id, _ in targets]
                issues = check(model)
                self.assertEqual(len(issues), len(targets))
                self.assertEqual({i.msg for i in issues}, {
                    f'Requirement {requirement.id} realized_by {id} has core {core}; '
                    'only Component or Entrypoint nodes realize requirements'
                    for id, core in targets})
                self.assertTrue(all(i.level == 'warning' and i.file == '.prd-twin/requirements.yaml'
                                    for i in issues))

    def test_component_and_entrypoint_realizations_pass_for_both_sources(self):
        for source in ('document', 'inferred'):
            with self.subTest(source=source):
                model = load_model(self.root)
                requirement = model.requirements[0]
                model.requirements = [requirement]
                requirement.source = source
                if source == 'inferred':
                    requirement.module = None
                    requirement.paths = ['apps/api']
                requirement.realized_by = ['web.handler', 'web.router']
                self.assertEqual(check(model), [])

    def test_each_document_and_module_without_description_warns(self):
        def change(data):
            data['documents'].append({'id': 'PRD-2', 'title': 'More items', 'path': 'docs/prd.md'})
            for item in data['documents'] + data['modules']:
                item.pop('description', None)
        mutate(self.root, 'requirements.yaml', change)
        issues = self.issues()
        self.assertEqual({issue.msg for issue in issues}, {
            'Document PRD-1 has no description', 'Document PRD-2 has no description',
            'Module M-1 has no description', 'Module M-2 has no description',
            'Module M-3 has no description',
        })
        self.assertEqual(len(issues), 5)
        self.assertTrue(all(issue.level == 'warning' and issue.file == '.prd-twin/requirements.yaml'
                            for issue in issues))

    def test_areas_accept_document_and_requirement_membership_in_their_own_namespace(self):
        def change(data):
            data['areas'] = [{'id': 'PRD-1', 'name': 'Item intake'}]
            data['documents'][0]['area'] = 'PRD-1'
            data['requirements'][0]['area'] = 'PRD-1'
        mutate(self.root, 'requirements.yaml', change)
        self.assertEqual(self.issues(), [])
        model = load_model(self.root)
        self.assertEqual(model.areas[0].name, 'Item intake')
        self.assertEqual(model.documents[0].area, 'PRD-1')
        self.assertEqual(model.requirements[0].area, 'PRD-1')

    def test_duplicate_area_ids_and_unknown_memberships_are_errors(self):
        mutate(self.root, 'requirements.yaml', lambda d: d.update(areas=[
            {'id': 'intake', 'name': 'Item intake'}, {'id': 'intake', 'name': 'Billing'}]))
        self.assertTrue(any(i.level == 'error' and 'Duplicate area id intake' in i.msg for i in self.issues()))
        mutate(self.root, 'requirements.yaml', lambda d: d.update(areas=[]))
        for collection in ('documents', 'requirements'):
            with self.subTest(collection=collection):
                mutate(self.root, 'requirements.yaml', lambda d: d[collection][0].update(area='missing'))
                self.assertTrue(any(i.level == 'error' and 'Unknown area missing for' in i.msg for i in self.issues()))
                mutate(self.root, 'requirements.yaml', lambda d: d[collection][0].pop('area'))

    def test_area_schema_rejects_malformed_declarations_and_unapproved_fields(self):
        path = self.root / '.prd-twin/requirements.yaml'
        original = path.read_text()
        changes = [lambda d: d.update(areas=[{'id': 'bad id', 'name': 'Item intake'}]),
                   lambda d: d.update(areas=[{'id': 'intake', 'name': ''}]),
                   lambda d: d.update(areas=[{'id': 'intake', 'name': 'Item intake', 'other': True}]),
                   lambda d: d['modules'][0].update(area='intake'),
                   lambda d: d['documents'][0].update(area='bad id'),
                   lambda d: d['requirements'][0].update(area='bad id'),
                   lambda d: d.update(other=True)]
        for change in changes:
            with self.subTest(change=change):
                path.write_text(original)
                mutate(self.root, 'requirements.yaml', change)
                with self.assertRaises(ManifestError):
                    load_model(self.root)

    def test_rejects_unknown_kinds_relations_and_dangling_endpoints(self):
        cases = [
            (lambda d: d['nodes'][0].update(kind='unknown'), 'Unknown node kind'),
            (lambda d: d['relations'][0].update(kind='unknown'), 'Unknown relation kind'),
            (lambda d: d['relations'][0].update(to='missing'), 'Unknown relation endpoint'),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                path = self.root / '.prd-twin/components/web.yaml'
                original = path.read_text()
                mutate(self.root, 'components/web.yaml', change)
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
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(id='FR-1'))
        self.assertTrue(any('Duplicate id' in i.msg for i in self.issues()))

    def test_missing_document_and_node_paths_are_errors(self):
        (self.root / 'apps/api/README.md').unlink()
        (self.root / 'apps/api').rmdir()
        (self.root / 'docs/prd.md').unlink()
        issues = self.issues()
        self.assertTrue(any('apps/api' in i.msg and i.level == 'error' for i in issues))
        self.assertTrue(any('docs/prd.md' in i.msg and i.level == 'error' for i in issues))

    def test_paths_must_remain_inside_the_repository(self):
        (self.root / 'escape').symlink_to(self.root.parent, target_is_directory=True)
        for path in ('../', str(self.root / 'apps/api'), 'escape'):
            with self.subTest(path=path):
                mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(paths=[path]))
                self.assertTrue(any('relative to root' in i.msg for i in self.issues()))

    def test_orphan_and_multiple_deployments_are_warnings(self):
        def change(data):
            data['nodes'].append({'id': 'unused', 'kind': 'service', 'name': 'Unused', 'description': ''})
            data['relations'].append({'from': 'web.router', 'to': 'worker.worker', 'kind': 'runs_in'})
        mutate(self.root, 'components/web.yaml', change)
        issues = self.issues()
        for message in ['Orphan node', 'more than one runs_in']:
            self.assertTrue(any(i.level == 'warning' and message in i.msg for i in issues), message)
        self.assertFalse(any(i.level == 'error' for i in issues))

    def test_runs_in_to_non_deployable_is_a_warning(self):
        mutate(self.root, 'components/web.yaml', lambda d: d['relations'][0].update(to='data.jobs'))
        issues = self.issues()
        self.assertTrue(any(i.level == 'warning' and i.msg == 'runs_in target data.jobs is not a Deployable' for i in issues))
        self.assertFalse(any(i.level == 'error' for i in issues))

    def test_document_requires_exactly_one_local_path_or_external_uri(self):
        base = {'id': 'PRD-1', 'title': 'Requirements', 'description': 'Covers item requirements.'}
        for fields, valid in [({'path': 'docs/prd.md'}, True),
                              ({'uri': 'https://example.com/prd'}, True),
                              ({}, False),
                              ({'path': 'docs/prd.md', 'uri': 'https://example.com/prd'}, False)]:
            with self.subTest(fields=fields):
                mutate(self.root, 'requirements.yaml', lambda d: d.update(documents=[dict(base, **fields)]))
                if valid:
                    self.assertEqual(self.issues(), [])
                else:
                    with self.assertRaises(ManifestError):
                        load_model(self.root)

    def test_document_revision_requires_uri(self):
        model = load_model(self.root)
        mutate(self.root, 'requirements.yaml', lambda d: d['documents'][0].update(revision='revision-1'))
        with self.assertRaises(ManifestError):
            load_model(self.root)
        model.documents[0].revision = 'revision-1'
        self.assertTrue(any(i.level == 'error' and 'revision requires uri' in i.msg for i in check(model)))

    def test_local_document_uri_is_rejected_without_echoing_the_path(self):
        def document(uri):
            mutate(self.root, 'requirements.yaml', lambda d: d.update(documents=[
                {'id': 'PRD-1', 'title': 'Requirements', 'description': 'Covers item requirements.', 'uri': uri}]))
        for uri in ('file:///fictional/prd.md', r'gdrive:docs\prd.md',
                    'local:docs/../prd.md', '~/prd.md', 'C:/fictional/prd.md',
                    'local:/fictional/prd.md', 'gdrive:~/prd.md',
                    'file://host/prd.md', 'gdrive:///x', 'local://x'):
            with self.subTest(uri=uri):
                document(uri)
                issues = self.issues()
                self.assertTrue(any(i.level == 'error' and
                                    'record a mount-independent reference, not a local path' in i.msg
                                    for i in issues))
                self.assertFalse(any(uri in i.msg for i in issues))
        document('https://example.com/prd')
        self.assertEqual(self.issues(), [])

    def test_document_requirement_needs_a_module_linked_to_a_document(self):
        path = self.root / '.prd-twin/requirements.yaml'
        original = path.read_text()
        for change in (lambda d: d['requirements'][0].pop('module'),
                       lambda d: d['modules'][0].pop('document')):
            with self.subTest(change=change):
                path.write_text(original)
                mutate(self.root, 'requirements.yaml', change)
                self.assertTrue(any(i.level == 'error' and 'FR-1 has source document but no document' in i.msg
                                    for i in self.issues()))

    def test_inferred_requirement_must_not_have_a_module(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(source='inferred', paths=['apps/api']))
        self.assertTrue(any(i.level == 'error' and 'inferred requirement must not have a module' in i.msg
                            for i in self.issues()))
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].pop('module'))
        self.assertEqual(self.issues(), [])

    def test_inferred_requirement_needs_existing_evidence_paths(self):
        def change(data):
            requirement = data['requirements'][0]
            requirement.pop('module')
            requirement['source'] = 'inferred'
        mutate(self.root, 'requirements.yaml', change)
        with self.assertRaisesRegex(ManifestError, "'paths' is a required property"):
            load_model(self.root)
        for paths, message in (([], 'paths: [] should be non-empty'),
                               (['missing.py'], 'Declared path does not exist: missing.py'),
                               (['../'], 'Path must be relative to root and remain inside it: ../')):
            with self.subTest(paths=paths):
                mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(paths=paths))
                self.assertTrue(any(i.level == 'error' and message in i.msg for i in self.issues()))

    def test_inferred_scopes_are_limited_to_architecture_and_ui(self):
        def change(data):
            requirement = data['requirements'][0]
            requirement.pop('module')
            requirement.update(source='inferred', paths=['apps/api'])
        mutate(self.root, 'requirements.yaml', change)
        for scope in ('architecture', 'ui', 'gap', 'superseded'):
            with self.subTest(scope=scope):
                mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope=scope))
                if scope in ('architecture', 'ui'):
                    self.assertEqual(self.issues(), [])
                else:
                    with self.assertRaises(ManifestError):
                        load_model(self.root)

    def test_unknown_scope_is_rejected(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope='unknown'))
        with self.assertRaises(ManifestError):
            load_model(self.root)

    def test_only_unrealized_architecture_requirements_warn(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(realized_by=[]))
        for scope in (None, 'architecture', 'ui', 'superseded', 'gap'):
            with self.subTest(scope=scope):
                if scope is not None:
                    mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope=scope))
                issues = [i for i in self.issues() if 'FR-1 has no realization' in i.msg]
                self.assertEqual([i.level for i in issues], ['warning'] if scope in (None, 'architecture') else [])

    def with_flow(self, flow):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(flow=flow))
        return self.issues()

    def test_flow_and_manifest_without_flow_both_pass_strict_checks(self):
        mutate(self.root, 'requirements.yaml', lambda d: [r.pop('flow', None) for r in d['requirements']])
        model = load_model(self.root)
        self.assertEqual(model.requirements[0].flow, [])
        self.assertEqual(check(model), [])
        self.assertEqual(self.with_flow(sample_flow()), [])
        flow = sample_flow()
        flow[0]['kind'] = 'http_call'
        self.assertEqual(self.with_flow(flow), [])

    def test_unknown_flow_endpoints_and_kinds_are_errors(self):
        for field in ('from', 'to'):
            with self.subTest(field=field):
                step = dict(sample_flow()[0], **{field: 'missing'})
                issues = self.with_flow([step])
                self.assertIn(('error', 'Requirement FR-1 flow step 1: unknown node missing'),
                              [(i.level, i.msg) for i in issues])
        issues = self.with_flow([dict(sample_flow()[0], kind='unknown')])
        self.assertEqual([(i.level, i.msg) for i in issues], [
            ('error', 'Requirement FR-1 flow step 1: unknown relation kind unknown')])

    def test_flow_requires_declared_direction_and_core_not_derived_links(self):
        mutate(self.root, 'profile.yaml', lambda d: d['relation_kinds'].update(
            realized_by={'core': 'realized_by'}))
        for step in (dict(sample_flow()[0], **{'from': 'web.handler', 'to': 'web.router'}),
                     dict(sample_flow()[0], kind='writes'),
                     dict(sample_flow()[0], **{'from': 'FR-1', 'to': 'web.handler', 'kind': 'realized_by'})):
            with self.subTest(step=step):
                issues = self.with_flow([step])
                self.assertIn(('error', f"Requirement FR-1 flow step 1: no declared relation "
                               f"{step['from']} -> {step['to']} ({step['kind']})"),
                              [(i.level, i.msg) for i in issues])

    def test_flow_path_errors_match_existing_evidence_rules(self):
        (self.root / 'escape').symlink_to(self.root.parent, target_is_directory=True)
        for path, message in [('missing.py', 'Declared path does not exist: missing.py'),
                              ('../', 'Path must be relative to root and remain inside it: ../'),
                              ('escape', 'Path must be relative to root and remain inside it: escape'),
                              (str(self.root / 'apps/api'), 'Path must be relative to root and remain inside it: ' + str(self.root / 'apps/api'))]:
            with self.subTest(path=path):
                issues = self.with_flow([dict(sample_flow()[0], paths=[path])])
                self.assertEqual([(i.level, i.file, i.msg) for i in issues],
                                 [('error', '.prd-twin/requirements.yaml', message)])
        step = sample_flow()[0]
        step.pop('paths')
        self.assertEqual(self.with_flow([step]), [])

    def test_disconnected_flow_warns(self):
        issues = self.with_flow([sample_flow()[0], sample_flow()[3]])
        self.assertEqual([(i.level, i.msg) for i in issues], [
            ('warning', 'Requirement FR-1 flow step 2 shares no node with step 1')])

    def test_flow_without_realizing_node_warns_including_gap(self):
        for gap in (False, True):
            with self.subTest(gap=gap):
                if gap:
                    mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope='gap', realized_by=[]))
                issues = self.with_flow([sample_flow()[3]])
                self.assertEqual([(i.level, i.msg) for i in issues], [
                    ('warning', 'Requirement FR-1 flow touches no realized_by node')])

    def test_long_flow_warns(self):
        issues = self.with_flow([sample_flow()[0]] * 11)
        self.assertEqual([(i.level, i.msg) for i in issues], [
            ('warning', 'Requirement FR-1 flow has 11 steps; prefer at most 10')])
