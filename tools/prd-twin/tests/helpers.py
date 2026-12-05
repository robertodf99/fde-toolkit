from pathlib import Path
import shutil
import yaml

FIXTURE = Path(__file__).parent / 'fixtures/sample'


def copy_fixture(destination):
    shutil.copytree(FIXTURE, destination, ignore=shutil.ignore_patterns('build'))
    return destination.resolve()


def mutate(root, filename, change):
    path = root / '.prd-twin' / filename
    data = yaml.safe_load(path.read_text())
    change(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


def large_fixture(destination):
    """Fictional 1,027-node / 4,400-edge manifest; never uses application data."""
    directory = destination / '.prd-twin'
    (directory / 'components').mkdir(parents=True)
    def write(name, data):
        (directory / name).write_text(yaml.safe_dump({'version': 1, **data}, sort_keys=False))
    write('profile.yaml', {'name': 'Synthetic architecture', 'node_kinds': {
        'container': {'core': 'Deployable'}, 'service': {'core': 'Component'},
        'queue': {'core': 'Queue'}, 'store': {'core': 'DataStore'}, 'external': {'core': 'External'}},
        'relation_kinds': {kind: {'core': kind} for kind in ['runs_in', 'calls', 'reads', 'enqueues']}})
    nodes, edges = [], []
    def node(id, kind, name):
        nodes.append({'id': id, 'kind': kind, 'name': name, 'description': 'Synthetic architecture evidence.'})
    def edge(source, target, kind):
        edges.append({'from': source, 'to': target, 'kind': kind})
    for i in range(10):
        node(f'host.{i}', 'container', f'Service group {i + 1}')
    for kind, count in [('queue', 5), ('store', 6), ('external', 6)]:
        for i in range(count):
            node(f'{kind}.{i}', kind, f'{kind.title()} {i + 1}')
    for i in range(1000):
        id = f'component.{i}'
        node(id, 'service', f'Component {i}')
        edge(id, f'host.{i // 100}', 'runs_in')
        edge(id, f'component.{(i + 1) % 1000}', 'calls')
        edge(id, f'store.{i % 6}', 'reads')
        edge(id, f'queue.{i % 5}', 'enqueues')
        if i < 400:
            edge(id, f'external.{i % 6}', 'calls')
    write('components/system.yaml', {'domain': 'synthetic', 'nodes': nodes, 'relations': edges})
    (destination / 'prd.md').write_text('# Synthetic requirements\n')
    write('requirements.yaml', {'documents': [{'id': 'PRD', 'title': 'Synthetic PRD', 'path': 'prd.md'}],
        'modules': [{'id': 'M-1', 'name': 'Complete system', 'document': 'PRD'}],
        'requirements': [
            {'id': 'FR-1', 'module': 'M-1', 'title': 'Read one store', 'description': '', 'realized_by': ['component.0', 'store.0']},
            {'id': 'ALL', 'module': 'M-1', 'title': 'Full architecture', 'description': '', 'realized_by': [n['id'] for n in nodes]}]})
    return destination.resolve()
