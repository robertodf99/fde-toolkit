#!/usr/bin/env bash
# Preview by default. Chrome stable only; all user files are ownership checked.
set -euo pipefail
package=$(cd "$(dirname "$0")" && pwd)
exec python3 -B - "$package" "$@" <<'PY'
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

parser = argparse.ArgumentParser(description='Install Mail Guard (preview by default).')
parser.add_argument('--yes', action='store_true', help='apply the displayed plan')
parser.add_argument('--uninstall', action='store_true', help='remove only unchanged owned files')
root = Path(sys.argv[1]).resolve()
args = parser.parse_args(sys.argv[2:])
home = Path.home().absolute()
state_dir = home / '.local/share/mail-guard'
state_path = state_dir / 'install-manifest.json'
config_path = home / '.config/mail-guard/config.json'
wrapper_path = state_dir / 'mail-guard-host'
if sys.platform == 'darwin':
    native_dir = home / 'Library/Application Support/Google/Chrome/NativeMessagingHosts'
elif sys.platform.startswith('linux'):
    native_dir = home / '.config/google-chrome/NativeMessagingHosts'
else:
    sys.exit('ERROR: only macOS and Linux with Chrome stable are supported.')
native_path = native_dir / 'com.fde_toolkit.mail_guard.json'
allowed_paths = {str(p) for p in (config_path, wrapper_path, native_path)}


def safe_path(path):
    for candidate in (path, *path.parents):
        if candidate == home.parent:
            break
        if candidate.is_symlink():
            raise ValueError('Symlinked destination or parent: ' + str(candidate))


def snapshot(path):
    safe_path(path)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError('Not a regular file: ' + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def write_atomic(path, data, expected, mode=0o600):
    safe_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.mail-guard-', dir=str(path.parent))
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), mode)
        if snapshot(path) != expected:
            raise ValueError('File changed since preview: ' + str(path))
        if expected is None:
            os.link(temporary, path)  # Atomic no-clobber creation.
        else:
            os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


try:
    for path in (state_path, config_path, wrapper_path, native_path):
        safe_path(path)
    state_before = snapshot(state_path)
    state = json.loads(state_path.read_text()) if state_before else {'version': 1, 'files': {}}
    if (not isinstance(state, dict) or set(state) != {'version', 'files'} or state['version'] != 1
            or not isinstance(state['files'], dict)):
        raise ValueError('Invalid ownership manifest')
    entries = state['files']
    for path, digest in entries.items():
        if path not in allowed_paths or not isinstance(digest, str) or len(digest) != 64:
            raise ValueError('Invalid ownership entry')
    actions = []
    print('APPLY' if args.yes else 'DRY-RUN: nothing is written (use --yes after approval).')
    if args.uninstall:
        for name, digest in entries.items():
            path = Path(name)
            current = snapshot(path)
            if current is None or current == digest:
                print('REMOVE ' + name)
                actions.append((path, None, current, 0o600))
            else:
                print('PRESERVE edited file and ownership record: ' + name)
    else:
        claude = shutil.which('claude')
        if not claude:
            raise ValueError('claude is missing from PATH; install and sign in first.')
        python = str(Path(sys.executable).absolute())
        claude = str(Path(claude).absolute())
        config = dict(claude=claude, model='haiku', timeout_seconds=12, agent=True, rules={})
        # Chrome supplies a minimal PATH. The CLI itself is always an absolute path.
        node = shutil.which('node')  # Optional for npm-installed Claude CLIs.
        runtime_dirs = [str(Path(claude).parent), str(Path(python).parent)]
        if node:
            runtime_dirs.append(str(Path(node).parent))
        cli_path = ':'.join(dict.fromkeys(runtime_dirs + ['/usr/local/bin', '/usr/bin', '/bin']))
        wrapper = ('#!/bin/sh\nexport PATH=' + shlex.quote(cli_path) + '\nexec ' + shlex.quote(python)
                   + ' -B ' + shlex.quote(str(root / 'host/mail_guard_host.py')) + '\n').encode()
        native = dict(name='com.fde_toolkit.mail_guard', description='Mail Guard pre-send reviewer',
                      path=str(wrapper_path), type='stdio',
                      allowed_origins=['chrome-extension://onllaodglemkdecahgpbojlpoppfoonb/'])
        for path, data, mode in [(wrapper_path, wrapper, 0o700), (native_path, encode(native), 0o600),
                                 (config_path, encode(config), 0o600)]:
            current = snapshot(path)
            owned = entries.get(str(path))
            if path == config_path and current is not None:
                print('UNCHANGED config (never overwritten): ' + str(path))
                continue
            if current is not None and current != owned:
                raise ValueError('Refusing non-owned or edited file: ' + str(path))
            if current == hashlib.sha256(data).hexdigest():
                print('UNCHANGED ' + str(path))
            else:
                print('WRITE ' + str(path))
                print(data.decode().rstrip())
                actions.append((path, data, current, mode))
    if not args.yes or not actions:
        sys.exit(0)
    state_dir.mkdir(parents=True, exist_ok=True)
    # Concurrent installers must not overwrite each other's ownership state.
    lock = state_dir / '.install-lock'
    try:
        lock_fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('Another Mail Guard installer may be running. If none is running, remove '
                         + str(lock) + ' and retry.')
    try:
        for path, data, before, mode in actions:
            if snapshot(path) != before or snapshot(state_path) != state_before:
                raise ValueError('File changed during installation; preserved: ' + str(path))
            if data is None:
                if before is not None:
                    path.unlink()
                entries.pop(str(path), None)
            else:
                # Save ownership first so an interrupted install can be recovered.
                entries[str(path)] = hashlib.sha256(data).hexdigest()
                write_atomic(state_path, encode(state), state_before)
                state_before = snapshot(state_path)
                write_atomic(path, data, before, mode)
            if args.uninstall and not entries:
                if state_path.exists():
                    state_path.unlink()
                state_before = None
            else:
                write_atomic(state_path, encode(state), state_before)
                state_before = snapshot(state_path)
    finally:
        os.close(lock_fd)
        lock.unlink()
except (OSError, ValueError) as error:
    sys.exit('ERROR: ' + str(error))
PY
