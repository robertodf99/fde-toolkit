#!/usr/bin/env bash
# Local symlinks; dry-run by default. Requires Python 3.9+.
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
exec python3 -B - "$root" "$@" <<'PY'
import argparse
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

parser = argparse.ArgumentParser(description="Install agent-workflow; dry-run by default.")
parser.add_argument("--yes", action="store_true", help="apply the plan")
parser.add_argument("--uninstall", action="store_true", help="remove owned links and restore originals")
parser.add_argument("--only", choices=("claude", "codex", "hc"), help="limit the runtime")
root = Path(sys.argv[1]).resolve()
args = parser.parse_args(sys.argv[2:])
home = Path.home()
state_dir = home / ".local/share/agent-workflow"
state_path = state_dir / "install-manifest.json"
rendered_dir = state_dir / "rendered"
roles = ("planner", "implementer-simple", "implementer", "implementer-sensitive", "reviewer")
models_path = home / ".config/agent-workflow/models.json"

def load_models():
    if not exists(models_path):
        return {}
    config = json.loads(models_path.read_text())
    if not isinstance(config, dict):
        raise ValueError("expected an object of runtimes")
    overrides = {}
    for runtime, values in config.items():
        if runtime not in ("claude", "codex", "herdr"):
            raise ValueError(f"unknown runtime: {runtime}")
        if not isinstance(values, dict):
            raise ValueError(f"{runtime}: expected an object of roles")
        for role, value in values.items():
            label = f"{runtime} {role}"
            if role not in roles:
                raise ValueError(f"{label}: unknown role")
            if isinstance(value, str):
                value = {"model": value}
            if not isinstance(value, dict):
                raise ValueError(f"{label}: expected a model string or object")
            if not value:
                raise ValueError(f"{label}: override must contain model or effort")
            for key, token in value.items():
                if key not in ("model", "effort"):
                    raise ValueError(f"{label}: unknown key: {key}")
                if key == "effort" and (runtime == "claude" or
                        runtime == "herdr" and role in ("planner", "reviewer")):
                    raise ValueError(f"{label}: effort is not supported by this Claude role")
                if not isinstance(token, str) or not token or re.search(r"[\s\"']", token):
                    raise ValueError(f"{label} {key}: expected a non-empty string without whitespace or quotes")
                if key == "effort" and token not in ("minimal", "low", "medium", "high", "xhigh"):
                    raise ValueError(f"{label}: invalid effort: {token}")
            overrides[(runtime, role)] = value
    return overrides

def render(source, runtime, role, override):
    text = source.read_text()
    changes = []
    # Match only metadata, never a similarly named token in the shared role body.
    if runtime in ("claude", "herdr"):
        opening, metadata, body = text.split("---", 2)
    else:
        metadata, body = text.split('developer_instructions = """', 1)
    for key, value in override.items():
        if runtime == "claude":
            pattern = r"(?m)^model: ([^\n]+)$"
        elif runtime == "codex":
            name = "model" if key == "model" else "model_reasoning_effort"
            pattern = rf'(?m)^{name} = "([^"\n]+)"$'
        else:
            flag = "--model" if role in ("planner", "reviewer") else "-m"
            pattern = rf"(?m)^command: [^\n]*? {flag} ([^ \n]+)" if key == "model" else r"(?m)^command: [^\n]*? -c model_reasoning_effort=([^ \n]+)"
        match = re.search(pattern, metadata)
        if match is None:
            raise ValueError(f"{source}: missing {key} metadata")
        changes.append(f"{match[1]} -> {value}" if key == "model" else f"effort {match[1]} -> {value}")
        start, end = match.span(1)
        metadata = metadata[:start] + value + metadata[end:]
    print(f"OVERRIDE {runtime} {role}: " + ", ".join(changes))
    return (opening + "---" + metadata + "---" + body if runtime in ("claude", "herdr")
            else metadata + 'developer_instructions = """' + body)

def remove_rendered(target):
    path = Path(target)
    # Only known render paths can be deleted; foreign destination records retain theirs.
    if path not in rendered_paths or any(entry["target"] == target and exists(Path(destination))
                                         for destination, entry in entries.items()):
        return
    if exists(path):
        path.unlink()

