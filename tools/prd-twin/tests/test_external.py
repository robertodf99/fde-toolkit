from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from prd_twin.check import check
from prd_twin.index import build
from prd_twin.model import load_model, ManifestError
from prd_twin.view import render
from test_skills import FIXTURES, SKILLS, SkillCliMixin
from test_view import PayloadParser
from helpers import mutate


class ExternalDocumentTests(SkillCliMixin, unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'repo'
        shutil.copytree(FIXTURES / 'skill-external', self.root)

    def document(self, data):
        mutate(self.root, 'requirements.yaml', lambda manifest: manifest.update(documents=[data]))

    def test_external_metadata_validates_indexes_and_renders_without_network(self):
        with patch.object(socket.socket, 'connect', side_effect=AssertionError('CLI must not fetch documents')):
            model = load_model(self.root)
            self.assertEqual(check(model), [])
            document = model.documents[0]
            self.assertIsNone(document.path)
            self.assertEqual(document.uri, 'https://docs.google.com/document/d/FAKE_PRD_ID/edit')
            self.assertEqual(document.revision, 'fake-revision-1')
            with closing(sqlite3.connect(build(model))) as db:
                self.assertEqual(db.execute('SELECT path, uri, revision FROM document').fetchall(),
                                 [(None, document.uri, document.revision)])
                self.assertEqual(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], '2')
            parser = PayloadParser()
            parser.feed(render(model))
            self.assertEqual(json.loads(parser.payload)['documents'][0]['uri'], document.uri)
            self.assertEqual(json.loads(parser.payload)['documents'][0]['revision'], document.revision)
        self.cli(self.root, 'check', '--strict')
        self.cli(self.root, 'view')
        self.cli(self.root, 'export', '--mermaid', '--requirement', 'FR-1')

    def test_schema_requires_one_source_and_external_revision(self):
        base = dict(id='PRD-1', title='Item requirements')
        for fields in ({'uri': 'gdrive://FAKE_PRD_ID'}, {'path': 'entry.py'}):
            self.document(dict(base, **fields))
            self.assertEqual(check(load_model(self.root)), [])
        for fields in ({}, {'path': 'entry.py', 'uri': 'gdrive://FAKE_PRD_ID'},
                       {'path': 'entry.py', 'revision': 'fake'}, {'uri': ''},
                       {'uri': 'not-a-uri'}, {'uri': 'https://'}, {'uri': 'gdrive:'}):
            with self.subTest(fields=fields):
                self.document(dict(base, **fields))
                with self.assertRaises(ManifestError):
                    load_model(self.root)

    def test_mount_independent_references_need_no_access_to_the_source(self):
        cases = json.loads((FIXTURES / 'local-documents/references.json').read_text())
        for uri in cases['uris']:
            with self.subTest(uri=uri):
                self.document(dict(id='PRD-1', title='Item requirements', uri=uri,
                                   revision=cases['revision']))
                with patch.object(socket.socket, 'connect', side_effect=AssertionError('No network reads')):
                    model = load_model(self.root)
                    self.assertEqual(check(model), [])
                self.cli(self.root, 'check', '--strict')
        source = self.root.parent / 'synced-source.md'
        source.write_text('# Synthetic requirements\n')
        os.utime(source, (946684800, 946684800))
        revision = datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).isoformat().replace('+00:00', 'Z')
        self.assertEqual(revision, cases['revision'])

    def test_local_path_uris_have_a_clear_error_without_echoing_the_path(self):
        fake_root = '/' + 'Users' + '/x'
        fake_absolute = fake_root + '/prd.md'
        for uri in ('file:///fake/prd.md', 'FILE:fake.md', fake_absolute, '~/prd.md',
                    r'C:\fake\prd.md', 'C:/fake/prd.md', 'local:' + fake_absolute,
                    'gdrive:~/prd.md', r'onedrive:C:\fake\prd.md', 'local:///fake/prd.md',
                    ' ' + fake_root + '/.. ', '  ~/prd.md  ', ' FILE:fake.md ',
                    'local:../..' + fake_absolute, 'local: specs/../prd.md ',
                    r'gdrive:a\b', r' gdrive:a\b ', 'local:   ' + fake_absolute):
            with self.subTest(uri=uri):
                self.document(dict(id='PRD-1', title='Item requirements', uri=uri))
                result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'check', '--strict',
                                         '--root', str(self.root)], text=True, capture_output=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn('record a mount-independent reference, not a local path', result.stderr)
                self.assertNotIn(uri, result.stderr)
                self.assertNotIn(uri.strip(), result.stderr)

    def test_native_stub_fixture_retains_only_document_identity(self):
        stub = json.loads((FIXTURES / 'local-documents/fake.gdoc').read_text())
        uri = 'https://docs.google.com/document/d/' + stub['doc_id'] + '/edit'
        self.document(dict(id='PRD-1', title='Item requirements', uri=uri))
        model = load_model(self.root)
        self.assertEqual(check(model), [])
        self.assertEqual(model.documents[0].uri, 'https://docs.google.com/document/d/FAKE_PRD_ID/edit')
        metadata = (self.root / '.prd-twin/requirements.yaml').read_text()
        self.assertNotIn('account', metadata)
        self.assertNotIn('email', metadata)

    def test_path_validation_is_unchanged(self):
        self.document(dict(id='PRD-1', title='Local requirements', path='missing.md'))
        self.assertTrue(any('does not exist' in issue.msg for issue in check(load_model(self.root))))
        self.document(dict(id='PRD-1', title='Local requirements', path='entry.py'))
        model = load_model(self.root)
        model.documents[0].revision = 'fake-revision'
        self.assertTrue(any('revision requires uri' in issue.msg for issue in check(model)))

    def test_skills_require_connector_fetch_without_copying_source(self):
        bootstrap = (SKILLS / 'prd-twin-index/SKILL.md').read_text()
        self.assertIn('MCP connector', bootstrap)
        self.assertIn('Do not write fetched content', bootstrap)
        self.assertIn('revision', bootstrap)
        update = (SKILLS / 'prd-twin-update/SKILL.md').read_text()
        self.assertIn('document revised', update)
        self.assertIn('refetch only', update)
        reference = (SKILLS / 'prd-twin-index/references/requirements.md').read_text()
        for instruction in ('doc_id', '.gdoc', '.gsheet', '.gslides', 'extractor',
                            'never install', 'absolute local paths', 'mtime', 'UTC ISO 8601'):
            self.assertIn(instruction, reference)
        self.assertIn('mtime', update)
        self.assertIn('comparison unavailable', update)
