from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate
from prd_twin.mermaid import render
from prd_twin.model import load_model


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'prd_twin.cli', *args, '--root', str(self.root)], text=True, capture_output=True)

    def test_strict_sample_exits_zero(self):
        result = self.run_cli('check', '--strict')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('warning:', result.stderr)

    def test_warning_is_nonfatal_unless_strict(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(realized_by=[]))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 0)
        self.assertIn(': warning:', result.stderr)
        self.assertEqual(self.run_cli('check', '--strict').returncode, 1)

    def test_non_logic_realization_is_nonfatal_unless_strict(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(realized_by=['data.store']))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(': warning: Requirement FR-1 realized_by data.store has core DataStore; '
                      'only Component or Entrypoint nodes realize requirements', result.stderr)
        self.assertEqual(self.run_cli('check', '--strict').returncode, 1)

    def test_missing_document_or_module_description_is_nonfatal_unless_strict(self):
        for collection, diagnostic in (('documents', 'Document PRD-1'), ('modules', 'Module M-1')):
            with self.subTest(collection=collection):
                path = self.root / '.prd-twin/requirements.yaml'
                original = path.read_text()
                mutate(self.root, 'requirements.yaml', lambda d: d[collection][0].pop('description', None))
                result = self.run_cli('check')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f': warning: {diagnostic} has no description', result.stderr)
                self.assertEqual(self.run_cli('check', '--strict').returncode, 1)
                path.write_text(original)

    def test_manifest_errors_exit_one_with_file_error_diagnostic(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(module='missing'))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('.prd-twin/requirements.yaml: error: Unknown module', result.stderr)
        (self.root / '.prd-twin/profile.yaml').write_text('name: [')
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('.prd-twin/profile.yaml: error:', result.stderr)

    def test_missing_manifest_and_usage_errors_exit_two(self):
        self.assertEqual(self.run_cli('check', '--nonsense').returncode, 2)
        self.root = self.root / 'absent'
        self.assertEqual(self.run_cli('check').returncode, 2)

    def test_export_file_matches_renderer_and_invalid_build_preserves_index(self):
        output = self.root / 'diagram.mmd'
        result = self.run_cli('export', '--mermaid', '--requirement', 'FR-1', '--out', str(output))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.read_text(), render(load_model(self.root), requirement='FR-1'))
        result = self.run_cli('export', '--mermaid', '--requirement', 'MISSING')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('Unknown requirement MISSING', result.stderr)
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        index = self.root / '.prd-twin/build/twin.sqlite'
        previous = index.read_bytes()
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(kind='missing'))
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Unknown node kind missing', result.stderr)
        self.assertEqual(index.read_bytes(), previous)
