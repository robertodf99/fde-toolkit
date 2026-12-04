"""Deterministic architecture-only Mermaid with optional PRD filters."""

import re

from .core import STYLES


def select_nodes(model, requirement=None, module=None):
    if requirement is not None:
        requirements = [r for r in model.requirements if r.id == requirement]
        if not requirements:
            raise ValueError(f'Unknown requirement {requirement}')
    elif module is not None:
        if module not in {m.id for m in model.modules}:
            raise ValueError(f'Unknown module {module}')
        requirements = [r for r in model.requirements if r.module == module]
    else:
        return {node.id for node in model.nodes}
    return {node for r in requirements for node in r.realized_by}


def deployment_parents(model):
    """Use the first valid deployment, deterministically; multiple runs_in warns."""
    nodes = {node.id: node for node in model.nodes}
    parents = {}
    for edge in sorted(model.edges, key=lambda e: (e.from_id, e.to_id, e.kind)):
        if (edge.core == 'runs_in' and edge.from_id in nodes and edge.to_id in nodes
                and nodes[edge.from_id].core != 'Deployable' and nodes[edge.to_id].core == 'Deployable'):
            parents.setdefault(edge.from_id, edge.to_id)
    return parents


def _label(value):
    # Mermaid entity codes keep quotes, brackets, directives and markup inside labels.
    return ''.join(char if char.isalnum() or char in ' ._-' else f'#{ord(char)};'
                   for char in value.replace('\n', ' ').replace('\r', ' '))


def render(model, requirement=None, module=None):
    selected = select_nodes(model, requirement, module)
    nodes = {node.id: node for node in model.nodes}
    # Escape punctuation, including underscores, so sanitisation is injective and stable.
    ids = {node_id: 'n_' + re.sub(r'[^A-Za-z0-9]', lambda match: f'_{ord(match.group()):02x}', node_id)
           for node_id in nodes}
    parents = deployment_parents(model)
    deployables = {node_id for node_id in selected if nodes[node_id].core == 'Deployable'}
    deployables.update(parents[node_id] for node_id in selected if node_id in parents)
    lines = ['flowchart LR']

    def emit(node_id, indent='  '):
        node = nodes[node_id]
        shape = STYLES[node.core][2].format(label='"' + _label(node.name) + '"')
        lines.append(f'{indent}{ids[node_id]}{shape}:::{node.core}')

    for deployable in sorted(deployables):
        lines.append(f'  subgraph g{ids[deployable]}["{_label(nodes[deployable].name)}"]')
        if deployable in selected:
            emit(deployable, '    ')
        for node_id in sorted(selected):
            if parents.get(node_id) == deployable:
                emit(node_id, '    ')
        lines.append('  end')
    for node_id in sorted(selected):
        if node_id not in parents and node_id not in deployables:
            emit(node_id)
    for edge in sorted(model.edges, key=lambda e: (e.from_id, e.to_id, e.kind)):
        if edge.core == 'runs_in' and parents.get(edge.from_id) == edge.to_id:
            continue
        if edge.from_id in selected and edge.to_id in selected:
            lines.append(f'  {ids[edge.from_id]} -->|"{_label(edge.kind)}"| {ids[edge.to_id]}')
    for core, (colour, _, _) in STYLES.items():
        lines.append(f'  classDef {core} fill:{colour},stroke:#334155,color:#0f172a')
    return '\n'.join(lines) + '\n'
