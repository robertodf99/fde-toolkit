#!/usr/bin/env bash
# Every installer invocation uses a disposable HOME, including failures.
set -euo pipefail
module=$(cd "$(dirname "$0")/.." && pwd -P)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/home"
checkout="$scratch/stable checkout"
mkdir -p "$HOME" "$checkout/packages/prd-twin"
checkout=$(cd "$checkout" && pwd -P)
cp -R "$module/skills" "$checkout/packages/prd-twin/skills"
cp "$module/install.sh" "$checkout/packages/prd-twin/install.sh"
installer="$checkout/packages/prd-twin/install.sh"
source_dir=$(cd "$checkout/packages/prd-twin/skills" && pwd -P)
legacy_source="$checkout/tools/prd-twin/skills"

fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
run() { bash "$installer" "$@" > "$scratch/output" 2>&1; }
reject() { if run "$@"; then fail "Expected rejection: $*"; fi; }
reject_parent() {
  reject "$@"
  grep -q 'Refusing configuration parent' "$scratch/output" || fail 'Missing parent refusal diagnostic'
}

# A truncated curl download must not reach any installer operation.
sed '$d' "$installer" > "$checkout/packages/prd-twin/partial-install.sh"
bash "$checkout/packages/prd-twin/partial-install.sh" --yes > "$scratch/output" 2>&1
[ ! -e "$HOME/.claude" ] && [ ! -e "$HOME/.codex" ] || fail 'Truncated installer changed HOME'
[ ! -s "$scratch/output" ] || fail 'Truncated installer ran commands'

run
[ ! -e "$HOME/.claude" ] && [ ! -e "$HOME/.codex" ] || fail 'Preview created directories'
grep -q 'Would link' "$scratch/output" || fail 'Missing preview'
run --yes --only claude
[ ! -e "$HOME/.codex" ] || fail '--only installed another runtime'
for skill in prd-twin-index prd-twin-update; do
  [ "$(readlink "$HOME/.claude/skills/$skill")" = "$source_dir/$skill" ] || fail 'Incorrect source'
done
run --yes
run --yes # Idempotent.
run --uninstall
[ -L "$HOME/.codex/skills/prd-twin-index" ] || fail 'Removal preview mutated links'
run --uninstall --yes --only claude
[ ! -L "$HOME/.claude/skills/prd-twin-index" ] || fail 'Owned link survived removal'
[ -L "$HOME/.codex/skills/prd-twin-index" ] || fail '--only removed another runtime'
run --uninstall --yes
run --uninstall --yes # Missing links are harmless.

# Upgrade only links owned by this checkout's previous package location.
for runtime in claude codex; do
  for skill in prd-twin-index prd-twin-update; do
    ln -s "$legacy_source/$skill" "$HOME/.$runtime/skills/$skill"
  done
done
run || { cat "$scratch/output" >&2; fail 'Upgrade preview refused old owned links'; }
[ "$(readlink "$HOME/.claude/skills/prd-twin-index")" = "$legacy_source/prd-twin-index" ] || fail 'Upgrade preview mutated links'
run --yes --only claude
for skill in prd-twin-index prd-twin-update; do
  [ "$(readlink "$HOME/.claude/skills/$skill")" = "$source_dir/$skill" ] || fail 'Old owned link was not repaired'
  [ "$(readlink "$HOME/.codex/skills/$skill")" = "$legacy_source/$skill" ] || fail 'Upgrade ignored --only'
done
run --yes
run --yes
for runtime in claude codex; do
  for skill in prd-twin-index prd-twin-update; do
    [ "$(readlink "$HOME/.$runtime/skills/$skill")" = "$source_dir/$skill" ] || fail 'Upgrade did not repair every link'
  done
done
run --uninstall --yes
ln -s "$legacy_source/prd-twin-index" "$HOME/.claude/skills/prd-twin-index"
run --uninstall
[ -L "$HOME/.claude/skills/prd-twin-index" ] || fail 'Old-link removal preview mutated links'
run --uninstall --yes
[ ! -L "$HOME/.claude/skills/prd-twin-index" ] || fail 'Old owned link survived removal'

