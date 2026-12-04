"""Small CI-friendly command line interface."""

import argparse
from pathlib import Path
import sys

from .check import check
from .model import load_model, ManifestError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='prd-twin', description='Map PRD requirements to architecture from .prd-twin YAML.')
    commands = parser.add_subparsers(dest='command', required=True)
    check_parser = commands.add_parser('check', help='Validate the manifest and evidence paths')
    check_parser.add_argument('--root', type=Path, default=Path.cwd(), help='Repository root (default: current directory)')
    check_parser.add_argument('--strict', action='store_true', help='Treat warnings as failures')
    args = parser.parse_args(argv)
    try:
        model = load_model(args.root)
        issues = check(model)
        for issue in issues:
            print(issue, file=sys.stderr)
        if any(issue.level == 'error' for issue in issues) or (args.strict and issues):
            return 1
        print('PRD Twin: check passed')
        return 0
    except ManifestError as error:
        for issue in error.issues:
            print(issue, file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as error:
        print(f'{args.root}: error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
