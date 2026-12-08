from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import copy_fixture, mutate


RACE_AGENT = r'''import json,os,subprocess,sys,time
from pathlib import Path
child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
Path(os.environ['FAKE_LOG']).write_text(json.dumps(dict(pid=os.getpid(),child=child.pid)))
sys.stdin.read()
time.sleep(60)
'''

RACE_SERVER = r'''import sys,time
from pathlib import Path
from prd_twin import agent,cli,serve
stage,root,barrier,release=sys.argv[1:]
barrier,release=Path(barrier),Path(release)
original_popen=agent.subprocess.Popen
if stage=='launch':
    def delayed_popen(*args,**kwargs):
        process=original_popen(*args,**kwargs)
        barrier.write_text(str(process.pid))
        while not release.exists():time.sleep(.01)
        return process
    agent.subprocess.Popen=delayed_popen
original_make=serve.make_server
def controlled_server(*args,**kwargs):
    server,url=original_make(*args,**kwargs)
    cancel=server.cancel_agent
    def controlled_cancel():
        barrier.with_suffix('.cancel').write_text('started')
        if stage=='cancel':
            while not release.exists():time.sleep(.01)
        cancel()
    server.cancel_agent=controlled_cancel
    return server,url
serve.make_server=controlled_server
sys.exit(cli.main(['view','--serve','--agent','claude','--timeout','30','--root',root]))
'''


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

    def test_view_help_advertises_both_available_agent_choices(self):
        result=self.run_cli('view','--help')
        self.assertEqual(result.returncode,0,result.stderr)
        help_text=' '.join(result.stdout.split())
        self.assertIn('--agent {claude,codex}',help_text)
        self.assertIn('claude first, then codex',help_text)
        self.assertNotIn('disabled',help_text)

    def test_explicit_codex_reports_when_the_cli_is_missing(self):
        import os
        from unittest.mock import patch
        from prd_twin.cli import main
        from contextlib import redirect_stderr, redirect_stdout
        import io
        stderr,stdout=io.StringIO(),io.StringIO()
        with patch('shutil.which',return_value=None),redirect_stderr(stderr),redirect_stdout(stdout):
            code=main(['view','--serve','--agent','codex','--root',str(self.root)])
        self.assertEqual(code,2)
        self.assertIn('Install and log in',stderr.getvalue())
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

    def test_sigterm_kills_the_running_agent_process_group(self):
        import http.client, json, os, signal, threading, time
        from urllib.parse import urlsplit, parse_qs
        from test_serve import FAKE
        binary=self.root.parent/'bin';binary.mkdir()
        path=binary/'claude';path.write_text('#!'+sys.executable+'\n'+FAKE);path.chmod(0o755)
        log=self.root.parent/'agent.json'
        process=subprocess.Popen([sys.executable,'-m','prd_twin.cli','view','--serve','--agent','claude','--timeout','30','--root',str(self.root)],
            env=dict(os.environ,PATH=str(binary),FAKE_MODE='sleep',FAKE_LOG=str(log)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(lambda: process.kill() if process.poll() is None else None)
        parsed=urlsplit(process.stdout.readline().strip());self.assertIsNotNone(parsed.port)
        def ask():
            connection=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=5)
            try:
                connection.request('POST','/api/ask',json.dumps({'question':'Question'}),
                    {'Origin':'http://'+parsed.netloc,'Content-Type':'application/json','X-PRD-Twin-Token':parse_qs(parsed.query)['token'][0]})
                connection.getresponse().read()
            except (OSError,http.client.HTTPException):
                pass  # The connection may close when the server exits.
            finally:
                connection.close()
        request=threading.Thread(target=ask,daemon=True);request.start()
        deadline=time.monotonic()+3
        while not log.exists() and time.monotonic()<deadline:time.sleep(.01)
        self.assertTrue(log.exists(),'Agent did not start')
        record=json.loads(log.read_text())
        def kill_group():
            try:os.killpg(record['pid'],signal.SIGKILL)
            except ProcessLookupError:pass
        self.addCleanup(kill_group)
        process.send_signal(signal.SIGTERM);process.communicate(timeout=5);request.join(1)
        for pid in (record['pid'],record['child']):
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)

    def assert_sigterm_cleanup_at_barrier(self, stage):
        import http.client, json, os, signal, threading, time
        from urllib.parse import urlsplit, parse_qs
        binary=self.root.parent/'bin';binary.mkdir()
        path=binary/'claude';path.write_text('#!'+sys.executable+'\n'+RACE_AGENT);path.chmod(0o755)
        log=self.root.parent/'agent.json';barrier=self.root.parent/'barrier';release=self.root.parent/'release'
        process=subprocess.Popen([sys.executable,'-c',RACE_SERVER,stage,str(self.root),str(barrier),str(release)],
            env=dict(os.environ,PATH=str(binary),FAKE_LOG=str(log)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        record=None;request=None
        try:
            parsed=urlsplit(process.stdout.readline().strip());self.assertIsNotNone(parsed.port)
            def ask():
                connection=http.client.HTTPConnection('127.0.0.1',parsed.port,timeout=5)
                try:
                    connection.request('POST','/api/ask',json.dumps({'question':'Question'}),
                        {'Origin':'http://'+parsed.netloc,'Content-Type':'application/json','X-PRD-Twin-Token':parse_qs(parsed.query)['token'][0]})
                    connection.getresponse().read()
                except (OSError,http.client.HTTPException):
                    pass
                finally:
                    connection.close()
            request=threading.Thread(target=ask,daemon=True);request.start()
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                try:
                    record=json.loads(log.read_text());break
                except (OSError,ValueError):time.sleep(.01)
            self.assertIsNotNone(record,'Agent did not start')
            process.send_signal(signal.SIGTERM)
            deadline=time.monotonic()+3
            while not barrier.with_suffix('.cancel').exists() and time.monotonic()<deadline:time.sleep(.01)
            self.assertTrue(barrier.with_suffix('.cancel').exists(),'Cleanup did not reach its barrier')
            if stage=='cancel':process.send_signal(signal.SIGTERM)
            time.sleep(.2)
            self.assertIsNone(process.poll(),'Shutdown must finish cleanup before the server exits')
            release.touch()
            _,stderr=process.communicate(timeout=5)
            self.assertEqual(process.returncode,0,stderr)
            for pid in (record['pid'],record['child']):
                deadline=time.monotonic()+2
                while time.monotonic()<deadline:
                    try:os.kill(pid,0)
                    except ProcessLookupError:break
                    time.sleep(.01)
                with self.assertRaises(ProcessLookupError):os.kill(pid,0)
        finally:
            release.touch()
            pid=record['pid'] if record else (int(barrier.read_text()) if stage=='launch' and barrier.exists() else None)
            if pid:
                try:os.killpg(pid,signal.SIGKILL)
                except ProcessLookupError:pass
            if process.poll() is None:process.kill()
            process.communicate(timeout=5)
            if request:request.join(1)

    def test_sigterm_waits_for_an_inflight_launch_to_be_registered(self):
        self.assert_sigterm_cleanup_at_barrier('launch')

    def test_repeated_sigterm_cannot_interrupt_cancellation(self):
        self.assert_sigterm_cleanup_at_barrier('cancel')

    def test_version_works_without_a_subcommand_or_manifest(self):
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', '--version'],
                                cwd=self.root.parent, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'prd-twin 0.10.0\n')
        self.assertEqual(result.stderr, '')

    def test_package_version_matches_cli_version(self):
        import re
        from prd_twin import __version__
        metadata = (Path(__file__).parents[1] / 'pyproject.toml').read_text()
        self.assertEqual(__version__, re.search(r'^version = "([^"]+)"$', metadata, re.M)[1])
