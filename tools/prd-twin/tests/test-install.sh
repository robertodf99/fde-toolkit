#!/usr/bin/env bash
# Every installer invocation uses a disposable HOME, including failures.
set -euo pipefail
module=$(cd "$(dirname "$0")/.." && pwd -P)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/home"
mkdir -p "$HOME" "$scratch/stable checkout"
cp -R "$module/skills" "$scratch/stable checkout/skills"
cp "$module/install.sh" "$scratch/stable checkout/install.sh"
installer="$scratch/stable checkout/install.sh"
source_dir=$(cd "$scratch/stable checkout/skills" && pwd -P)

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
