"""Architecture projection rules shared by the HTML payload and Mermaid export."""

OVERVIEW_KINDS = frozenset({'Deployable', 'Queue', 'DataStore', 'External'})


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


def graph_data(model):
    parents = deployment_parents(model)
    requirements = {}
    for requirement in model.requirements:
        for node in requirement.realized_by:
            requirements.setdefault(node, []).append(requirement.id)
    return {
        'nodes': [dict(id=n.id, name=n.name, kind=n.kind, core=n.core,
                       description=n.description, paths=n.paths,
                       requirements=requirements.get(n.id, []),
                       **({'parent': parents[n.id]} if n.id in parents else {})) for n in model.nodes],
        'edges': [dict(source=e.from_id, target=e.to_id, kind=e.kind, core=e.core) for e in model.edges
                  if not (e.core == 'runs_in' and parents.get(e.from_id) == e.to_id)],
    }


def project(data, selected=None, overview=False):
    """Filter original endpoints first; deployment context never introduces edges."""
    nodes = {node['id']: node for node in data['nodes']}
    selected = set(nodes) if selected is None else set(selected)
    edges = [edge for edge in data['edges'] if edge['source'] in selected and edge['target'] in selected]
    if not overview:
        visible = selected | {nodes[id]['parent'] for id in selected if 'parent' in nodes[id]}
        return {'nodes': [node for node in data['nodes'] if node['id'] in visible], 'edges': edges}

    def lift(id):
        node = nodes[id]
        return id if node['core'] in OVERVIEW_KINDS else node.get('parent', id)

    visible = {lift(id) for id in selected if nodes[lift(id)]['core'] in OVERVIEW_KINDS}
    groups = {}
    for edge in edges:
        source, target = lift(edge['source']), lift(edge['target'])
        if source == target or source not in visible or target not in visible:
            continue
        group = groups.setdefault((source, target), {'kinds': set(), 'count': 0})
        group['kinds'].add(edge['kind'])
        group['count'] += 1
    aggregates = []
    for (source, target), group in sorted(groups.items()):
        kinds = sorted(group['kinds'])
        aggregates.append(dict(source=source, target=target, kinds=kinds, count=group['count'],
                               kind=f"{', '.join(kinds)} ({group['count']})"))
    return {'nodes': [{key: value for key, value in node.items() if key != 'parent'}
                      for node in data['nodes'] if node['id'] in visible], 'edges': aggregates}
