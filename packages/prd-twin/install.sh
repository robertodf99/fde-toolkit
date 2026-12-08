#!/usr/bin/env bash
# Preview by default; link checkout skills or install a tagged release.
# Invoke main only on the last line so truncated downloads perform no operation.
set -euo pipefail

die() { printf 'prd-twin: %s\n' "$*" >&2; exit 1; }

check_parents() {
  local parent
  for parent in "$HOME/.$1" "$HOME/.$1/skills"; do
    if [ -L "$parent" ] || { [ -e "$parent" ] && [ ! -d "$parent" ]; }; then
      printf 'Refusing configuration parent: %s\n' "$parent" >&2
      return 1
    fi
  done
}

# File names come from a validated archive. No links or special files are owned.
write_marker() {
  local root=$1 tag=$2
  printf '%s\n' "$tag"
  (
    cd "$root"
    find . -type f ! -path './.prd-twin-install' | LC_ALL=C sort |
      while IFS= read -r path; do
        local digest
        if command -v shasum >/dev/null 2>&1; then digest=$(shasum -a 256 "$path") || return 1;
        else digest=$(sha256sum "$path") || return 1; fi
        printf '%s  %s\n' "${digest%% *}" "${path#./}"
      done
  )
}

owned_copy() {
  local root=$1 tag
  [ ! -L "$root" ] && [ -d "$root" ] && [ -f "$root/.prd-twin-install" ] &&
    [ ! -L "$root/.prd-twin-install" ] || return 1
  tag=$(head -n 1 "$root/.prd-twin-install")
  [[ "$tag" =~ ^prd-twin-v[0-9]+\.[0-9]+\.[0-9]+$ ]] || return 1
  [ -z "$(find "$root" ! -type d ! -type f -print)" ] || return 1
  write_marker "$root" "$tag" > "$work/expected-marker" || return 1
  cmp -s "$root/.prd-twin-install" "$work/expected-marker"
}

# Restore the old directory if the replacement rename fails or is interrupted.
cleanup_release() {
  local status=$?
  trap - EXIT
  if [ -n "$previous" ] && [ -d "$previous" ] && [ ! -e "$replacing" ] && [ ! -L "$replacing" ]; then
    mv "$previous" "$replacing" || printf 'Restore failed; original kept at %s\n' "$previous" >&2
  fi
  if [ -n "$staged" ] && [ -d "$staged" ]; then rm -rf "$staged"; fi
  rm -rf "$work"
  exit "$status"
}

prepare_source() {
  local archive=${PRD_TWIN_ARCHIVE:-$work/release.tgz}
  if [ -z "${PRD_TWIN_ARCHIVE:-}" ]; then
    curl -fsSL "https://codeload.github.com/robertodf99/fde-toolkit/tar.gz/refs/tags/$tag" -o "$archive"
  fi
  # Select only package metadata and skills; never follow archive links or paths.
  python3 - "$archive" "$work/source" "$version" <<'PYTHON'
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile

archive, target, version = sys.argv[1:]
target = Path(target)
try:
    roots = set()
    with tarfile.open(archive, 'r:gz') as source:
        for entry in source:
            path = PurePosixPath(entry.name)
            if path.is_absolute() or '..' in path.parts or any(c in entry.name for c in '\\\n\r'):
                raise ValueError('Unsafe archive path')
            parts = path.parts
            if len(parts) < 4 or parts[1:3] != ('packages', 'prd-twin'):
                continue
            if parts[3] != 'skills' and parts[3:] != ('pyproject.toml',):
                continue
            roots.add(parts[0])
            if len(roots) != 1 or not (entry.isdir() or entry.isfile()):
                raise ValueError('Archive must contain one package tree with regular files')
            if '.prd-twin-install' in parts:
                raise ValueError('Archive contains a reserved ownership marker')
            destination = target.joinpath(*parts[3:])
            if entry.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open('xb') as output, source.extractfile(entry) as content:
                    output.write(content.read())
    metadata = (target / 'pyproject.toml').read_text()
    match = re.search(r'^version = "([^"]+)"$', metadata, re.M)
    if not match or match[1] != version:
        raise ValueError('Archive package version does not match requested version')
    for skill in ('prd-twin-index', 'prd-twin-update'):
        if not (target / 'skills' / skill / 'SKILL.md').is_file():
            raise ValueError('Archive is missing ' + skill + '/SKILL.md')
except (OSError, ValueError, tarfile.TarError) as error:
    sys.exit('prd-twin: Invalid release archive: ' + str(error))
PYTHON
}