def exists(path):
    return os.path.lexists(path)

def owned(path, entry):
    return entry is not None and path.is_symlink() and os.readlink(path) == entry["target"]

def save():
    state_dir.mkdir(parents=True, exist_ok=True)
    temporary = state_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(state_path)

try:
    # Uninstall and pending recovery must work even with a broken model config.
    overrides = {} if args.uninstall else load_models()
except (OSError, ValueError) as error:
    sys.exit(f"ERROR: invalid {models_path}: {error}")

try:
    state = json.loads(state_path.read_text()) if state_path.exists() else {"version": 1, "entries": {}}
    if not isinstance(state, dict) or type(state.get("version")) is not int or state["version"] != 1 or not isinstance(state.get("entries"), dict):
        raise ValueError("unsupported version or type")
    for entry in state["entries"].values():
        if (not isinstance(entry, dict) or not isinstance(entry.get("runtime"), str)
                or not isinstance(entry.get("target"), str)
                or not isinstance(entry.get("backup"), (str, type(None)))
                or not isinstance(entry.get("pending", False), bool)):
            raise ValueError("invalid entry types")
except (OSError, ValueError) as error:
    sys.exit(f"ERROR: unreadable manifest: {error}")
entries = state["entries"]
selected = (args.only,) if args.only else ("claude", "codex", "hc")
mappings = []
rendered = {}
rendered_paths = {
    rendered_dir / runtime / (prefix + role.replace("-", separator) + suffix)
    for runtime, prefix, separator, suffix in (
        ("claude", "", "-", ".md"), ("codex", "", "_", ".toml"), ("herdr", "aw-", "-", ".md"))
    for role in roles
}
for runtime in selected:
    if runtime in ("claude", "codex"):
        mappings.append((runtime, root / "skills/agent-workflow", home / f".{runtime}/skills/agent-workflow"))
    folder, destination, pattern = {
        "claude": ("agents", ".claude/agents", "*.md"),
        "codex": ("codex/agents", ".config/agent-workflow/.codex/agents", "*.toml"),
        "hc": ("hc/templates", ".config/herdr-core/templates", "aw-*.md"),
    }[runtime]
    mappings.extend((runtime, source, home / destination / source.name) for source in sorted((root / folder).glob(pattern)))

if not args.uninstall:
    try:
        for index, (runtime, source, path) in enumerate(mappings):
            config_runtime = "herdr" if runtime == "hc" else runtime
            role = source.stem.removeprefix("aw-").replace("_", "-")
            override = overrides.get((config_runtime, role))
            if override:
                target = rendered_dir / config_runtime / source.name
                rendered[target] = render(source, config_runtime, role, override)
                mappings[index] = (runtime, target, path)
    except (OSError, ValueError) as error:
        sys.exit(f"ERROR: cannot render model override: {error}")

# Legacy role names are removed only through the existing ownership manifest.
legacy_roles = ("planificador", "implementador-simple", "implementador",
                "implementador-delicado", "revisor")
legacy_paths = {
    str(home / destination / (prefix + role.replace("-", separator) + suffix)): runtime
    for runtime, destination, prefix, separator, suffix in (
        ("claude", ".claude/agents", "", "-", ".md"),
        ("codex", ".config/agent-workflow/.codex/agents", "", "_", ".toml"),
        ("hc", ".config/herdr-core/templates", "aw-", "-", ".md"))
    for role in legacy_roles
}

try:
    git = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-common-dir", "--git-dir"], capture_output=True, text=True)
    if git.returncode == 0 and len(set(git.stdout.splitlines())) == 2:
        print("WARNING: source in worktree; keep this path while using its links.")
except FileNotFoundError:
    pass
