from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from prd_twin.model import load_model
from prd_twin.check import check
from prd_twin.index import build
from prd_twin.mermaid import render


class CqrsTests(unittest.TestCase):
    def test_profile_aliases_index_as_closed_core_kinds_and_relations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'cqrs'
            shutil.copytree(Path(__file__).parent / 'fixtures/cqrs', root)
            model = load_model(root)
            self.assertEqual(check(model), [])
            with closing(sqlite3.connect(build(model))) as db:
                self.assertEqual(db.execute("SELECT core FROM node WHERE kind='command_bus'").fetchone()[0], 'Queue')
                self.assertEqual(db.execute("SELECT core FROM node WHERE kind='command_handler'").fetchone()[0], 'Component')
                self.assertEqual(db.execute("SELECT core FROM edge WHERE kind='dispatches'").fetchone()[0], 'calls')
                self.assertEqual(db.execute("SELECT core FROM edge WHERE kind='handles'").fetchone()[0], 'consumes')
            graph = render(model)
            self.assertIn(':::Queue', graph)
            self.assertIn('-->|"dispatches"|', graph)
