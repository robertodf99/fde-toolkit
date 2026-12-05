"""Requirement scope acceptance against the supported core schema."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import jsonschema
import yaml

from prd_twin.model import load_model

MODULE = Path(__file__).resolve().parents[1]
FIXTURE = MODULE / 'tests/fixtures/skill-scopes'


class SkillScopeTests(unittest.TestCase):
    def test_examples_use_closed_scopes_and_keep_ui_history_and_gaps_unlinked(self):
        path = FIXTURE / 'requirements.yaml'
        self.assertTrue(path.is_file())
        data = yaml.safe_load(path.read_text())
        by_id = {r['id']: r for r in data['requirements']}
        self.assertEqual({key: r.get('scope', 'architecture') for key, r in by_id.items()}, {
            'A1': 'architecture', 'A2': 'architecture', 'U1': 'ui',
            'H1': 'superseded', 'G1': 'gap',
        })
        self.assertNotIn('scope', by_id['A1'])
        self.assertEqual(by_id['A2']['scope'], 'architecture')
        for requirement in ('U1', 'H1', 'G1'):
            self.assertEqual(by_id[requirement]['realized_by'], [])

    def test_scoped_fixture_loads_and_checks_with_scope_capable_cli(self):
        schema = json.loads((MODULE / 'src/prd_twin/schemas/requirements.schema.json').read_text())
        data = yaml.safe_load((FIXTURE / 'requirements.yaml').read_text())
        jsonschema.validate(data, schema)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            shutil.copytree(MODULE / 'tests/fixtures/skill-repo', root)
            shutil.copyfile(FIXTURE / 'requirements.yaml', root / '.prd-twin/requirements.yaml')
            shutil.copyfile(FIXTURE / 'docs/scopes.md', root / 'docs/scopes.md')
            model = load_model(root)
            self.assertEqual({r.id: r.scope for r in model.requirements}, {
                'A1': 'architecture', 'A2': 'architecture', 'U1': 'ui',
                'H1': 'superseded', 'G1': 'gap',
            })
            result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'check', '--strict', '--root', str(root)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
