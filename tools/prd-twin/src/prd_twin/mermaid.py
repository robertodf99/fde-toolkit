"""Deterministic architecture-only Mermaid with optional PRD filters."""

import re

from .core import STYLES
from .graph import graph_data, project, select_nodes


def _label(value):
    # Mermaid entity codes keep quotes, brackets, directives and markup inside labels.
    return ''.join(char if char.isalnum() or char in ' ._-' else f'#{ord(char)};'
                   for char in value.replace('\n', ' ').replace('\r', ' '))


def render(model, requirement=None, module=None, overview=False, flow=True):
    selected = None if requirement is None and module is None else select_nodes(model, requirement, module)
    projection = project(graph_data(model), selected, overview, flow)
    nodes = {node['id']: node for node in projection['nodes']}
    selected = set(nodes)
    # Escape punctuation, including underscores, so sanitisation is injective and stable.
    ids = {node_id: 'n_' + re.sub(r'[^A-Za-z0-9]', lambda match: f'_{ord(match.group()):02x}', node_id)
           for node_id in nodes}
    parents = {node['id']: node['parent'] for node in nodes.values() if 'parent' in node}
    deployables = set() if overview else {node_id for node_id in selected if nodes[node_id]['core'] == 'Deployable'}
    deployables.update(parents[node_id] for node_id in selected if node_id in parents)
    lines = []
    if requirement is not None:
        record = next(r for r in model.requirements if r.id == requirement)
        title = ' '.join(re.sub(r'''[\x00-\x1f\x7f-\x9f:'"#`]''', ' ', f'{record.id} · {record.title} ({record.source})').split())
        lines.extend(['---', 'title: ' + title, '---'])
    lines.append('flowchart LR')

    def emit(node_id, indent='  '):
        node = nodes[node_id]
        shape = STYLES[node['core']][2].format(label='"' + _label(node['name']) + '"')
        lines.append(f'{indent}{ids[node_id]}{shape}:::{node["core"]}')

    for deployable in sorted(deployables):
        lines.append(f'  subgraph g{ids[deployable]}["{_label(nodes[deployable]["name"])}"]')
        if deployable in selected:
            emit(deployable, '    ')
        for node_id in sorted(selected):
            if parents.get(node_id) == deployable:
                emit(node_id, '    ')
        lines.append('  end')
    for node_id in sorted(selected):
        if node_id not in parents and node_id not in deployables:
            emit(node_id)
    for edge in sorted(projection['edges'], key=lambda e: (e['source'], e['target'], e['kind'])):
        lines.append(f'  {ids[edge["source"]]} -->|"{_label(edge["kind"])}"| {ids[edge["target"]]}')
    for core, (colour, _, _) in STYLES.items():
        lines.append(f'  classDef {core} fill:{colour},stroke:#334155,color:#0f172a')
    return '\n'.join(lines) + '\n'
