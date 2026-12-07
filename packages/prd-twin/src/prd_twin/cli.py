"""Small CI-friendly command line interface."""

import argparse
from pathlib import Path
import sys
import sqlite3

from .index import build
from .view import render as render_view

from .check import check
from .model import load_model, ManifestError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='prd-twin', description='Map PRD requirements to architecture from .prd-twin YAML.')
    commands = parser.add_subparsers(dest='command', required=True)
    check_parser = commands.add_parser('check', help='Validate the manifest and evidence paths')
    check_parser.add_argument('--root', type=Path, default=Path.cwd(), help='Repository root (default: current directory)')
    check_parser.add_argument('--strict', action='store_true', help='Treat warnings as failures')
    build_parser = commands.add_parser('build', help='Rebuild the derived SQLite index')
    build_parser.add_argument('--root', type=Path, default=Path.cwd())
    build_parser.add_argument('--out', type=Path)
    view_parser = commands.add_parser('view', help='Write an interactive HTML architecture graph')
    view_parser.add_argument('--root', type=Path, default=Path.cwd())
    view_parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    try:
        model = load_model(args.root)
        issues = check(model)
        for issue in issues:
            print(issue, file=sys.stderr)
        if any(issue.level == 'error' for issue in issues) or (getattr(args, 'strict', False) and issues):
            return 1
        if args.command == 'view':
            path = args.out if args.out else model.root / '.prd-twin/build/twin.html'
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.parent.resolve() == model.root / '.prd-twin/build':
                (path.parent / '.gitignore').write_text('*\n', encoding='utf-8')
            path.write_text(render_view(model), encoding='utf-8')
            print(path)
        elif args.command == 'build':
            print(build(model, args.out))
        else:
            print('PRD Twin: check passed')
        return 0
    except ManifestError as error:
        for issue in error.issues:
            print(issue, file=sys.stderr)
        return 1
    except (OSError, UnicodeError, sqlite3.Error, ValueError) as error:
        print(f'{args.root}: error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
