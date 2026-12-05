from contextlib import closing
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import tempfile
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
                       {'uri': 'not-a-uri'}, {'uri': 'https://'}, {'uri': 'gdrive://has space'}):
            with self.subTest(fields=fields):
                self.document(dict(base, **fields))
                with self.assertRaises(ManifestError):
                    load_model(self.root)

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
