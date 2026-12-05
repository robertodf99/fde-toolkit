from contextlib import closing
from html.parser import HTMLParser
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import yaml

from prd_twin.check import check
from prd_twin.index import build
from prd_twin.mermaid import render as mermaid
from prd_twin.model import load_model, ManifestError
from prd_twin.view import render as view
from test_view import PayloadParser


class Controls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'label' and 'hidden' in attrs:
            self.hidden.add(attrs.get('id'))


class InferredTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / '.prd-twin'
        (self.manifest / 'components').mkdir(parents=True)
        (self.root / 'entry.py').write_text('# Public command entry module.\n')
        self.write('profile.yaml', {'version': 1, 'name': 'small',
                   'node_kinds': {'cli': {'core': 'Deployable'}, 'script': {'core': 'Entrypoint'}},
                   'relation_kinds': {'runs_in': {'core': 'runs_in'}}})
        self.write('components/app.yaml', {'version': 1, 'domain': 'app', 'nodes': [
            {'id': 'app.cli', 'kind': 'cli', 'name': 'CLI', 'description': 'Run the public commands.'},
            {'id': 'app.entry', 'kind': 'script', 'name': 'Entry', 'description': 'Manage items.', 'paths': ['entry.py']}],
            'relations': [{'from': 'app.entry', 'to': 'app.cli', 'kind': 'runs_in'}]})

    def write(self, name, data):
        (self.manifest / name).write_text(yaml.safe_dump(data))

    def inferred(self, **changes):
        record = dict(id='cap.manage-items', title='Manage items', description='Manage items from the command line.',
                      source='inferred', paths=['entry.py'], realized_by=['app.entry'])
        record.update(changes)
        self.write('requirements.yaml', {'version': 1, 'requirements': [record]})

    def cli(self, *args):
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', *args, '--root', str(self.root)],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_absent_and_version_only_requirements_support_all_outputs_and_hide_empty_filters(self):
        for present in (False, True):
            with self.subTest(present=present):
                if present:
                    self.write('requirements.yaml', {'version': 1})
                model = load_model(self.root)
                self.assertEqual((model.documents, model.modules, model.requirements), ([], [], []))
                self.cli('check', '--strict')
                self.cli('export', '--mermaid')
                self.cli('view')
                self.cli('build')
                controls = Controls()
                controls.feed(view(model))
                self.assertEqual(controls.hidden, {'module-control', 'requirement-control'})

    def test_inferred_without_module_validates_evidence_and_has_no_membership_edges(self):
        self.inferred()
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        self.assertIsNone(model.requirements[0].module)
        self.assertEqual(model.requirements[0].source, 'inferred')
        self.assertEqual(model.requirements[0].paths, ['entry.py'])
        self.assertFalse(any(e.core == 'part_of' for e in model.derived_edges()))
        self.cli('check', '--strict')
        self.cli('view')
        self.cli('export', '--mermaid', '--requirement', 'cap.manage-items')

    def test_inferred_requires_evidence_and_restricts_scopes(self):
        self.inferred()
        original = yaml.safe_load((self.manifest / 'requirements.yaml').read_text())
        for change in ({'paths': []}, {'scope': 'gap'}, {'scope': 'superseded'}):
            self.inferred(**change)
            with self.subTest(change=change), self.assertRaises(ManifestError):
                load_model(self.root)
        del original['requirements'][0]['paths']
        self.write('requirements.yaml', original)
        with self.assertRaises(ManifestError):
            load_model(self.root)
        for path in ('missing.py', '../outside'):
            self.inferred(paths=[path])
            self.assertTrue(any(i.level == 'error' and 'path' in i.msg.lower() for i in check(load_model(self.root))))

    def test_document_source_requires_a_module_with_a_document(self):
        for module in (None, 'M-1'):
            record = dict(id='FR-1', title='Manage items', description='Manage items.', realized_by=['app.entry'])
            if module:
                record['module'] = module
            data = {'version': 1, 'modules': [{'id': 'M-1', 'name': 'Items'}], 'requirements': [record]}
            self.write('requirements.yaml', data)
            issues = check(load_model(self.root))
            self.assertTrue(any('source document but no document; mark it inferred' in i.msg for i in issues))

    def test_inferred_requirement_rejects_module_membership(self):
        self.inferred(module='M-1')
        data = yaml.safe_load((self.manifest / 'requirements.yaml').read_text())
        data['modules'] = [{'id': 'M-1', 'name': 'Grouping'}]
        self.write('requirements.yaml', data)
        issues = check(load_model(self.root))
        self.assertTrue(any(i.level == 'error' and 'inferred requirement must not have a module' in i.msg
                            for i in issues))

    def test_index_stores_source_paths_nullable_membership_and_new_schema_version(self):
        self.inferred()
        with closing(sqlite3.connect(build(load_model(self.root)))) as db:
            self.assertEqual(db.execute('SELECT module_id, source FROM requirement').fetchall(), [(None, 'inferred')])
            self.assertEqual(db.execute('SELECT requirement_id, path FROM requirement_path').fetchall(), [('cap.manage-items', 'entry.py')])
            self.assertEqual(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], '2')

    def test_module_without_document_has_nullable_index_and_no_document_edge(self):
        self.inferred()
        data = yaml.safe_load((self.manifest / 'requirements.yaml').read_text())
        data['modules'] = [{'id': 'M-1', 'name': 'Grouping'}]
        self.write('requirements.yaml', data)
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        self.assertFalse(any(edge.core == 'part_of' for edge in model.derived_edges()))
        with closing(sqlite3.connect(build(model))) as db:
            self.assertEqual(db.execute('SELECT document_id FROM module').fetchall(), [(None,)])

    def test_view_and_filtered_mermaid_identify_source_and_sanitize_title(self):
        self.inferred(title='Gérer: éléments\n"été" #`安全` \'ação\'')
        model = load_model(self.root)
        parser = PayloadParser()
        parser.feed(view(model))
        requirement = json.loads(parser.payload)['requirements'][0]
        self.assertEqual((requirement['source'], requirement['paths']), ('inferred', ['entry.py']))
        output = mermaid(model, requirement='cap.manage-items')
        self.assertTrue(output.startswith('---\ntitle: '))
        frontmatter = output.split('---\n')[1]
        title = yaml.safe_load(frontmatter)['title']
        self.assertEqual(title, 'cap.manage-items · Gérer éléments été 安全 ação (inferred)')
        self.assertEqual(len(frontmatter.splitlines()), 1)
        self.assertNotRegex(title, r'''[:'"#`]''')

    def test_mermaid_frontmatter_replaces_control_characters(self):
        controls = ''.join(chr(code) for code in list(range(32)) + list(range(127, 160)))
        self.inferred(title='Gérer' + controls + 'éléments')
        output = mermaid(load_model(self.root), requirement='cap.manage-items')
        title = yaml.safe_load(output.split('---\n')[1])['title']
        self.assertEqual(title, 'cap.manage-items · Gérer éléments (inferred)')
        self.assertNotRegex(title, r'[\x00-\x1f\x7f-\x9f]')
