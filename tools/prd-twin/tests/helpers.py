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
