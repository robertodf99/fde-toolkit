from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from helpers import copy_fixture, mutate, sample_flow
from prd_twin.model import load_model
from prd_twin.index import build


class IndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = copy_fixture(Path(temp.name) / 'repo')

    def test_rebuild_stores_optional_technology_with_schema_version_three(self):
        path = build(load_model(self.root))
        # A previous disposable index is replaced, never altered in place.
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
            db.execute('CREATE TABLE obsolete (id TEXT)')
        mutate(self.root, 'components/data.yaml',
               lambda d: d['nodes'][1].update(technology="PostgreSQL's test instance"))
        build(load_model(self.root))
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone(), ('3',))
            self.assertEqual(db.execute("SELECT technology FROM node WHERE id='data.store'").fetchone(),
                             ("PostgreSQL's test instance",))
            self.assertEqual(db.execute("SELECT technology FROM node WHERE id='data.jobs'").fetchone(), (None,))
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='obsolete'").fetchone())

    def test_build_is_repeatable_with_derived_edges(self):
        model = load_model(self.root)
        path = build(model)
        self.assertEqual(path, self.root / '.prd-twin/build/twin.sqlite')
        self.assertEqual((path.parent / '.gitignore').read_text().strip(), '*')
        def contents():
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM node').fetchone()[0], 16)
                self.assertEqual(db.execute("SELECT core FROM node WHERE id='data.jobs'").fetchone()[0], 'Queue')
                self.assertEqual(db.execute("SELECT to_id FROM edge WHERE from_id='FR-1' AND core='part_of'").fetchone()[0], 'M-1')
                self.assertEqual(db.execute("SELECT to_id FROM edge WHERE from_id='M-1' AND core='part_of'").fetchone()[0], 'PRD-1')
                self.assertEqual(db.execute("SELECT count(*) FROM edge WHERE core='realized_by'").fetchone()[0], 8)
                self.assertEqual(db.execute("SELECT count(*) FROM edge e JOIN node n ON n.id=e.to_id "
                                            "WHERE e.core='realized_by' AND n.core NOT IN ('Component', 'Entrypoint')")
                                 .fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT core FROM edge WHERE from_id='web.handler' AND to_id='data.store'")
                                 .fetchone()[0], 'writes')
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

    def test_flow_rows_preserve_order_alias_evidence_and_repeatable_bytes(self):
        flow = sample_flow()
        flow[0]['kind'] = 'http_call'
        flow[0]['label'] = "Router's upload"
        flow[0]['paths'].append('docs/prd.md')
        flow[1].pop('paths')
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].update(flow=flow))
        model = load_model(self.root)
        path = build(model)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone(), ('3',))
            self.assertEqual(db.execute('SELECT * FROM flow_step ORDER BY requirement_id, position').fetchall(), [
                ('FR-1', i, step['from'], step['to'], step['kind'],
                 'calls' if i == 1 else step['kind'], step['label']) for i, step in enumerate(flow, 1)])
            self.assertEqual(db.execute('SELECT * FROM flow_step_path ORDER BY position, path').fetchall(), [
                ('FR-1', i, evidence) for i, step in enumerate(flow, 1) for evidence in sorted(step.get('paths', []))])
        before = path.read_bytes()
        build(model)
        self.assertEqual(path.read_bytes(), before)
        mutate(self.root, 'requirements.yaml', lambda d: d['requirements'][0].pop('flow'))
        build(load_model(self.root))
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM flow_step').fetchone(), (0,))
            self.assertEqual(db.execute('SELECT count(*) FROM flow_step_path').fetchone(), (0,))
