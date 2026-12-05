"""Public-content checks; deployment-specific terms are supplied only by the caller."""

import os
from pathlib import Path
import re
import subprocess
import unittest

MODULE = Path(__file__).resolve().parents[1]


class PrivacyTests(unittest.TestCase):
    def test_entire_module_uses_generic_public_content(self):
        self.assertFalse((MODULE / 'examples').exists())
        result = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '--', '.'],
                                cwd=MODULE, text=True, capture_output=True, check=True)
        for name in sorted(set(result.stdout.splitlines())):
            path = MODULE / name
            if not path.is_file():
                continue
            with self.subTest(path=name):
                text = path.read_text()
                self.assertIsNone(re.search(r'/(?:Users|home)/[^/\s]+', name + '\n' + text), name)
                self.assertIsNone(re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text), name)
                self.assertIsNone(re.search(r'(?i)\bUC\d+\b|use\s+case', name + '\n' + text), name)
                for term in os.environ.get('PRD_TWIN_PRIVATE_TERMS', '').split(','):
                    if term.strip():
                        self.assertFalse(term.strip().lower() in (name + '\n' + text).lower(), name)
