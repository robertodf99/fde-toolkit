import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from agent import build_command, check_agent, valid_answer

FAKE = str(Path(__file__).parent / 'fake-claude')
DRAFT = {'subject': 'Update', 'text': 'Hi team,\nThe update is ready.', 'html': '<b>Hi team,</b>'}


class AgentTest(unittest.TestCase):
    def test_command_has_no_draft_or_tools(self):
        command = build_command({'claude': FAKE})
        self.assertNotIn(DRAFT['text'], ' '.join(command))
        self.assertEqual(command[command.index('--model') + 1], 'haiku')
        self.assertEqual(command[command.index('--tools') + 1], '')
        self.assertEqual(json.loads(command[command.index('--mcp-config') + 1]), {'mcpServers': {}})
        for flag in ['--restricted', '--no-session-persistence', '--strict-mcp-config']:
            self.assertIn(flag, command)

    def test_ok_and_flags(self):
        for mode, ok in [('ok', True), ('flags', False)]:
            with self.subTest(mode=mode), patch.dict(os.environ, {'FAKE_CLAUDE_MODE': mode}):
                result = check_agent(DRAFT, [], {'claude': FAKE})
                self.assertEqual(result['agent'], 'ok')
                self.assertEqual(result['ok'], ok)

    def test_errors_disabled_and_missing(self):
        for mode in ['exit', 'garbage', 'invalid']:
            with self.subTest(mode=mode), patch.dict(os.environ, {'FAKE_CLAUDE_MODE': mode}):
                result = check_agent(DRAFT, [], {'claude': FAKE})
                self.assertEqual(result, {'agent': 'error', 'ok': False, 'flags': []})
        self.assertEqual(check_agent(DRAFT, [], {'claude': '/nonexistent/claude'})['agent'], 'error')
        self.assertEqual(check_agent(DRAFT, [], {'agent': False})['agent'], 'disabled')

    def test_timeout_kills_descendant(self):
        with tempfile.TemporaryDirectory() as directory:
            pid_path = Path(directory) / 'child.pid'
            with patch.dict(os.environ, {'FAKE_CLAUDE_MODE': 'sleep', 'FAKE_CHILD_PID': str(pid_path)}):
                start = time.monotonic()
                result = check_agent(DRAFT, [], {'claude': FAKE, 'timeout_seconds': 0.3})
            self.assertEqual(result['agent'], 'timeout')
            self.assertLess(time.monotonic() - start, 3)
            pid = int(pid_path.read_text())
            # A killed orphan can briefly remain a zombie on Linux.
            import subprocess
            state = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
            self.assertTrue(not state or state.startswith('Z'), state)

    def test_schema_is_strict(self):
        self.assertTrue(valid_answer({'ok': True, 'flags': []}))
        for count, valid in [(120, True), (121, False)]:
            self.assertEqual(valid_answer({'ok': False, 'flags': [
                {'rule': 'agent', 'message': 'A concrete defect.', 'excerpt': '😀' * count}]}), valid)
        for answer in [None, [], {'ok': 1, 'flags': []}, {'ok': True, 'flags': [], 'x': 1},
                       {'ok': True, 'flags': [{'rule': 'agent', 'message': 'Defect', 'excerpt': ''}]},
                       {'ok': False, 'flags': []},
                       {'ok': False, 'flags': [{'rule': 'agent', 'message': 'Defect', 'excerpt': 'x' * 121}]}]:
            self.assertFalse(valid_answer(answer), answer)


if __name__ == '__main__':
    unittest.main()
