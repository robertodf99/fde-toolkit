#!/usr/bin/env bash
# Link the two skills from a stable checkout; never replace user content.
set -euo pipefail
module=$(cd "$(dirname "$0")" && pwd -P)
apply=false
uninstall=false
only=all
usage() {
  printf 'Usage: bash install.sh [--yes] [--uninstall] [--only claude|codex]\n'
  printf 'Default: preview only. Existing foreign destinations are preserved and reported.\n'
}
while [ "$#" -gt 0 ]; do
  case "$1" in
    --yes) apply=true; shift ;;
    --uninstall) uninstall=true; shift ;;
    --only)
      [ "$#" -ge 2 ] || { usage >&2; exit 2; }
      case "$2" in claude|codex) only=$2 ;; *) usage >&2; exit 2 ;; esac
      shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
case "${HOME:-}" in /*) ;; *) printf 'HOME must be an absolute path.\n' >&2; exit 1 ;; esac

sources=()
destinations=()
conflict=false
for runtime in claude codex; do
  [ "$only" = all ] || [ "$only" = "$runtime" ] || continue
  for parent in "$HOME/.$runtime" "$HOME/.$runtime/skills"; do
    if [ -L "$parent" ] || { [ -e "$parent" ] && [ ! -d "$parent" ]; }; then
      printf 'Refusing configuration parent: %s\n' "$parent" >&2
      conflict=true
    fi
  done
  for skill in prd-twin-index prd-twin-update; do
    source_path="$module/skills/$skill"
    destination="$HOME/.$runtime/skills/$skill"
    [ -f "$source_path/SKILL.md" ] || { printf 'Missing skill: %s\n' "$source_path" >&2; exit 1; }
    if [ -L "$destination" ] && [ "$(readlink "$destination")" = "$source_path" ]; then
      if "$uninstall"; then
        sources+=("$source_path"); destinations+=("$destination")
      else
        printf 'Already linked: %s\n' "$destination"
      fi
    elif [ -e "$destination" ] || [ -L "$destination" ]; then
      printf 'Preserving non-owned destination: %s\n' "$destination" >&2
      conflict=true
    elif ! "$uninstall"; then
      sources+=("$source_path"); destinations+=("$destination")
    fi
  done
done
# Refuse the entire operation on a conflict, including uninstall. No partial plan.
if "$conflict"; then exit 1; fi
index=0
while [ "$index" -lt "${#destinations[@]}" ]; do
  destination=${destinations[$index]}
  source_path=${sources[$index]}
  if "$uninstall"; then
    printf 'Would remove owned link: %s\n' "$destination"
    if "$apply"; then
      [ -L "$destination" ] && [ "$(readlink "$destination")" = "$source_path" ] || {
        printf 'Destination changed; stopped: %s\n' "$destination" >&2; exit 1;
      }
      rm "$destination"
    fi
  else
    printf 'Would link: %s -> %s\n' "$destination" "$source_path"
    if "$apply"; then
      mkdir -p "$(dirname "$destination")"
      # Refuse destinations that appeared after preflight.
      if [ -e "$destination" ] || [ -L "$destination" ]; then
        printf 'Destination appeared; stopped: %s\n' "$destination" >&2; exit 1
      fi
      ln -s "$source_path" "$destination"
    fi
  fi
  index=$((index + 1))
done
if "$apply"; then printf 'Applied.\n'; else printf 'Preview only; repeat with --yes after approval.\n'; fi
