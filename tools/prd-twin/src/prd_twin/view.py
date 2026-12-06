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

# Load dependencies before d3-force's UMD bundle. Keep versions and ISC notices.
VENDOR_FILES = (
    'd3-dispatch-3.0.1.min.js', 'd3-quadtree-3.0.1.min.js',
    'd3-timer-3.0.1.min.js', 'd3-force-3.0.0.min.js',
)
# Tableau 10 categorical hues, brightened for legibility on the dark canvas.
EDGE_COLOURS = {
    'calls': '#72A1D1', 'enqueues': '#FF9D3A', 'consumes': '#78BD68',
    'reads': '#62C7D1', 'writes': '#F4777C', 'runs_in': '#C08ABD',
    'triggers': '#F4D35E', 'transitions': '#F5A4B5',
    'realized_by': '#C28E6C', 'part_of': '#C0BEC7',
}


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
    return dict(profile=model.profile.name, nodes=nodes,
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
