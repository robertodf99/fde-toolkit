"""Exercise the release workflow's commands without publishing or using the network."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

import yaml


WORKFLOW = Path(__file__).parents[3] / '.github/workflows/prd-twin-release.yml'


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(WORKFLOW.is_file(), 'PRD Twin release workflow is missing')
        self.workflow = yaml.safe_load(WORKFLOW.read_text())
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = self.root / 'packages/prd-twin'
        (self.package / 'src/prd_twin').mkdir(parents=True)
        (self.package / 'pyproject.toml').write_text('[project]\nversion = "0.10.0"\n')
        (self.package / 'src/prd_twin/__init__.py').write_text('__version__ = "0.10.0"\n')
        (self.package / 'CHANGELOG.md').write_text('# Changelog\n\n## 0.10.0\n')
        self.env = dict(os.environ, HOME=str(self.root), GITHUB_REF_NAME='prd-twin-v0.10.0')

    def run_step(self, job, name):
        step = next(s for s in self.workflow['jobs'][job]['steps'] if s.get('name') == name)
        return subprocess.run(['bash', '-euo', 'pipefail', '-c', step['run']],
                              cwd=self.root, env=self.env, text=True, capture_output=True)

    def test_release_checks_all_version_sources_and_stable_tag(self):
        result = self.run_step('verify', 'Verify release version')
        self.assertEqual(result.returncode, 0, result.stderr)
        for tag in ('hook-me-up-v0.10.0', 'prd-twin-v0.10.0-rc1', 'prd-twin-v0.11.0'):
            with self.subTest(tag=tag):
                self.env['GITHUB_REF_NAME'] = tag
                self.assertNotEqual(self.run_step('verify', 'Verify release version').returncode, 0)
        self.env['GITHUB_REF_NAME'] = 'prd-twin-v0.10.0'
        for path, replacement in (
            ('pyproject.toml', '[project]\nversion = "0.11.0"\n'),
            ('src/prd_twin/__init__.py', '__version__ = "0.11.0"\n'),
            ('CHANGELOG.md', '## 0.9.0\n'),
        ):
            with self.subTest(path=path):
                file = self.package / path
                original = file.read_text()
                file.write_text(replacement)
                self.assertNotEqual(self.run_step('verify', 'Verify release version').returncode, 0)
                file.write_text(original)

    def test_publish_never_changes_latest_and_limits_notes_to_previous_package_tag(self):
        binary = self.root / 'bin'
        binary.mkdir()
        log = self.root / 'gh.json'
        (binary / 'gh').write_text('#!/usr/bin/env python3\nimport json, os, sys\n'
                                  'open(os.environ["GH_LOG"], "w").write(json.dumps(sys.argv[1:]))\n')
        (binary / 'git').write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$FAKE_TAGS"\n')
        for file in binary.iterdir():
            file.chmod(0o755)
        self.env.update(PATH=str(binary) + os.pathsep + os.environ['PATH'], GH_LOG=str(log),
                        GITHUB_REPOSITORY='example/toolkit')
        for tags, previous in (
            ('prd-twin-v0.10.0', None),
            ('prd-twin-v0.2.0\nhook-me-up-v9.0.0\nprd-twin-v0.9.0\n'
             'prd-twin-v0.10.0\nprd-twin-v0.11.0\nprd-twin-v0.9.1-rc1', 'prd-twin-v0.9.0'),
        ):
            with self.subTest(previous=previous):
                self.env['FAKE_TAGS'] = tags
                result = self.run_step('publish', 'Publish the release')
                self.assertEqual(result.returncode, 0, result.stderr)
                args = json.loads(log.read_text())
                self.assertEqual(args[:3], ['release', 'create', 'prd-twin-v0.10.0'])
                self.assertIn('--latest=false', args)
                self.assertNotIn('--latest', args)
                self.assertIn('--generate-notes', args)
                self.assertEqual(args[args.index('--title') + 1], 'PRD Twin v0.10.0')
                if previous:
                    self.assertEqual(args[args.index('--notes-start-tag') + 1], previous)
                else:
                    self.assertNotIn('--notes-start-tag', args)
