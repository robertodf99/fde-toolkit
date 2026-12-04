"""One HTML document with inline graph data and a pinned Cytoscape runtime."""

import json
from pathlib import Path

from .core import STYLES
from .mermaid import deployment_parents


def render(model):
    parents = deployment_parents(model)
    payload = {
        'profile': model.profile.name,
        'nodes': [dict(id=n.id, name=n.name, kind=n.kind, core=n.core,
                       description=n.description, paths=n.paths,
                       requirements=[r.id for r in model.requirements if n.id in r.realized_by],
                       **({'parent': parents[n.id]} if n.id in parents else {})) for n in model.nodes],
        'edges': [dict(source=e.from_id, target=e.to_id, kind=e.kind, core=e.core) for e in model.edges
                  if not (e.core == 'runs_in' and parents.get(e.from_id) == e.to_id)],
        'modules': [dict(id=m.id, name=m.name) for m in model.modules],
        'requirements': [dict(id=r.id, module=r.module, title=r.title, nodes=r.realized_by) for r in model.requirements],
        'styles': {core: dict(colour=style[0], shape=style[1]) for core, style in STYLES.items()},
    }
    # Escape markup before embedding JSON in a script raw-text element. The UI uses textContent.
    data = json.dumps(payload, ensure_ascii=True).replace('&', r'\u0026').replace('<', r'\u003c').replace('>', r'\u003e')
    template = (Path(__file__).parent / 'templates/view.html').read_text(encoding='utf-8')
    return template.replace('__TWIN_DATA__', data)