print("APPLY" if args.yes else "DRY-RUN: nothing is written (use --yes).")
backup_dir = state_dir / "backups" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
actions, errors = [], []
for destination, entry in entries.items():
    if entry["runtime"] not in selected:
        continue
    legacy = legacy_paths.get(destination) == entry["runtime"]
    if args.uninstall or legacy:
        path = Path(destination)
        backup = Path(entry["backup"]) if entry.get("backup") else None
        intact = entry.get("pending") and backup and not exists(backup) and exists(path) and not owned(path, entry)
        if exists(path) and not owned(path, entry) and not intact:
            print(f"WARNING: foreign destination, preserved with its record: {path}")
            continue
        if legacy and not intact:
            print(f"REMOVE {path}; do not restore legacy backups")
            if backup:
                print(f"KEEP legacy backup at {backup}" if exists(backup) else f"WARNING: missing legacy backup: {backup}")
        elif backup and not exists(backup) and not intact:
            print(f"WARNING: missing backup: {backup}; only the owned link is removed and the record is kept for {path}")
        else:
            print(f"RECOVER {path}" if intact else f"REMOVE {path}; RESTORE its original if present")
        actions.append((path, dict(entry), None))
if not args.uninstall:
    for runtime, source, path in mappings:
        entry = entries.get(str(path))
        if source not in rendered and not source.exists():
            errors.append(f"missing source: {source}")
        elif entry and exists(path) and not owned(path, entry):
            errors.append(f"foreign destination, preserved: {path}; review the conflict before installing")
        elif (owned(path, entry) and entry["target"] == str(source) and not entry.get("pending")
                and (source not in rendered or source.is_file() and source.read_text() == rendered[source])):
            print(f"UNCHANGED {path}")
        else:
            entry = dict(entry) if entry else {"runtime": runtime, "target": str(source),
                    "backup": str(backup_dir / "files" / path.relative_to(home)) if exists(path) else None}
            print(f"LINK {path} -> {source}")
            actions.append((path, entry, source))
if errors:
    sys.exit("ERROR: " + "\nERROR: ".join(errors))
if not args.yes:
    sys.exit(0)

try:
    for path, entry, source in actions:
        previous = entries.get(str(path))
        backup = Path(entry["backup"]) if entry.get("backup") else None
        legacy = legacy_paths.get(str(path)) == entry["runtime"]
        if source is None and entry.get("pending") and backup and not exists(backup) and exists(path) and not owned(path, entry):
            del entries[str(path)]  # Original intact after a failed move or a restoration.
            save()
            remove_rendered(entry["target"])
            continue
        if source is None and not legacy and backup and not exists(backup):
            if owned(path, entry):
                path.unlink()  # Missing backup: remove only the owned link; keep the record.
            save()
            remove_rendered(entry["target"])
            continue
        entry["pending"] = True
        entries[str(path)] = entry
        save()  # Always BEFORE moving the original or removing the link.
        if exists(path):
            if owned(path, previous):
                path.unlink()
            elif previous:
                raise FileExistsError(f"foreign destination, preserved: {path}")
            else:
                backup.parent.mkdir(parents=True, exist_ok=True)
                path.rename(backup)  # Move the symlink itself, never its target.
        path.parent.mkdir(parents=True, exist_ok=True)
        if source is None:
            if backup and not legacy:
                backup.rename(path)
            del entries[str(path)]
        else:
            if source in rendered:
                source.parent.mkdir(parents=True, exist_ok=True)
                temporary = source.with_name(source.name + "." + uuid.uuid4().hex + ".tmp")
                try:
                    temporary.write_text(rendered[source])
                    temporary.replace(source)
                finally:
                    if exists(temporary):
                        temporary.unlink()
            entry["target"] = str(source)
            save()
            path.symlink_to(source, target_is_directory=source.is_dir())
            entry.pop("pending", None)
        save()
        if previous:
            remove_rendered(previous["target"])
    if args.uninstall and not args.only:
        referenced = {entry["target"] for entry in entries.values()}
        for path in rendered_paths:
            if str(path) not in referenced and (path.is_file() or path.is_symlink()):
                path.unlink()
        for path in rendered_dir.rglob("*.tmp"):
            if path.is_file() or path.is_symlink():
                path.unlink()
        for path in sorted(rendered_dir.rglob("*"), key=lambda path: len(path.parts), reverse=True):
            if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
                path.rmdir()
        if rendered_dir.is_dir() and not any(rendered_dir.iterdir()):
            rendered_dir.rmdir()
except OSError as error:
    reason = f"EXDEV (different volumes): {error}" if error.errno == errno.EXDEV else str(error)
    sys.exit(f"ERROR: {reason}. Original and backup are preserved; use --uninstall to recover.")
if actions:
    print(f"Manifest: {state_path}")
PY
