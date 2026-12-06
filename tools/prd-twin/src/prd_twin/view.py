"""Self-contained canvas graph with a pinned, inline d3-force runtime."""

import json
from pathlib import Path

# Tableau 10 categorical palette, mapped for contrast against the dark canvas.
NODE_COLOURS = {
    'Deployable': '#BAB0AC', 'Entrypoint': '#4E79A7', 'Component': '#F28E2B',
    'DataStore': '#59A14F', 'Queue': '#EDC948', 'External': '#E15759',
    'Prompt': '#B07AA1', 'Module': '#76B7B2', 'Requirement': '#FF9DA7',
    'Document': '#9C755F',
}

# Cool, soft hues distinguish product areas from the stronger node colours.
AREA_COLOURS = ('#8B9EFF', '#5ED9C0', '#D6A0F2', '#A8CE7A', '#E4BA87', '#79CBE8')

# Load dependencies before d3-force's UMD bundle. Keep versions and ISC notices.
VENDOR_FILES = (
    'd3-dispatch-3.0.1.min.js', 'd3-quadtree-3.0.1.min.js',
    'd3-timer-3.0.1.min.js', 'd3-force-3.0.0.min.js',
)
# Tableau 10 categorical hues, brightened for legibility on the dark canvas.
EDGE_COLOURS = {
    'calls': '#72A1D1', 'enqueues': '#FF9D3A', 'consumes': '#78BD68',
    'reads': '#62C7D1', 'writes': '#F04B4B', 'runs_in': '#C08ABD',
    'triggers': '#F4D35E', 'transitions': '#8F7CFF',
    'realized_by': '#C28E6C', 'part_of': '#C0BEC7',
}


def node_areas(model):
    """Assign only exclusive membership; unassigned requirements add no area."""
    membership = {d.id: d.area for d in model.documents if d.area is not None}
    for module in model.modules:
        if module.document in membership:
            membership[module.id] = membership[module.document]
    realized = {}
    for requirement in model.requirements:
        area = requirement.area or membership.get(requirement.module)
        if area is not None:
            membership[requirement.id] = area
            for node in requirement.realized_by:
                realized.setdefault(node, set()).add(area)
    for node, areas in realized.items():
        if len(areas) == 1:
            membership[node] = next(iter(areas))
    return membership


def graph_payload(model):
    """Keep every architecture and PRD node, including deployment/derived links."""
    requirements = {}
    for requirement in model.requirements:
        for node in requirement.realized_by:
            requirements.setdefault(node, []).append(requirement.id)
    modules = {module.id: module for module in model.modules}
    nodes = [dict(id=n.id, name=n.name, kind=n.kind, core=n.core,
                  domain=n.domain, description=n.description,
                  paths=n.paths, requirements=requirements.get(n.id, [])) for n in model.nodes]
    nodes.extend(dict(id=d.id, name=d.title, kind='Document', core='Document',
                      domain=None, description='', paths=[d.path] if d.path else [],
                      uri=d.uri, revision=d.revision) for d in model.documents)
    nodes.extend(dict(id=m.id, name=m.name, kind='Module', core='Module',
                      domain=None, description='', paths=[], document=m.document)
                 for m in model.modules)
    nodes.extend(dict(id=r.id, name=r.title, kind='Requirement', core='Requirement',
                      domain=None, description=r.description, paths=r.paths,
                      scope=r.scope, source=r.source, realizing=r.realized_by,
                      document=modules[r.module].document if r.module in modules else None)
                 for r in model.requirements)
    membership = node_areas(model)
    for node in nodes:
        if node['id'] in membership:
            node['area'] = membership[node['id']]
    return dict(profile=model.profile.name, nodes=nodes,
                areas=[dict(id=a.id, name=a.name, colour=AREA_COLOURS[i % len(AREA_COLOURS)])
                       for i, a in enumerate(model.areas)],
                edges=[dict(source=e.from_id, target=e.to_id, kind=e.kind, core=e.core)
                       for e in [*model.edges, *model.derived_edges()]],
                colours=NODE_COLOURS, edgeColours=EDGE_COLOURS)


def render(model):
    # Escape markup before embedding JSON in a script raw-text element. The UI uses textContent.
    data = json.dumps(graph_payload(model), ensure_ascii=True).replace('&', r'\u0026').replace('<', r'\u003c').replace('>', r'\u003e')
    directory = Path(__file__).parent / 'templates'
    runtime = '\n'.join((directory / 'vendor' / filename).read_text(encoding='utf-8')
                        for filename in VENDOR_FILES)
    template = (directory / 'view.html').read_text(encoding='utf-8')
    # Insert data last so manifest text cannot be interpreted as a template marker.
    return template.replace('__TWIN_RUNTIME__', runtime).replace('__TWIN_DATA__', data)
