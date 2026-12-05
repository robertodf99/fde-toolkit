"""One HTML document with inline graph data and a pinned Cytoscape runtime."""

import json
from pathlib import Path

from .core import STYLES
from .graph import graph_data


def render(model):
    payload = {
        **graph_data(model),
        'profile': model.profile.name,
        'defaultLevel': 'overview' if len(model.nodes) > 150 else 'detail',
        'documents': [dict(id=d.id, title=d.title, path=d.path, uri=d.uri, revision=d.revision) for d in model.documents],
        'modules': [dict(id=m.id, name=m.name) for m in model.modules],
        'requirements': [dict(id=r.id, module=r.module, title=r.title, description=r.description, scope=r.scope, source=r.source, paths=r.paths, nodes=r.realized_by) for r in model.requirements],
        'styles': {core: dict(colour=style[0], shape=style[1]) for core, style in STYLES.items()},
    }
    # Escape markup before embedding JSON in a script raw-text element. The UI uses textContent.
    data = json.dumps(payload, ensure_ascii=True).replace('&', r'\u0026').replace('<', r'\u003c').replace('>', r'\u003e')
    template = (Path(__file__).parent / 'templates/view.html').read_text(encoding='utf-8')
    return (template.replace('__TWIN_DATA__', data)
            .replace('__MODULE_HIDDEN__', '' if model.modules else 'hidden')
            .replace('__REQUIREMENT_HIDDEN__', '' if model.requirements else 'hidden'))