# A link into another checkout's old layout is still foreign. No partial repair.
ln -s "$legacy_source/prd-twin-index" "$HOME/.claude/skills/prd-twin-index"
ln -s "$scratch/other checkout/tools/prd-twin/skills/prd-twin-update" "$HOME/.codex/skills/prd-twin-update"
reject --yes
[ "$(readlink "$HOME/.claude/skills/prd-twin-index")" = "$legacy_source/prd-twin-index" ] || fail 'Partial upgrade on conflict'
[ "$(readlink "$HOME/.codex/skills/prd-twin-update")" = "$scratch/other checkout/tools/prd-twin/skills/prd-twin-update" ] || fail 'Foreign old-layout link was changed'
rm "$HOME/.claude/skills/prd-twin-index" "$HOME/.codex/skills/prd-twin-update"

# Preflight all destinations before creating any links; preserve all foreign types.
for type in file directory symlink dangling; do
  conflict="$HOME/.codex/skills/prd-twin-update"
  case "$type" in
    file) printf 'original\n' > "$conflict" ;;
    directory) mkdir "$conflict"; printf 'original\n' > "$conflict/keep" ;;
    symlink) ln -s "$source_dir/prd-twin-index" "$conflict" ;;
    dangling) ln -s "$scratch/missing" "$conflict" ;;
  esac
  reject --yes
  [ ! -e "$HOME/.claude/skills/prd-twin-index" ] || fail 'Partial install on conflict'
  reject --uninstall --yes
  case "$type" in
    file) [ "$(cat "$conflict")" = original ] || fail 'File was changed' ;;
    directory) [ "$(cat "$conflict/keep")" = original ] || fail 'Directory was changed' ;;
    symlink) [ "$(readlink "$conflict")" = "$source_dir/prd-twin-index" ] || fail 'Foreign link was changed' ;;
    dangling) [ "$(readlink "$conflict")" = "$scratch/missing" ] || fail 'Dangling link was changed' ;;
  esac
  rm -rf "$conflict"
done

# Parent symlinks must not redirect configuration changes outside HOME.
rm -rf "$HOME/.claude"
mkdir "$scratch/elsewhere"
ln -s "$scratch/elsewhere" "$HOME/.claude"
reject_parent --yes
[ ! -e "$scratch/elsewhere/skills" ] || fail 'Followed a parent symlink'
rm "$HOME/.claude"

# Both runtimes refuse symlinked skills directories and regular-file parents.
for runtime in claude codex; do
  runtime_dir="$HOME/.$runtime"
  rm -rf "$runtime_dir"
  mkdir "$runtime_dir"
  ln -s "$scratch/elsewhere" "$runtime_dir/skills"
  reject_parent --yes --only "$runtime"
  reject_parent --uninstall --yes --only "$runtime"
  [ -L "$runtime_dir/skills" ] || fail 'Skills parent symlink was changed'
  [ ! -e "$scratch/elsewhere/prd-twin-index" ] || fail 'Followed a skills directory symlink'
  rm "$runtime_dir/skills"
  printf 'original parent\n' > "$runtime_dir/skills"
  reject_parent --yes --only "$runtime"
  reject_parent --uninstall --yes --only "$runtime"
  [ "$(cat "$runtime_dir/skills")" = 'original parent' ] || fail 'Skills file parent was changed'
  rm -rf "$runtime_dir"
  printf 'original runtime\n' > "$runtime_dir"
  reject_parent --yes --only "$runtime"
  reject_parent --uninstall --yes --only "$runtime"
  [ "$(cat "$runtime_dir")" = 'original runtime' ] || fail 'Runtime file parent was changed'
  rm "$runtime_dir"
done
mkdir -p "$HOME/.claude/skills"
printf 'keep\n' > "$HOME/.claude/skills/unrelated"
run --yes
run --uninstall --yes
[ "$(cat "$HOME/.claude/skills/unrelated")" = keep ] || fail 'Removed unrelated content'
reject --only invalid
reject --only
reject --unknown
printf 'Installer behavior passed (fake HOME only).\n'

# Release installs use real local archives and fake external tools; never the network.
mkdir "$scratch/bin"
export TOOL_LOG="$scratch/tools.log"
cat > "$scratch/bin/git" <<'FAKE'
#!/usr/bin/env bash
printf 'git %s\n' "$*" >> "$TOOL_LOG"
[ "${FAKE_NO_TAGS:-0}" = 0 ] || exit 0
printf '%s\n' \
 'a refs/tags/hook-me-up-v99.0.0' 'b refs/tags/prd-twin-v0.9.0' \
 'c refs/tags/prd-twin-v0.10.0' 'd refs/tags/prd-twin-v0.2.0' \
 'e refs/tags/prd-twin-v9.0.0-rc1' 'f refs/tags/prd-twin-vbad'
