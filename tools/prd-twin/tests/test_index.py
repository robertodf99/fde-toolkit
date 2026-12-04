from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from helpers import copy_example, mutate
from prd_twin.model import load_model
from prd_twin.index import build


class IndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_example(Path(temp.name) / 'repo')

    def test_build_is_fast_ignored_and_repeatable_with_derived_edges(self):
        model = load_model(self.root)
        start = time.perf_counter()
        path = build(model)
        self.assertLess(time.perf_counter() - start, 1)
        self.assertEqual(path, self.root / '.prd-twin/build/twin.sqlite')
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
        def contents():
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM node').fetchone()[0], 16)
                self.assertEqual(db.execute("SELECT core FROM node WHERE id='ingestion.jobs'").fetchone()[0], 'Queue')
                self.assertEqual(db.execute("SELECT to_id FROM edge WHERE from_id='F1' AND core='part_of'").fetchone()[0], 'M1')
                self.assertEqual(db.execute("SELECT to_id FROM edge WHERE from_id='M1' AND core='part_of'").fetchone()[0], 'PRD-1')
                self.assertEqual(db.execute("SELECT count(*) FROM edge WHERE core='realized_by'").fetchone()[0], 17)
                return list(db.iterdump())
        before = contents()
        build(model)
        self.assertEqual(before, contents())

    def test_failed_atomic_replace_preserves_previous_index_and_removes_temp(self):
        model = load_model(self.root)
        path = build(model)
        previous = path.read_bytes()
        with patch('prd_twin.index.os.replace', side_effect=OSError('simulated disk failure')):
            with self.assertRaises(OSError):
                build(model)
        self.assertEqual(path.read_bytes(), previous)
        self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ['.gitignore', 'twin.sqlite'])

    def test_build_cli_refuses_invalid_input_without_replacing_index(self):
        path = build(load_model(self.root))
        previous = path.read_bytes()
        mutate(self.root, 'components/api.yaml', lambda d: d['nodes'][0].update(kind='missing'))
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'build', '--root', str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(path.read_bytes(), previous)

    def test_build_cli_supports_custom_output_and_reports_io_failure(self):
        output = self.root / 'artifact/custom.sqlite'
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'build', '--root', str(self.root), '--out', str(output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.is_file())
        result = subprocess.run([sys.executable, '-m', 'prd_twin.cli', 'build', '--root', str(self.root), '--out', str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
