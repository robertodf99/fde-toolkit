"""Small CI-friendly command line interface."""

import argparse
import math
import signal
from pathlib import Path
import sys
import sqlite3

from . import __version__
from .index import build
from .view import render as render_view

from .check import check
from .model import load_model, ManifestError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='prd-twin', description='Map PRD requirements to architecture from .prd-twin YAML.')
    parser.add_argument('--version', action='version', version=f'prd-twin {__version__}')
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
    view_parser.add_argument('--serve', action='store_true', help='Serve the graph with twin-only flow chat on 127.0.0.1')
    view_parser.add_argument('--agent', choices=['claude', 'codex'], help='Default agent CLI (default: claude first, then codex on PATH)')
    view_parser.add_argument('--port', type=int, help='Local port (default: a free port)')
    view_parser.add_argument('--timeout', type=float, help='Agent timeout in seconds (default: 180)')
    view_parser.add_argument('--model', help='Agent model (default: the agent CLI default)')
    args = parser.parse_args(argv)
    if args.command == 'view':
        if not args.serve and any(getattr(args, key) is not None for key in ('agent', 'port', 'timeout', 'model')):
            parser.error('--agent, --port, --timeout and --model require --serve')
        if args.serve and args.out is not None:
            parser.error('--serve cannot be combined with --out')
        if args.port is not None and not 0 <= args.port <= 65535:
            parser.error('--port must be between 0 and 65535')
        if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0):
            parser.error('--timeout must be a positive finite number')
        if args.model is not None and not args.model.strip():
            parser.error('--model must not be empty')
    try:
        model = load_model(args.root)
        issues = check(model)
        for issue in issues:
            print(issue, file=sys.stderr)
        if any(issue.level == 'error' for issue in issues) or (getattr(args, 'strict', False) and issues):
            return 1
        if args.command == 'view' and args.serve:
            from .agent import find_agent
            from .serve import make_server
            agent = find_agent(args.agent)
            server, url = make_server(model, agent, args.port or 0, args.timeout or 180, args.model)
            stopping = False
            def stop_server(_signum, _frame):
                nonlocal stopping
                if not stopping:
                    stopping = True
                    raise KeyboardInterrupt
            previous_sigterm = signal.getsignal(signal.SIGTERM)
            try:
                signal.signal(signal.SIGTERM, stop_server)
                print(url, flush=True)
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                stopping = True
                signal.signal(signal.SIGTERM, signal.SIG_IGN)
                try:
                    server.server_close()
                finally:
                    signal.signal(signal.SIGTERM, previous_sigterm)
        elif args.command == 'view':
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
