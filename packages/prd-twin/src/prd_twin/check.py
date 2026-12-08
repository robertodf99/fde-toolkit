"""Cheap semantic and evidence drift checks, without inspecting application code."""

from collections import Counter
from pathlib import Path

from .model import Issue, MOUNT_REFERENCE_ERROR, is_local_document_uri


def safe_path(root, path, must_exist=True):
    """Resolve existing evidence without allowing absolute paths or root escapes."""
    try:
        if not isinstance(path, str) or not path or Path(path).is_absolute():
            return None
        target = (root / path).resolve()
        if not target.is_relative_to(root) or (must_exist and not target.exists()):
            return None
        return target
    except (OSError, ValueError, RuntimeError):
        return None


def check(model):
    issues = []

    def issue(item, message, level='error'):
        issues.append(Issue(level, item.source_file, message))

    seen = {}
    areas = set()
    for area in model.areas:
        if area.id in areas:
            issue(area, f'Duplicate area id {area.id}')
        areas.add(area.id)
    for item in model.documents + model.requirements:
        if item.area is not None and item.area not in areas:
            issue(item, f'Unknown area {item.area} for {item.id}')
    for item in model.documents + model.modules + model.requirements + model.nodes:
        if item.id in seen:
            issue(item, f'Duplicate id {item.id} (first declared in {seen[item.id]})')
        seen[item.id] = item.source_file
    nodes = {node.id: node for node in model.nodes}
    modules = {module.id: module for module in model.modules}
    documents = {document.id for document in model.documents}
    linked = set()
    deployments = Counter()
    for node in model.nodes:
        if node.kind not in model.profile.node_kinds:
            issue(node, f'Unknown node kind {node.kind} for {node.id}')
    for edge in model.edges:
        if edge.kind not in model.profile.relation_kinds:
            issue(edge, f'Unknown relation kind {edge.kind}')
        for endpoint in [edge.from_id, edge.to_id]:
            if endpoint not in nodes:
                issue(edge, f'Unknown relation endpoint {endpoint}')
            linked.add(endpoint)
        if edge.core == 'runs_in':
            deployments[edge.from_id] += 1
            if edge.to_id in nodes and nodes[edge.to_id].core != 'Deployable':
                issue(edge, f'runs_in target {edge.to_id} is not a Deployable', 'warning')
    for module in model.modules:
        if not module.description:
            issue(module, f'Module {module.id} has no description', 'warning')
        if module.document is not None and module.document not in documents:
            issue(module, f'Unknown document {module.document} for {module.id}')
    for document in model.documents:
        if not document.description:
            issue(document, f'Document {document.id} has no description', 'warning')
        if document.uri is not None and is_local_document_uri(document.uri):
            issue(document, f'Document {document.id}: {MOUNT_REFERENCE_ERROR}')
        if document.revision is not None and document.uri is None:
            issue(document, f'Document {document.id} revision requires uri')
    declared_relations = {(e.from_id, e.to_id, e.core) for e in model.edges}
    for requirement in model.requirements:
        if requirement.module is not None and requirement.module not in modules:
            issue(requirement, f'Unknown module {requirement.module} for {requirement.id}')
        owner = modules.get(requirement.module)
        if requirement.source == 'document' and (owner is None or owner.document not in documents):
            issue(requirement, f'Requirement {requirement.id} has source document but no document; mark it inferred')
        if requirement.source == 'inferred' and requirement.module is not None:
            issue(requirement, f'Requirement {requirement.id}: inferred requirement must not have a module')
        if requirement.scope == 'architecture' and not requirement.realized_by:
            issue(requirement, f'Requirement {requirement.id} has no realization', 'warning')
        for node in requirement.realized_by:
            if node not in nodes:
                issue(requirement, f'Unknown realized_by {node} for {requirement.id}')
            elif nodes[node].core not in {'Component', 'Entrypoint'}:
                issue(requirement, f'Requirement {requirement.id} realized_by {node} has core {nodes[node].core}; '
                      'only Component or Entrypoint nodes realize requirements', 'warning')
            linked.add(node)
        touched = set()
        previous = set()
        for position, step in enumerate(requirement.flow, 1):
            prefix = f'Requirement {requirement.id} flow step {position}'
            endpoints = {step.from_id, step.to_id}
            touched.update(endpoints)
            for endpoint in sorted(endpoints):
                if endpoint not in nodes:
                    issue(requirement, f'{prefix}: unknown node {endpoint}')
            if step.kind not in model.profile.relation_kinds:
                issue(requirement, f'{prefix}: unknown relation kind {step.kind}')
            elif (step.from_id, step.to_id, step.core) not in declared_relations:
                issue(requirement, f'{prefix}: no declared relation {step.from_id} -> {step.to_id} ({step.kind})')
            if previous and not previous.intersection(endpoints):
                issue(requirement, f'{prefix} shares no node with step {position - 1}', 'warning')
            previous = endpoints
        if requirement.flow and not touched.intersection(requirement.realized_by):
            issue(requirement, f'Requirement {requirement.id} flow touches no realized_by node', 'warning')
        if len(requirement.flow) > 10:
            issue(requirement, f'Requirement {requirement.id} flow has {len(requirement.flow)} steps; prefer at most 10', 'warning')
    for node in model.nodes:
        if node.id not in linked:
            issue(node, f'Orphan node {node.id}', 'warning')
        if deployments[node.id] > 1:
            issue(node, f'Node {node.id} has more than one runs_in', 'warning')
    for item in model.nodes + model.documents + model.requirements:
        paths = item.paths if hasattr(item, 'paths') else ([item.path] if item.path else [])
        if hasattr(item, 'flow'):
            paths = paths + [path for step in item.flow for path in step.paths]
        for path in paths:
            target = safe_path(model.root, path, must_exist=False)
            if target is None:
                issue(item, f'Path must be relative to root and remain inside it: {path}')
            elif not target.exists():
                issue(item, f'Declared path does not exist: {path}')
    return issues
