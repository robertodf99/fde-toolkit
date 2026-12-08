from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate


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

    def test_strict_check_accepts_technology_on_any_architecture_node(self):
        def add_technology(data):
            for node in data['nodes']:
                node['technology'] = 'PostgreSQL'
        for path in (self.root / '.prd-twin/components').glob('*.yaml'):
            mutate(self.root, 'components/' + path.name, add_technology)
        result = self.run_cli('check', '--strict')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('warning:', result.stderr)

    def test_invalid_technology_has_a_field_diagnostic(self):
        for value in ('', 42, False, None, ['PostgreSQL'], {'name': 'PostgreSQL'}):
            with self.subTest(value=value):
                mutate(self.root, 'components/data.yaml',
                       lambda d: d['nodes'][1].update(technology=value))
                result = self.run_cli('check', '--strict')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn('.prd-twin/components/data.yaml: error: nodes.1.technology:', result.stderr)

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

    def test_export_is_not_a_command(self):
        result = self.run_cli('export')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("invalid choice: 'export'", result.stderr)

    def test_invalid_build_preserves_index(self):
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 0, result.stderr)
        index = self.root / '.prd-twin/build/twin.sqlite'
        previous = index.read_bytes()
        mutate(self.root, 'components/web.yaml', lambda d: d['nodes'][0].update(kind='missing'))
        result = self.run_cli('build')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Unknown node kind missing', result.stderr)
        self.assertEqual(index.read_bytes(), previous)

    def test_serve_only_flags_and_out_combination_are_usage_errors(self):
        for args in (('--agent','claude'),('--port','0'),('--timeout','1'),('--model','example'),
                     ('--serve','--out','view.html'),('--serve','--port','-1'),
                     ('--serve','--port','65536'),('--serve','--timeout','0'),
                     ('--serve','--timeout','nan'),('--serve','--model','')):
            with self.subTest(args=args):
                result=self.run_cli('view',*args)
                self.assertEqual(result.returncode,2,result.stderr)
                self.assertIn('error:',result.stderr)

    def test_serve_reports_missing_agent(self):
        import os
        env=dict(os.environ,PATH='')
        result=subprocess.run([sys.executable,'-m','prd_twin.cli','view','--serve','--root',str(self.root)],env=env,capture_output=True,text=True)
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertIn('Install and log in',result.stderr)

    def test_codex_refusal_is_clear_and_exits_two(self):
        import os
        from unittest.mock import patch
        from prd_twin.cli import main
        from contextlib import redirect_stderr, redirect_stdout
        import io
        stderr,stdout=io.StringIO(),io.StringIO()
        with patch('shutil.which',return_value='/fake/codex'),redirect_stderr(stderr),redirect_stdout(stdout):
            code=main(['view','--serve','--agent','codex','--root',str(self.root)])
        self.assertEqual(code,2)
        self.assertIn('Codex',stderr.getvalue());self.assertIn('MCP',stderr.getvalue());self.assertIn('--agent claude',stderr.getvalue())
        self.assertEqual(stdout.getvalue(),'')

    def test_serve_prints_one_url_and_control_c_exits_zero(self):
        import os, signal
        from test_serve import FAKE
        binary=self.root.parent/'bin';binary.mkdir()
        path=binary/'claude';path.write_text('#!'+sys.executable+'\n'+FAKE);path.chmod(0o755)
        process=subprocess.Popen([sys.executable,'-m','prd_twin.cli','view','--serve','--agent','claude','--port','0','--timeout','1','--model','example','--root',str(self.root)],env=dict(os.environ,PATH=str(binary)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(lambda: process.kill() if process.poll() is None else None)
        url=process.stdout.readline().strip()
        self.assertRegex(url,r'^http://127\.0\.0\.1:\d+/\?token=[A-Za-z0-9_-]+$')
        process.send_signal(signal.SIGINT)
        stdout,stderr=process.communicate(timeout=5)
        self.assertEqual(process.returncode,0,stderr)
        self.assertEqual(stdout,'')

    def test_release_version_is_0_9_0(self):
        from prd_twin import __version__
        self.assertEqual(__version__, '0.9.0')