FAKE
cat > "$scratch/bin/uv" <<'FAKE'
#!/usr/bin/env bash
printf 'uv %s\n' "$*" >> "$TOOL_LOG"
if [ "$*" = 'tool list' ]; then
  [ "${FAKE_INSTALLED:-0}" = 0 ] || printf 'prd-twin v0.10.0\n- prd-twin\n'
  if [ "${FAKE_MANY_TOOLS:-0}" = 1 ]; then
    for ((index=0; index<10000; index++)); do printf 'other-tool-%s v1.0.0\n' "$index"; done
  fi
elif [ "$1 $2" = 'tool install' ]; then
  [ "${FAKE_UV_FAIL:-0}" = 0 ] || exit 1
  [ -z "${FAKE_UV_TAMPER:-}" ] || printf 'edited during uv\n' >> "$FAKE_UV_TAMPER"
  if [ -n "${FAKE_UV_STAGE:-}" ]; then mkdir -p "$FAKE_UV_STAGE"; printf keep > "$FAKE_UV_STAGE/keep"; fi
fi
FAKE
cat > "$scratch/bin/curl" <<'FAKE'
#!/usr/bin/env bash
printf 'Network disabled in installer tests\n' >&2
exit 1
FAKE
export REAL_MV
REAL_MV=$(command -v mv)
cat > "$scratch/bin/mv" <<'FAKE'
#!/usr/bin/env bash
if [[ "$1" = *.installing ]] && [ "$2" = "${FAKE_MV_FAIL:-}" ]; then exit 1; fi
exec "$REAL_MV" "$@"
FAKE
chmod +x "$scratch/bin/"*
export PATH="$scratch/bin:$PATH"
archive() {
  local version=$1 root="$scratch/tree-$1"
  mkdir -p "$root/fde-toolkit/packages/prd-twin"
  cp -R "$module/skills" "$root/fde-toolkit/packages/prd-twin/skills"
  printf '[project]\nversion = "%s"\n' "$version" > "$root/fde-toolkit/packages/prd-twin/pyproject.toml"
  tar -czf "$scratch/$version.tgz" -C "$root" fde-toolkit
}
archive 0.10.0
archive 0.11.0
export PRD_TWIN_ARCHIVE="$scratch/0.10.0.tgz"
release() { run --release "$@"; }
reject_release() { if release "$@"; then fail "Expected release rejection: $*"; fi; }
reset_home() { rm -rf "$HOME"; mkdir "$HOME"; : > "$TOOL_LOG"; }
reset_home
# Stdin mode has no checkout and must select the highest stable package tag.
bash < "$installer" > "$scratch/output" 2>&1 || { cat "$scratch/output"; fail 'Stdin preview failed'; }
[ ! -e "$HOME/.claude" ] && [ ! -e "$HOME/.codex" ] || fail 'Release preview changed HOME'
grep -q 'git ls-remote --tags --refs https://github.com/robertodf99/fde-toolkit prd-twin-v\*' "$TOOL_LOG" || fail 'Wrong tag lookup'
grep -q 'git+https://github.com/robertodf99/fde-toolkit@prd-twin-v0.10.0#subdirectory=packages/prd-twin' "$scratch/output" || fail 'Wrong latest CLI preview'
[ "$(grep -c 'Would install skill:' "$scratch/output")" = 4 ] || fail 'Preview omitted skills'
if grep -q '^uv ' "$TOOL_LOG"; then fail 'Preview ran uv'; fi
export PRD_TWIN_VERSION=0.10.0
bash -s -- --yes --only claude < "$installer" > "$scratch/output" 2>&1
[ ! -e "$HOME/.codex" ] || fail 'Release --only installed another runtime'
grep -qx 'uv tool install --force git+https://github.com/robertodf99/fde-toolkit@prd-twin-v0.10.0#subdirectory=packages/prd-twin' "$TOOL_LOG" || fail 'Wrong CLI install command'
release --yes
for runtime in claude codex; do
  for skill in prd-twin-index prd-twin-update; do
    destination="$HOME/.$runtime/skills/$skill"
    [ -d "$destination" ] && [ ! -L "$destination" ] || fail 'Release skills are not copies'
    [ -f "$destination/.prd-twin-install" ] || fail 'Missing ownership marker'
    cmp "$module/skills/$skill/SKILL.md" "$destination/SKILL.md" || fail 'Skill content differs'
  done