# Compare the preflight snapshot as well as hashes, after uv and before each write.
recheck_copy() {
  local destination=$1 observed=$2 runtime=$3
  check_parents "$runtime" || die 'Configuration parent changed; stopped.'
  if [ -n "$observed" ]; then
    owned_copy "$destination" && [ "$(cat "$destination/.prd-twin-install")" = "$observed" ] ||
      die "Destination changed; stopped: $destination"
  elif [ -e "$destination" ] || [ -L "$destination" ]; then
    die "Destination appeared; stopped: $destination"
  fi
}

release_main() {
  local tag='' runtime skill destination index observed installed spec stage_path previous_path reserved
  # EXIT traps run after function locals have unwound (including on Bash 3.2).
  work=''; staged=''; previous=''; replacing=''
  local destinations=() snapshots=() runtimes=()
  version=${version#prd-twin-v}
  if [ -n "$version" ] || "$version_explicit"; then
    [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die 'Version must be X.Y.Z (or prd-twin-vX.Y.Z).'
  fi
  work=$(mktemp -d)
  trap cleanup_release EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  conflict=false
  for runtime in claude codex; do
    [ "$only" = all ] || [ "$only" = "$runtime" ] || continue
    if ! check_parents "$runtime"; then conflict=true; continue; fi
    for skill in prd-twin-index prd-twin-update; do
      destination="$HOME/.$runtime/skills/$skill"
      observed=
      if [ -e "$destination" ] || [ -L "$destination" ]; then
        if owned_copy "$destination"; then observed=$(cat "$destination/.prd-twin-install");
        else
          printf 'Preserving non-owned destination: %s\n' "$destination" >&2
          if [ -L "$destination" ]; then
            printf "For checkout links, remove with the other mode's --uninstall first.\n" >&2
          fi
          conflict=true
        fi
      fi
      for reserved in "$HOME/.$runtime/skills/.$skill.installing" "$HOME/.$runtime/skills/.$skill.previous"; do
        if [ -e "$reserved" ] || [ -L "$reserved" ]; then
          printf 'Preserving existing staging path: %s\n' "$reserved" >&2
          conflict=true
        fi
      done
      destinations+=("$destination"); snapshots+=("$observed"); runtimes+=("$runtime")
    done
  done
  if "$conflict"; then exit 1; fi
  if ! "$uninstall"; then
    if [ -z "$version" ]; then
      version=$(git ls-remote --tags --refs https://github.com/robertodf99/fde-toolkit 'prd-twin-v*' |
        sed -nE 's|^[^[:space:]]+[[:space:]]+refs/tags/prd-twin-v([0-9]+\.[0-9]+\.[0-9]+)$|\1|p' |
        sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)
      [ -n "$version" ] || die 'No stable prd-twin-vX.Y.Z tag found; specify --version after a release exists.'
    fi
    tag="prd-twin-v$version"
    printf 'Release: %s\n' "$tag"
    prepare_source
    spec="git+https://github.com/robertodf99/fde-toolkit@$tag#subdirectory=packages/prd-twin"
    printf 'Would run: uv tool install --force "%s"\n' "$spec"
  elif [ "$only" = all ]; then
    printf 'Would run: uv tool uninstall prd-twin (if uv is on PATH and uv tool list shows it).\n'
  else
    printf 'Keeping CLI for --only %s.\n' "$only"
  fi
  # All destinations are checked before the external tool can change anything.
  if "$apply"; then
    if "$uninstall"; then
      if [ "$only" = all ]; then
        if command -v uv >/dev/null 2>&1; then
          installed=$(uv tool list)
          if grep -q '^prd-twin[[:space:]]' <<< "$installed"; then uv tool uninstall prd-twin; fi
        else
          printf 'Skipping CLI uninstall: uv is not on PATH.\n'
        fi
      fi
    else
      uv tool install --force "$spec"
    fi
    for ((index=0; index<${#destinations[@]}; index++)); do
      recheck_copy "${destinations[$index]}" "${snapshots[$index]}" "${runtimes[$index]}"
    done
  fi
  for ((index=0; index<${#destinations[@]}; index++)); do
    destination=${destinations[$index]}; observed=${snapshots[$index]}; runtime=${runtimes[$index]}
    skill=${destination##*/}
    if "$uninstall"; then
      [ -n "$observed" ] || continue
      printf 'Would remove owned skill: %s\n' "$destination"
      if "$apply"; then
        recheck_copy "$destination" "$observed" "$runtime"
        rm -rf "$destination"
      fi
    else
      write_marker "$work/source/skills/$skill" "$tag" > "$work/new-marker"
      if [ "$observed" = "$(cat "$work/new-marker")" ]; then
        printf 'Already installed: %s\n' "$destination"
        continue
      fi
      printf 'Would install skill: %s\n' "$destination"
      if "$apply"; then
        recheck_copy "$destination" "$observed" "$runtime"
        mkdir -p "$(dirname "$destination")"
        stage_path="$(dirname "$destination")/.$skill.installing"
        previous_path="$(dirname "$destination")/.$skill.previous"
        # mkdir refuses a path that appeared since preflight.
        mkdir "$stage_path"
        staged=$stage_path
        cp -R "$work/source/skills/$skill/." "$staged/"
        cp "$work/new-marker" "$staged/.prd-twin-install"
        recheck_copy "$destination" "$observed" "$runtime"
        [ ! -e "$previous_path" ] && [ ! -L "$previous_path" ] || die "Staging path appeared: $previous_path"
        replacing=$destination
        previous=$previous_path
        if [ -n "$observed" ]; then mv "$destination" "$previous"; fi
        mv "$staged" "$destination"
        staged=
        if [ -d "$previous" ]; then rm -rf "$previous"; fi
        previous=; replacing=
      fi
    fi
  done
  if "$apply"; then printf 'Applied.\n'; else printf 'Preview only; repeat with --yes after approval.\n'; fi
}

main() {
  module=
  release=false
  version=${PRD_TWIN_VERSION:-}
  version_explicit=false
  if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
    module=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
  fi
  if [ -z "$module" ] || [ ! -d "$module/skills" ]; then release=true; fi
  # The old layout is owned only when it belongs to this same checkout.
  legacy_module=
  case "$module" in
    */packages/prd-twin) legacy_module="${module%/packages/prd-twin}/tools/prd-twin" ;;
  esac
  apply=false
  uninstall=false
  only=all
  usage() {
    printf 'Usage: bash install.sh [--release] [--version X.Y.Z] [--yes] [--uninstall] [--only claude|codex]\n'
    printf 'Default: preview only. Existing foreign destinations are preserved and reported.\n'
  }
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --release) release=true; shift ;;
      --version)
        [ "$#" -ge 2 ] || { usage >&2; exit 2; }
        version=$2; version_explicit=true; release=true; shift 2 ;;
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

  if "$release"; then
    release_main
    return
  fi

  sources=()
  destinations=()
  previous_targets=()
  conflict=false
  for runtime in claude codex; do
    [ "$only" = all ] || [ "$only" = "$runtime" ] || continue
    if ! check_parents "$runtime"; then conflict=true; fi
    for skill in prd-twin-index prd-twin-update; do
      source_path="$module/skills/$skill"
      destination="$HOME/.$runtime/skills/$skill"
      previous_target=
      if [ -L "$destination" ]; then previous_target=$(readlink "$destination"); fi
      [ -f "$source_path/SKILL.md" ] || { printf 'Missing skill: %s\n' "$source_path" >&2; exit 1; }
      if [ -L "$destination" ] && { [ "$previous_target" = "$source_path" ] ||
          { [ -n "$legacy_module" ] && [ "$previous_target" = "$legacy_module/skills/$skill" ]; }; }; then
        if "$uninstall" || [ "$previous_target" != "$source_path" ]; then
          sources+=("$source_path"); destinations+=("$destination"); previous_targets+=("$previous_target")
        else
          printf 'Already linked: %s\n' "$destination"
        fi
      elif [ -e "$destination" ] || [ -L "$destination" ]; then
        printf 'Preserving non-owned destination: %s\n' "$destination" >&2
        if [ -f "$destination/.prd-twin-install" ]; then
          printf 'Release copy: remove with the other mode\x27s --uninstall first.\n' >&2
        fi
        conflict=true
      elif ! "$uninstall"; then
        sources+=("$source_path"); destinations+=("$destination"); previous_targets+=("")
      fi
    done
  done
  # Refuse the entire operation on a conflict, including uninstall. No partial plan.
  if "$conflict"; then exit 1; fi
  index=0
  while [ "$index" -lt "${#destinations[@]}" ]; do
    destination=${destinations[$index]}
    source_path=${sources[$index]}
    previous_target=${previous_targets[$index]}
    if "$uninstall"; then
      printf 'Would remove owned link: %s\n' "$destination"
    else
      printf 'Would link: %s -> %s\n' "$destination" "$source_path"
    fi
    if "$apply"; then
      # Recheck the observed owned link before removal, including layout upgrades.
      if [ -n "$previous_target" ]; then
        [ -L "$destination" ] && [ "$(readlink "$destination")" = "$previous_target" ] || {
          printf 'Destination changed; stopped: %s\n' "$destination" >&2; exit 1;
        }
        rm "$destination"
      fi
      if ! "$uninstall"; then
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
}

main "$@"
