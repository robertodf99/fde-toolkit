from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_example, mutate


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_example(Path(temp.name) / 'repo')

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'prd_twin.cli', *args, '--root', str(self.root)], text=True, capture_output=True)

    def test_strict_example_exits_zero(self):
        result = self.run_cli('check', '--strict')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('warning:', result.stderr)

    def test_warning_is_nonfatal_unless_strict(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(realized_by=[]))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 0)
        self.assertIn(': warning:', result.stderr)
        self.assertEqual(self.run_cli('check', '--strict').returncode, 1)

    def test_invalid_yaml_exits_one_with_file_error_diagnostic(self):
        (self.root / '.prd-twin/profile.yaml').write_text('name: [')
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('.prd-twin/profile.yaml: error:', result.stderr)

    def test_semantic_errors_exit_one(self):
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(module='missing'))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 1)
        self.assertIn('.prd-twin/requirements.yaml: error: Unknown module', result.stderr)

    def test_missing_manifest_and_usage_errors_exit_two(self):
        self.assertEqual(self.run_cli('check', '--nonsense').returncode, 2)
        self.root = self.root / 'absent'
        self.assertEqual(self.run_cli('check').returncode, 2)

    def test_missing_required_file_is_io_failure(self):
        (self.root / '.prd-twin/profile.yaml').unlink()
        self.assertEqual(self.run_cli('check').returncode, 2)

    def test_non_deployable_runs_in_target_only_fails_strict_check(self):
        mutate(self.root, 'components/api.yaml', lambda d: d['relations'][0].update(to='ingestion.jobs'))
        result = self.run_cli('check')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(': warning: runs_in target ingestion.jobs is not a Deployable', result.stderr)
        self.assertEqual(self.run_cli('check', '--strict').returncode, 1)
