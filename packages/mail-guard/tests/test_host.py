import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

HOST = Path(__file__).resolve().parents[1] / 'host/mail_guard_host.py'
FAKE = str(Path(__file__).parent / 'fake-claude')


def frame(value):
    data = json.dumps(value).encode()
    return struct.pack('=I', len(data)) + data


class HostTest(unittest.TestCase):
    def run_host(self, data, config=None, mode='ok'):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / '.config/mail-guard/config.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(config if config is not None else {'claude': FAKE}))
            result = subprocess.run([sys.executable, '-B', str(HOST)], input=data,
                                    capture_output=True, timeout=5,
                                    env=dict(os.environ, HOME=home, FAKE_CLAUDE_MODE=mode,
                                             PYTHONDONTWRITEBYTECODE='1'))
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            length = struct.unpack('=I', result.stdout[:4])[0]
            self.assertEqual(len(result.stdout[4:]), length)
            # Only config, never draft or output files, may exist under HOME.
            self.assertEqual([p for p in Path(home).rglob('*') if p.is_file()], [path])
            self.assertNotIn(b'PRIVATE-BODY', result.stderr)
            return json.loads(result.stdout[4:])

    def test_clean_and_rule_hits_survive_agent_ok(self):
        self.assertEqual(self.run_host(frame({'text': 'PRIVATE-BODY'})), {'ok': True, 'flags': [], 'agent': 'ok'})
        result = self.run_host(frame({'text': 'PRIVATE-BODY\nTODO'}))
        self.assertFalse(result['ok'])
        self.assertEqual(result['agent'], 'ok')
        self.assertIn('placeholder', [f['rule'] for f in result['flags']])

    def test_agent_failures_and_disabled(self):
        for mode, status in [('garbage', 'error'), ('exit', 'error'), ('sleep', 'timeout')]:
            result = self.run_host(frame({'text': 'PRIVATE-BODY'}), {'claude': FAKE, 'timeout_seconds': 0.3}, mode)
            self.assertFalse(result['ok'])
            self.assertEqual(result['agent'], status)
        self.assertEqual(self.run_host(frame({}), {'agent': False})['agent'], 'disabled')
        self.assertEqual(self.run_host(frame({}), {'claude': '/nonexistent/claude'})['agent'], 'error')

    def test_bad_frames_and_drafts(self):
        for data in [b'', b'\x01', struct.pack('=I', 20) + b'{}', struct.pack('=I', 2) + b'xx',
                     struct.pack('=I', 2**31), frame([]), frame({'text': 3}),
                     frame({'to': ['alex@example.com']}), frame({'attachments': [4]}),
                     frame({'html': None})]:
            with self.subTest(data=data[:30]):
                result = self.run_host(data)
                self.assertFalse(result['ok'])
                self.assertEqual(result['agent'], 'error')
                self.assertEqual(result['flags'][0]['rule'], 'helper-error')

    def test_invalid_config_fails_closed(self):
        for config in [[], {'agent': 'yes'}, {'timeout_seconds': -1}, {'rules': []},
                       {'rules': {'placeholder': {'phrases': [3]}}}, {'rules': {'placeholder': {'enabled': 'no'}}}]:
            result = self.run_host(frame({'text': 'PRIVATE-BODY'}), config)
            self.assertFalse(result['ok'])
            self.assertEqual(result['flags'][0]['rule'], 'helper-error')


if __name__ == '__main__':
    unittest.main()