done
release --yes
[ "$(grep -c 'Already installed' "$scratch/output")" = 4 ] || fail 'Reinstall was not idempotent'
reject --yes # Link mode must preserve release copies.
reject --uninstall --yes
# CLI failure leaves existing copies untouched.
FAKE_UV_FAIL=1 reject_release --yes
cmp "$module/skills/prd-twin-index/SKILL.md" "$HOME/.claude/skills/prd-twin-index/SKILL.md" || fail 'CLI failure changed skills'
# Failed atomic replacement restores the previous copy.
export PRD_TWIN_ARCHIVE="$scratch/0.11.0.tgz"
FAKE_MV_FAIL="$HOME/.claude/skills/prd-twin-index" reject_release --version 0.11.0 --yes
head -1 "$HOME/.claude/skills/prd-twin-index/.prd-twin-install" | grep -qx prd-twin-v0.10.0 || fail 'Failed upgrade lost previous copy'
[ ! -e "$HOME/.claude/skills/.prd-twin-index.installing" ] || fail 'Failed upgrade left staging'
release --version prd-twin-v0.11.0 --yes
head -1 "$HOME/.codex/skills/prd-twin-update/.prd-twin-install" | grep -qx prd-twin-v0.11.0 || fail 'Upgrade did not replace copies'
# Refuse the entire operation for modified content, including uninstall.
target="$HOME/.codex/skills/prd-twin-update"
for change in modified extra symlink marker; do
  cp -R "$target" "$scratch/original"
  case "$change" in
    modified) printf 'user edit\n' >> "$target/SKILL.md" ;;
    extra) printf 'keep\n' > "$target/extra" ;;
    symlink) ln -s "$scratch/outside" "$target/extra" ;;
    marker) printf 'broken\n' > "$target/.prd-twin-install" ;;
  esac
  : > "$TOOL_LOG"
  reject_release --version 0.11.0 --yes
  reject_release --uninstall --yes
  [ ! -s "$TOOL_LOG" ] || fail 'Conflict ran external tool'
  [ -e "$HOME/.claude/skills/prd-twin-index/SKILL.md" ] || fail 'Conflict caused partial removal'
  rm -rf "$target"; mv "$scratch/original" "$target"
done
# Recheck ownership after the external CLI install, before touching copies.
FAKE_UV_TAMPER="$target/SKILL.md" reject_release --version 0.11.0 --yes
 grep -q 'edited during uv' "$target/SKILL.md" || fail 'Concurrent edit was overwritten'
rm -rf "$target"
release --version 0.11.0 --yes
mkdir -p "$HOME/.claude/skills/unrelated"
release --uninstall
[ -d "$target" ] || fail 'Release uninstall preview mutated copies'
grep -q 'uv tool uninstall prd-twin' "$scratch/output" || fail 'Missing CLI uninstall preview'
# Removing either runtime must retain the shared CLI and the other runtime.
for runtime in claude codex; do
  if [ "$runtime" = claude ]; then other=codex; else other=claude; fi
  : > "$TOOL_LOG"
  FAKE_INSTALLED=1 release --uninstall --yes --only "$runtime"
  [ ! -e "$HOME/.$runtime/skills/prd-twin-index" ] || fail 'Partial uninstall kept owned copy'
  [ -d "$HOME/.$other/skills/prd-twin-index" ] || fail 'Partial uninstall removed another runtime'
  [ ! -s "$TOOL_LOG" ] || fail 'Partial uninstall touched the shared CLI'
  grep -q 'Keeping CLI' "$scratch/output" || fail 'Partial uninstall did not report retained CLI'
  release --version 0.11.0 --yes
done
: > "$TOOL_LOG"
FAKE_INSTALLED=1 FAKE_MANY_TOOLS=1 release --uninstall --yes
grep -qx 'uv tool uninstall prd-twin' "$TOOL_LOG" || fail 'Full removal did not uninstall CLI'
: > "$TOOL_LOG"
release --uninstall --yes
[ -d "$HOME/.claude/skills/unrelated" ] || fail 'Uninstall removed unrelated skill'
if grep -q '^uv tool uninstall' "$TOOL_LOG"; then fail 'Uninstalled absent CLI'; fi
# Uninstall must still remove owned copies when uv is absent from PATH.
release --version 0.11.0 --yes
mkdir "$scratch/no-uv-bin"
for tool in bash dirname mktemp head find sort cmp cat rm; do
  ln -s "$(command -v "$tool")" "$scratch/no-uv-bin/$tool"
