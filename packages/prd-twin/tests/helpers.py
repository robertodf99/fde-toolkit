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


def sample_flow():
    return [
        {'from': 'web.router', 'to': 'web.handler', 'kind': 'calls',
         'label': 'Router passes the upload to DocumentService', 'paths': ['apps/api']},
        {'from': 'web.handler', 'to': 'data.blobs', 'kind': 'writes',
         'label': 'Stores the original file', 'paths': ['apps/api']},
        {'from': 'web.handler', 'to': 'data.jobs', 'kind': 'enqueues',
         'label': 'Queues an extraction job', 'paths': ['apps/api']},
        {'from': 'worker.worker', 'to': 'data.jobs', 'kind': 'consumes',
         'label': 'Worker picks up the job', 'paths': ['apps/worker']},
    ]
