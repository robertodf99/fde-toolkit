#!/usr/bin/env bash
set -euo pipefail
package=$(cd "$(dirname "$0")/.." && pwd)
test_root=$(mktemp -d)
trap 'rm -rf "$test_root"' EXIT
export HOME="$test_root/home"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$HOME" "$test_root/bin" "$test_root/runtime"
# Model a CLI whose shebang/launcher needs Node outside Chrome's default PATH.
ln -s "$package/tests/fake-claude" "$test_root/runtime/node"
printf '#!/bin/sh\nexec node "$@"\n' > "$test_root/bin/claude"
chmod +x "$test_root/bin/claude"
export PATH="$test_root/bin:$test_root/runtime:$PATH"
install_guard() { bash "$package/install.sh" "$@"; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
install_guard > "$test_root/preview"
[ -z "$(ls -A "$HOME")" ] || fail 'preview wrote files'
lock="$HOME/.local/share/mail-guard/.install-lock"
mkdir -p "$(dirname "$lock")"
: > "$lock"
if install_guard --yes > "$test_root/locked" 2>&1; then fail 'ignored install lock'; fi
grep -q 'If none is running, remove' "$test_root/locked" || fail 'missing stale-lock recovery hint'
[ ! -e "$HOME/.config/mail-guard/config.json" ] || fail 'wrote config while locked'
rm "$lock"
install_guard --yes
state="$HOME/.local/share/mail-guard/install-manifest.json"
config="$HOME/.config/mail-guard/config.json"
[ -f "$state" ] && [ -f "$config" ] || fail 'missing installation'
python3 - "$state" "$config" <<'PY'
import json, os, sys
from pathlib import Path
import struct, subprocess
state = json.loads(Path(sys.argv[1]).read_text())
config = json.loads(Path(sys.argv[2]).read_text())
assert Path(config['claude']).is_absolute()
assert config['model'] == 'haiku'
manifest = next(Path(p) for p in state['files'] if p.endswith('com.fde_toolkit.mail_guard.json'))
host = json.loads(manifest.read_text())
assert len(host['allowed_origins']) == 1
assert host['allowed_origins'][0].startswith('chrome-extension://')
assert Path(host['path']).is_absolute() and os.access(host['path'], os.X_OK)
assert os.stat(Path(sys.argv[2])).st_mode & 0o077 == 0
draft = json.dumps({'text': 'Hi team, the update is ready.'}).encode()
result = subprocess.run([host['path']], input=struct.pack('=I', len(draft)) + draft,
                        env=dict(os.environ, PATH='/usr/bin:/bin'), capture_output=True, timeout=5)
assert result.returncode == 0, result.stderr
size = struct.unpack('=I', result.stdout[:4])[0]
assert len(result.stdout[4:]) == size
assert json.loads(result.stdout[4:]) == {'ok': True, 'flags': [], 'agent': 'ok'}
PY
before=$(shasum "$state" "$config")
install_guard --yes > "$test_root/repeat"
[ "$before" = "$(shasum "$state" "$config")" ] || fail 'repeat modified files'
grep -q UNCHANGED "$test_root/repeat" || fail 'no unchanged report'
install_guard --uninstall
[ -f "$config" ] || fail 'uninstall preview removed config'
install_guard --uninstall --yes
[ ! -e "$state" ] && [ ! -e "$config" ] || fail 'owned files remain'

# Foreign host files are refused before any config is written.
case "$(uname -s)" in
  Darwin) manifest="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts/com.fde_toolkit.mail_guard.json" ;;
  Linux) manifest="$HOME/.config/google-chrome/NativeMessagingHosts/com.fde_toolkit.mail_guard.json" ;;
esac
mkdir -p "$(dirname "$manifest")"
printf 'foreign' > "$manifest"
if install_guard --yes; then fail 'overwrote a foreign manifest'; fi
[ "$(cat "$manifest")" = foreign ] && [ ! -e "$config" ] || fail 'foreign file changed'
rm "$manifest"

# Pre-existing config is never overwritten or claimed.
mkdir -p "$(dirname "$config")"
printf '{"agent":false}\n' > "$config"
install_guard --yes
[ "$(cat "$config")" = '{"agent":false}' ] || fail 'pre-existing config changed'
install_guard --uninstall --yes
[ -f "$config" ] || fail 'removed pre-existing config'
rm "$config"

# Edited owned files are preserved on uninstall, with their ownership record.
install_guard --yes
printf '{"agent":false}\n' > "$config"
install_guard --uninstall --yes
[ -f "$config" ] && [ -f "$state" ] || fail 'edited config lost'
rm -rf "$HOME"
mkdir -p "$HOME" "$test_root/elsewhere"
ln -s "$test_root/elsewhere" "$HOME/.config"
if install_guard --yes; then fail 'followed a symlinked parent'; fi
[ -z "$(ls -A "$test_root/elsewhere")" ] || fail 'wrote through symlink'
printf 'Installer checks passed (fake HOME only).\n'
