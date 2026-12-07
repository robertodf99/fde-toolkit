"""Disposable SQLite index: parameterised inserts, one transaction, atomic replacement."""

import os
from pathlib import Path
import sqlite3
import tempfile

from . import __version__

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE node_kind (kind TEXT PRIMARY KEY, core TEXT NOT NULL, label TEXT);
CREATE TABLE relation_kind (kind TEXT PRIMARY KEY, core TEXT NOT NULL);
CREATE TABLE document (id TEXT PRIMARY KEY, title TEXT NOT NULL, path TEXT, uri TEXT, revision TEXT);
CREATE TABLE module (id TEXT PRIMARY KEY, name TEXT NOT NULL, document_id TEXT);
CREATE TABLE requirement (id TEXT PRIMARY KEY, module_id TEXT, title TEXT NOT NULL, description TEXT NOT NULL, scope TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE requirement_path (requirement_id TEXT NOT NULL, path TEXT NOT NULL);
CREATE TABLE flow_step (requirement_id TEXT NOT NULL, position INTEGER NOT NULL, from_id TEXT NOT NULL, to_id TEXT NOT NULL, kind TEXT NOT NULL, core TEXT NOT NULL, label TEXT NOT NULL, PRIMARY KEY (requirement_id, position));
CREATE TABLE flow_step_path (requirement_id TEXT NOT NULL, position INTEGER NOT NULL, path TEXT NOT NULL);
CREATE TABLE node (id TEXT PRIMARY KEY, kind TEXT NOT NULL, core TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL, domain TEXT NOT NULL, source_file TEXT NOT NULL, technology TEXT);
CREATE TABLE node_path (node_id TEXT NOT NULL, path TEXT NOT NULL);
CREATE TABLE edge (from_id TEXT NOT NULL, to_id TEXT NOT NULL, kind TEXT NOT NULL, core TEXT NOT NULL, source_file TEXT NOT NULL);
CREATE INDEX edge_from ON edge(from_id);
CREATE INDEX edge_to ON edge(to_id);
"""


def build(model, out=None):
    path = Path(out) if out is not None else model.root / '.prd-twin/build/twin.sqlite'
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.resolve() == model.root / '.prd-twin/build':
        (path.parent / '.gitignore').write_text('*\n', encoding='utf-8')
    descriptor, temporary = tempfile.mkstemp(prefix='.twin-', suffix='.sqlite', dir=path.parent)
    os.close(descriptor)
    try:
        connection = sqlite3.connect(temporary)
        try:
            with connection:
                # executescript starts its own transaction; include BEGIN so DDL and data commit together.
                connection.executescript('BEGIN;\n' + SCHEMA)
                connection.executemany('INSERT INTO meta VALUES (?, ?)', [('tool_version', __version__), ('schema_version', '4'), ('profile_name', model.profile.name)])
                connection.executemany('INSERT INTO node_kind VALUES (?, ?, ?)', [(k, v['core'], v.get('label')) for k, v in sorted(model.profile.node_kinds.items())])
                connection.executemany('INSERT INTO relation_kind VALUES (?, ?)', [(k, v['core']) for k, v in sorted(model.profile.relation_kinds.items())])
                connection.executemany('INSERT INTO document VALUES (?, ?, ?, ?, ?)', [(d.id, d.title, d.path, d.uri, d.revision) for d in model.documents])
                connection.executemany('INSERT INTO module VALUES (?, ?, ?)', [(m.id, m.name, m.document) for m in model.modules])
                connection.executemany('INSERT INTO requirement VALUES (?, ?, ?, ?, ?, ?)', [(r.id, r.module, r.title, r.description, r.scope, r.source) for r in model.requirements])
                connection.executemany('INSERT INTO requirement_path VALUES (?, ?)', [(r.id, path) for r in model.requirements for path in r.paths])
                connection.executemany('INSERT INTO flow_step VALUES (?, ?, ?, ?, ?, ?, ?)',
                                       [(r.id, position, s.from_id, s.to_id, s.kind, s.core, s.label)
                                        for r in model.requirements for position, s in enumerate(r.flow, 1)])
                connection.executemany('INSERT INTO flow_step_path VALUES (?, ?, ?)',
                                       [(r.id, position, path) for r in model.requirements
                                        for position, s in enumerate(r.flow, 1) for path in s.paths])
                connection.executemany('INSERT INTO node VALUES (?, ?, ?, ?, ?, ?, ?, ?)', [(n.id, n.kind, n.core, n.name, n.description, n.domain, n.source_file, n.technology) for n in model.nodes])
                connection.executemany('INSERT INTO node_path VALUES (?, ?)', [(n.id, path) for n in model.nodes for path in n.paths])
                connection.executemany('INSERT INTO edge VALUES (?, ?, ?, ?, ?)', [(e.from_id, e.to_id, e.kind, e.core, e.source_file) for e in model.edges + model.derived_edges()])
        finally:
            connection.close()
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path
