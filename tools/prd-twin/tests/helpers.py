from pathlib import Path
import shutil
import yaml

EXAMPLE = Path(__file__).parents[1] / 'examples/invoice-extraction'


def copy_example(destination):
    shutil.copytree(EXAMPLE, destination, ignore=shutil.ignore_patterns('build'))
    return destination.resolve()


def mutate(root, filename, change):
    path = root / '.prd-twin' / filename
    data = yaml.safe_load(path.read_text())
    change(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))