done
if command -v shasum >/dev/null 2>&1; then hash_tool=shasum; else hash_tool=sha256sum; fi
ln -s "$(command -v "$hash_tool")" "$scratch/no-uv-bin/$hash_tool"
PATH="$scratch/no-uv-bin" release --uninstall --yes || {
  cat "$scratch/output" >&2; fail 'Missing uv blocked skill removal';
}
grep -q 'Skipping CLI uninstall: uv is not on PATH' "$scratch/output" || fail 'Missing uv skip was not reported'
for runtime in claude codex; do
  for skill in prd-twin-index prd-twin-update; do
    [ ! -e "$HOME/.$runtime/skills/$skill" ] || fail 'Missing uv left an owned copy'
  done
done
[ -d "$HOME/.claude/skills/unrelated" ] || fail 'Missing uv removal deleted unrelated content'
# Cross-mode links, foreign entries, and all unsafe parents must be preserved.
for type in file directory symlink dangling checkout; do
  reset_home
  mkdir -p "$HOME/.codex/skills"
  target="$HOME/.codex/skills/prd-twin-update"
  case "$type" in
    file) printf keep > "$target" ;;
    directory) mkdir "$target"; printf keep > "$target/keep" ;;
    symlink) ln -s "$source_dir/prd-twin-index" "$target" ;;
    dangling) ln -s "$scratch/missing" "$target" ;;
    checkout) ln -s "$source_dir/prd-twin-update" "$target" ;;
  esac
  reject_release --version 0.11.0 --yes
  reject_release --uninstall --yes
  case "$type" in
    file|directory)
      if grep -q "other mode's --uninstall" "$scratch/output"; then fail 'Mode-switch hint shown for non-symlink'; fi ;;
    *) grep -q "other mode's --uninstall" "$scratch/output" || fail 'Missing symlink mode-switch hint' ;;
  esac
  [ ! -e "$HOME/.claude" ] || fail 'Conflict created another runtime'
  [ -e "$target" ] || [ -L "$target" ] || fail 'Foreign destination disappeared'
  [ ! -s "$TOOL_LOG" ] || fail 'Foreign destination triggered uv'
done
for runtime in claude codex; do
  for parent in ".$runtime" ".$runtime/skills"; do
    for type in symlink file; do
      reset_home
      mkdir -p "$(dirname "$HOME/$parent")"
      if [ "$type" = symlink ]; then ln -s "$scratch/elsewhere" "$HOME/$parent"; else printf keep > "$HOME/$parent"; fi
      reject_release --version 0.11.0 --yes --only "$runtime"
      reject_release --uninstall --yes --only "$runtime"
      grep -q 'Refusing configuration parent' "$scratch/output" || fail 'Missing release parent refusal'
      [ ! -e "$scratch/elsewhere/prd-twin-index" ] || fail 'Release followed parent symlink'
    done
  done
done
reset_home
for version in bad 1.2 1.2.3-rc1 ''; do reject_release --version "$version" --yes; done
FAKE_NO_TAGS=1 PRD_TWIN_VERSION='' reject_release --yes
PRD_TWIN_ARCHIVE="$scratch/missing.tgz" reject_release --yes
# Explicit version must match metadata in the archive.
PRD_TWIN_ARCHIVE="$scratch/0.10.0.tgz" reject_release --version 0.11.0 --yes
[ ! -e "$HOME/.claude" ] && [ ! -e "$HOME/.codex" ] || fail 'Invalid source changed HOME'
# Reject archive paths/links instead of extracting outside the scratch tree.
python3 - "$scratch/unsafe.tgz" <<'PYTHON'
import sys, tarfile
with tarfile.open(sys.argv[1], 'w:gz') as archive:
    entry = tarfile.TarInfo('fde-toolkit/packages/prd-twin/skills/prd-twin-index/escape')
    entry.type = tarfile.SYMTYPE
    entry.linkname = '/tmp'
    archive.addfile(entry)
PYTHON
PRD_TWIN_ARCHIVE="$scratch/unsafe.tgz" reject_release --yes
# A staging path appearing after preflight belongs to its creator, even on error.
reset_home
target="$HOME/.claude/skills/.prd-twin-index.installing"
FAKE_UV_STAGE="$target" reject_release --version 0.11.0 --yes
[ "$(cat "$target/keep")" = keep ] || fail 'Removed a staging directory created concurrently'
printf 'Release installer behavior passed (fake HOME, local archives, no network).\n'
