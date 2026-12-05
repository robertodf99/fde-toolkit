from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.check import check
from prd_twin.index import build
from prd_twin.model import load_model, ManifestError
from prd_twin.view import render
from test_view import PayloadParser


class ScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def test_scope_defaults_and_only_empty_architecture_requirements_warn(self):
        path = self.root / '.prd-twin/requirements.yaml'
        original = path.read_text()
        for scope in [None, 'architecture', 'ui', 'superseded', 'gap']:
            for realized in [[], ['web.router']]:
                with self.subTest(scope=scope, realized=realized):
                    path.write_text(original)
                    def change(data):
                        data['requirements'][0]['realized_by'] = realized
                        if scope is not None:
                            data['requirements'][0]['scope'] = scope
                    mutate(self.root, 'requirements.yaml', change)
                    model = load_model(self.root)
                    self.assertEqual(model.requirements[0].scope, scope or 'architecture')
                    warnings = [i for i in check(model) if 'FR-1 has no realization' in i.msg]
                    self.assertEqual(bool(warnings), not realized and scope in [None, 'architecture'])

    def test_unknown_scope_is_rejected(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope='unknown'))
        with self.assertRaises(ManifestError):
            load_model(self.root)

    def test_index_and_view_retain_every_scope_and_unrealized_filter_id(self):
        def change(data):
            data['requirements'][0].update(scope='ui', realized_by=[])
            data['requirements'][1]['scope'] = 'gap'
            data['requirements'][2]['scope'] = 'superseded'
        mutate(self.root, 'requirements.yaml', change)
        model = load_model(self.root)
        with closing(sqlite3.connect(build(model))) as db:
            self.assertEqual(db.execute('SELECT id, scope FROM requirement ORDER BY id').fetchall(),
                             [('FR-1', 'ui'), ('FR-2', 'gap'), ('FR-3', 'superseded'), ('FR-4', 'architecture'), ('FR-5', 'architecture')])
        parser = PayloadParser()
        parser.feed(render(model))
        requirements = json.loads(parser.payload)['requirements']
        self.assertEqual({r['id']: r['scope'] for r in requirements},
                         {'FR-1': 'ui', 'FR-2': 'gap', 'FR-3': 'superseded', 'FR-4': 'architecture', 'FR-5': 'architecture'})

    def test_non_architecture_empty_requirement_passes_strict_and_mermaid_accepts_its_id(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(scope='ui', realized_by=[]))
        command = [sys.executable, '-m', 'prd_twin.cli']
        result = subprocess.run(command + ['check', '--strict', '--root', str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(command + ['export', '--mermaid', '--requirement', 'FR-1', '--root', str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith('---\ntitle: '))
        self.assertIn('(document)\n---\nflowchart LR', result.stdout)
