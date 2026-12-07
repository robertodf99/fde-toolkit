"""Read versioned YAML; validation always precedes model construction."""

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Dict, List, Optional

import yaml
from jsonschema import Draft202012Validator


MOUNT_REFERENCE_ERROR = 'record a mount-independent reference, not a local path'


def is_local_document_uri(value):
    def local_path(text):
        return text.startswith(('/', '~')) or bool(re.match(r'^[A-Za-z]:/', text))

    value = value.strip()
    scheme, separator, reference = value.partition(':')
    reference = reference.strip()
    if '\\' in value or '..' in (reference if separator else value).split('/'):
        return True
    if local_path(value):
        return True
    if scheme.lower() == 'file':
        return True
    if reference.startswith('//') and scheme.lower() != 'local':
        return reference.startswith('///')
    return bool(separator) and local_path(reference)


@dataclass(frozen=True)
class Issue:
    level: str
    file: str
    msg: str

    def __str__(self):
        return f"{self.file}: {self.level}: {self.msg}"


class ManifestError(Exception):
    def __init__(self, issues):
        self.issues = issues
        super().__init__('\n'.join(str(issue) for issue in issues))


@dataclass
class Profile:
    name: str
    node_kinds: Dict[str, dict]
    relation_kinds: Dict[str, dict]
    source_file: str


@dataclass
class Area:
    id: str
    name: str
    source_file: str


@dataclass
class Document:
    id: str
    title: str
    source_file: str
    path: Optional[str] = None
    uri: Optional[str] = None
    revision: Optional[str] = None
    area: Optional[str] = None
    description: str = ""


@dataclass
class Module:
    id: str
    name: str
    document: Optional[str]
    source_file: str
    description: str = ""


@dataclass
class FlowStep:
    from_id: str
    to_id: str
    kind: str
    core: str
    label: str
    paths: List[str] = field(default_factory=list)


@dataclass
class Requirement:
    id: str
    module: Optional[str]
    title: str
    description: str
    realized_by: List[str]
    source_file: str
    scope: str = "architecture"
    source: str = "document"
    paths: List[str] = field(default_factory=list)
    area: Optional[str] = None
    flow: List[FlowStep] = field(default_factory=list)


@dataclass
class Node:
    id: str
    kind: str
    core: str
    name: str
    description: str
    domain: str
    source_file: str
    paths: List[str] = field(default_factory=list)
    technology: Optional[str] = None


@dataclass
class Edge:
    from_id: str
    to_id: str
    kind: str
    core: str
    source_file: str


@dataclass
class Model:
    root: Path
    profile: Profile
    documents: List[Document]
    modules: List[Module]
    requirements: List[Requirement]
    nodes: List[Node]
    edges: List[Edge]
    areas: List[Area] = field(default_factory=list)

    def derived_edges(self):
        edges = [Edge(m.id, m.document, 'part_of', 'part_of', m.source_file) for m in self.modules if m.document is not None]
        for requirement in self.requirements:
            if requirement.module is not None:
                edges.append(Edge(requirement.id, requirement.module, 'part_of', 'part_of', requirement.source_file))
            edges.extend(Edge(requirement.id, node, 'realized_by', 'realized_by', requirement.source_file)
                         for node in requirement.realized_by)
        return edges


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML with duplicate mappings rejected rather than overwritten."""


def _mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in result
        except TypeError as error:
            raise yaml.constructor.ConstructorError(None, None, 'mapping keys must be scalar', key_node.start_mark) from error
        if duplicate:
            raise yaml.constructor.ConstructorError(None, None, f'duplicate key: {key}', key_node.start_mark)
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def load_model(root):
    root = Path(root).resolve()
    directory = root / '.prd-twin'
    if not directory.is_dir():
        raise OSError(f'No .prd-twin directory in {root}')
    issues = []

    def read(path, schema_name):
        source = path.relative_to(root).as_posix()
        try:
            data = yaml.load(path.read_text(encoding='utf-8'), Loader=UniqueKeyLoader)
        except yaml.YAMLError as error:
            issues.append(Issue('error', source, f'Invalid YAML: {error}'))
            return None
        schema_path = Path(__file__).parent / 'schemas' / (schema_name + '.schema.json')
        schema = json.loads(schema_path.read_text(encoding='utf-8'))
        errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: str(list(e.path)))
        for error in errors:
            location = '.'.join(str(part) for part in error.path) or '<root>'
            parts = list(error.path)
            message = error.message
            if (schema_name == 'requirements' and len(parts) == 3 and parts[0] == 'documents'
                    and parts[2] == 'uri' and isinstance(error.instance, str)
                    and is_local_document_uri(error.instance)):
                message = MOUNT_REFERENCE_ERROR
            issues.append(Issue('error', source, f'{location}: {message}'))
        return data

    profile_data = read(directory / 'profile.yaml', 'profile')
    requirement_path = directory / 'requirements.yaml'
    requirements = read(requirement_path, 'requirements') if requirement_path.exists() else {'version': 1}
    components = [(path, read(path, 'components')) for path in sorted((directory / 'components').glob('*.yaml'))]
    if issues:
        raise ManifestError(issues)
    profile = Profile(source_file='.prd-twin/profile.yaml', **{k: v for k, v in profile_data.items() if k != 'version'})
    source = '.prd-twin/requirements.yaml'
    areas = [Area(source_file=source, **data) for data in requirements.get('areas', [])]
    documents = [Document(source_file=source, **data) for data in requirements.get('documents', [])]
    modules = [Module(source_file=source, **{'document': None, **data}) for data in requirements.get('modules', [])]
    required = []
    for data in requirements.get('requirements', []):
        fields = {key: value for key, value in data.items() if key != 'flow'}
        flow = [FlowStep(step['from'], step['to'], step['kind'],
                         profile.relation_kinds.get(step['kind'], {}).get('core', ''),
                         step['label'], step.get('paths', [])) for step in data.get('flow', [])]
        required.append(Requirement(source_file=source, flow=flow, **{'module': None, **fields}))
    nodes, edges = [], []
    for path, data in components:
        source = path.relative_to(root).as_posix()
        for node in data['nodes']:
            core = profile.node_kinds.get(node['kind'], {}).get('core', '')
            nodes.append(Node(core=core, domain=data['domain'], source_file=source, **node))
        for edge in data['relations']:
            core = profile.relation_kinds.get(edge['kind'], {}).get('core', '')
            edges.append(Edge(edge['from'], edge['to'], edge['kind'], core, source))
    return Model(root, profile, documents, modules, required, nodes, edges, areas)
