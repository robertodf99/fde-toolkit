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
