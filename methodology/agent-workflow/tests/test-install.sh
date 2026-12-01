#!/usr/bin/env bash
# Fake HOME only; never installs into real configuration.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
python3 -B - "$root" <<'PY'
import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap

root = Path(sys.argv[1])
count = 0
with tempfile.TemporaryDirectory(prefix="aw-test-") as temporary:
    home = Path(temporary) / "home with spaces"
    home.mkdir()
    env = dict(os.environ, HOME=str(home))
    def run(*args, ok=True, extra_env=None, source_root=None):
        global count
        result = subprocess.run(["bash", str((source_root or root) / "install.sh"), *args],
                                env=dict(env, **(extra_env or {})), text=True, capture_output=True)
        assert (result.returncode == 0) == ok, (args, result.stdout, result.stderr)
        assert "Traceback" not in result.stderr, result.stderr
        count += 1
        return result.stdout + result.stderr
    def snapshot():
        return sorted(str(p.relative_to(home)) for p in home.rglob("*"))
    state = home / ".local/share/agent-workflow/install-manifest.json"
    skill = home / ".claude/skills/agent-workflow"
    codex = home / ".codex/skills/agent-workflow"
    agent = home / ".claude/agents/implementer.md"
    assert "DRY-RUN" in run() and snapshot() == []
    skill.mkdir(parents=True)
    (skill / "original.txt").write_text("original")
    agent.parent.mkdir(parents=True)
    agent.symlink_to("missing-original")
    before = snapshot()
    run("--only", "claude")
    assert snapshot() == before
    run("--yes", "--only", "claude")
    assert len(json.loads(state.read_text())["entries"]) == 6 and not codex.exists()
    assert skill.resolve() == root / "skills/agent-workflow"
    assert not list((state.parent / "backups").rglob("manifest.json")), "There must be only one main manifest"
    before, manifest = snapshot(), state.read_text()
    run("--yes", "--only", "claude")
    assert snapshot() == before and state.read_text() == manifest
    run("--yes")
    assert len(json.loads(state.read_text())["entries"]) == 17
    # Launch installed templates with the tab fallback's literal single-space argv split.
    launcher_bin = Path(temporary) / "launcher-bin"
    launcher_bin.mkdir()
    for cli in ("claude", "codex"):
        stub = launcher_bin / cli
        stub.write_text(f"#!{sys.executable}\n" +
                        "import json, os, sys\nprint(json.dumps([os.environ.get('HOOK_ME_UP_QUIET'), sys.argv[1:]]))\n")
        stub.chmod(0o755)
    launch_env = dict(env, PATH=str(launcher_bin) + os.pathsep + os.defpath)
    launch_env.pop("HOOK_ME_UP_QUIET", None)
    templates = sorted((home / ".config/herdr-core/templates").glob("aw-*.md"))
    assert len(templates) == 5
    for template in templates:
        command = template.read_text().split("command: ", 1)[1].splitlines()[0]
        argv = command.split(" ")
        brief = "Synthetic assignment with spaces"
        result = subprocess.run([*argv, brief], env=launch_env, text=True, capture_output=True)
        assert result.returncode == 0, (template.name, result.stdout, result.stderr)
        quiet, received_args = json.loads(result.stdout)
        assert quiet == "1", (template.name, quiet)
        assert received_args == [*argv[3:], brief], (template.name, received_args)
    before, manifest = snapshot(), state.read_text()
    run("--uninstall")
    assert snapshot() == before and state.read_text() == manifest
    # A link replaced by the user is never followed or deleted.
    foreign = home / "foreign-file"
    foreign.write_text("preserve")
    codex.unlink()
    codex.symlink_to(foreign)
    replaced = agent  # Must also preserve the original backup for this destination.
    replaced.unlink()
    replaced.write_text("user file")
    assert "--uninstall" not in run("--yes", "--only", "codex", ok=False)
    output = run("--yes", "--uninstall")
    assert "WARNING:" in output and "foreign destination" in output
    assert codex.is_symlink() and codex.resolve() == foreign.resolve() and foreign.read_text() == "preserve"
    assert replaced.read_text() == "user file"
    assert (skill / "original.txt").read_text() == "original", "The rest must be uninstalled"
    assert set(json.loads(state.read_text())["entries"]) == {str(codex), str(replaced)}
    for path in (codex, replaced):  # The fixture reverts foreign changes.
        path.unlink()
        path.symlink_to(json.loads(manifest)["entries"][str(path)]["target"])
    run("--yes", "--uninstall")
    assert (skill / "original.txt").read_text() == "original"
    assert agent.is_symlink() and os.readlink(agent) == "missing-original"
    assert json.loads(state.read_text())["entries"] == {}
    # Missing backup: warn, remove the owned link and process other destinations.
    run("--yes", "--only", "claude")
    backup = Path(json.loads(state.read_text())["entries"][str(skill)]["backup"])
    parked = backup.with_name("parked-original")
    backup.rename(parked)
    before, manifest = snapshot(), state.read_text()
    assert "missing backup" in run("--uninstall")
    assert snapshot() == before and state.read_text() == manifest
    output = run("--yes", "--uninstall")
    assert "WARNING:" in output and "missing backup" in output
    assert not os.path.lexists(skill), "The owned link must be removed"
    assert set(json.loads(state.read_text())["entries"]) == {str(skill)}
    assert agent.is_symlink() and os.readlink(agent) == "missing-original"
    parked.rename(backup)
    run("--yes", "--uninstall")
    assert (skill / "original.txt").read_text() == "original"
    assert json.loads(state.read_text())["entries"] == {}
    # Failures before and after moving the original: the single manifest is enough.
    injection = Path(temporary) / "inject"
    injection.mkdir()
    (injection / "sitecustomize.py").write_text('''import errno
import os
from pathlib import Path
rename, symlink = Path.rename, Path.symlink_to
def fail_rename(self, target):
    if str(self) == os.environ["AW_TEST_PATH"] and os.environ["AW_TEST_FAIL"] == "move":
        raise OSError(errno.EXDEV, "simulated EXDEV")
    return rename(self, target)
def fail_symlink(self, target, **kwargs):
    if str(self) == os.environ["AW_TEST_PATH"]:
        raise OSError(errno.EIO, "simulated link failure")
    return symlink(self, target, **kwargs)
Path.rename, Path.symlink_to = fail_rename, fail_symlink
''')
    for failure in ("move", "link"):
        output = run("--yes", "--only", "claude", ok=False, extra_env={
            "PYTHONPATH": str(injection), "AW_TEST_PATH": str(skill), "AW_TEST_FAIL": failure})
        assert "ERROR:" in output and (failure != "move" or "EXDEV" in output)
        entry = json.loads(state.read_text())["entries"][str(skill)]
        original = skill if failure == "move" else Path(entry["backup"])
        assert (original / "original.txt").read_text() == "original"
        run("--yes", "--uninstall")
        assert (skill / "original.txt").read_text() == "original"
        assert json.loads(state.read_text())["entries"] == {}
    # Upgrade from legacy role names using the installer's ownership manifest.
    legacy_roles = ("planificador", "implementador-simple", "implementador",
                    "implementador-delicado", "revisor")
    english_roles = ("planner", "implementer-simple", "implementer",
                     "implementer-sensitive", "reviewer")
    def role_paths(roles):
        return [(runtime, home / destination / (prefix + role.replace("-", separator) + suffix))
                for runtime, destination, prefix, separator, suffix in (
                    ("claude", ".claude/agents", "", "-", ".md"),
                    ("codex", ".config/agent-workflow/.codex/agents", "", "_", ".toml"),
                    ("hc", ".config/herdr-core/templates", "aw-", "-", ".md"))
                for role in roles]
    legacy_paths = role_paths(legacy_roles)
    new_paths = role_paths(english_roles)
    legacy_backups = {}
    def seed_legacy(source_base=root, include_skills=False):
        records = {}
        for runtime, path in legacy_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            folder = {"claude": "agents", "codex": "codex/agents", "hc": "hc/templates"}[runtime]
            target = str(source_base / folder / path.name)
            path.symlink_to(target)  # Broken after the source role was renamed.
            backup = state.parent / "backups/legacy-roles" / runtime / path.name
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text("old role")
            legacy_backups[path] = backup
            records[str(path)] = {"runtime": runtime, "target": target, "backup": str(backup)}
        if include_skills:
            for runtime, path in (("claude", skill), ("codex", codex)):
                backup = state.parent / "backups/legacy-skills" / runtime
                if os.path.lexists(path):
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    path.rename(backup)
                else:
                    backup = None
                path.parent.mkdir(parents=True, exist_ok=True)
                target = str(source_base / "skills/agent-workflow")
                path.symlink_to(target)
                records[str(path)] = {"runtime": runtime, "target": target,
                                      "backup": str(backup) if backup else None}
        state.write_text(json.dumps({"version": 1, "entries": records}))
    agent.unlink()  # Remove the original fixture restored by earlier checks.
    seed_legacy()
    before, manifest = snapshot(), state.read_text()
    run()
    assert snapshot() == before and state.read_text() == manifest
    output = run("--yes", "--only", "claude")
    assert all(not os.path.lexists(p) for r, p in legacy_paths if r == "claude"), "Legacy backups must not be restored"
    assert all(legacy_backups[p].read_text() == "old role" and str(legacy_backups[p]) in output
               for r, p in legacy_paths if r == "claude")
    assert all(p.is_symlink() for r, p in legacy_paths if r != "claude")
    assert all(p.is_symlink() for r, p in new_paths if r == "claude")
    output = run("--yes")
    assert all(not os.path.lexists(p) for _, p in legacy_paths)
    assert all(backup.read_text() == "old role" for backup in legacy_backups.values())
    assert all(str(legacy_backups[p]) in output for r, p in legacy_paths if r != "claude")
    assert all(p.is_symlink() and p.exists() for _, p in new_paths)
    assert len(json.loads(state.read_text())["entries"]) == 17
    run("--yes", "--uninstall")
    assert all(not os.path.lexists(p) for _, p in legacy_paths + new_paths)
    assert json.loads(state.read_text())["entries"] == {}
    # Direct removal preserves and reports all legacy backups without restoring them.
    seed_legacy()
    output = run("--yes", "--uninstall")
    assert all(not os.path.lexists(p) for _, p in legacy_paths)
    assert all(backup.read_text() == "old role" and str(backup) in output
               for backup in legacy_backups.values())
    assert json.loads(state.read_text())["entries"] == {}
    # Previous English installs also used legacy role names, with targets in the English subtree.
    for uninstall in (False, True):
        seed_legacy(root / "en", include_skills=True)
        before, manifest = snapshot(), state.read_text()
        original_entries = json.loads(manifest)["entries"]
        run(*(["--uninstall"] if uninstall else []))
        assert snapshot() == before and state.read_text() == manifest
        output = run("--yes", *(["--uninstall"] if uninstall else []))
        assert all(not os.path.lexists(p) for _, p in legacy_paths)
        assert all(backup.read_text() == "old role" and str(backup) in output
                   for backup in legacy_backups.values())
        if not uninstall:
            entries = json.loads(state.read_text())["entries"]
            assert len(entries) == 17
            assert all(p.is_symlink() and p.exists() for _, p in new_paths)
            for path in (skill, codex):
                assert path.resolve() == root / "skills/agent-workflow"
                assert entries[str(path)]["backup"] == original_entries[str(path)]["backup"]
            run("--yes", "--uninstall")
        assert all(not os.path.lexists(p) for _, p in legacy_paths + new_paths)
        assert (skill / "original.txt").read_text() == "original"
        assert json.loads(state.read_text())["entries"] == {}
    # Missing legacy backups do not leave owned links or stale manifest records.
    seed_legacy()
    missing_backup = legacy_backups[legacy_paths[0][1]]
    missing_backup.unlink()
    output = run("--yes", "--uninstall")
    assert "missing legacy backup" in output and str(missing_backup) in output
    assert all(not os.path.lexists(p) for _, p in legacy_paths)
    assert json.loads(state.read_text())["entries"] == {}
    # A crash before moving a legacy original must leave the file and drop only its pending record.
    for uninstall in (False, True):
        seed_legacy()
        intact = legacy_paths[0][1]
        intact.unlink()
        intact.write_text("unmoved original")
        legacy_backups[intact].unlink()
        records = json.loads(state.read_text())
        records["entries"][str(intact)]["pending"] = True
        state.write_text(json.dumps(records))
        before, manifest = snapshot(), state.read_text()
        args = ["--uninstall"] if uninstall else []
        output = run(*args)
        assert f"RECOVER {intact}" in output, output
        assert snapshot() == before and state.read_text() == manifest
        run("--yes", *args)
        assert intact.read_text() == "unmoved original" and not intact.is_symlink()
        assert str(intact) not in json.loads(state.read_text())["entries"]
        assert not legacy_backups[intact].exists()
        if not uninstall:
            run("--yes", "--uninstall")
            assert intact.read_text() == "unmoved original"
        assert json.loads(state.read_text())["entries"] == {}
        intact.unlink()  # Reset only the test fixture for the next case.
    # Migration preserves foreign files/links, untracked links and saved originals.
    seed_legacy()
    tracked_file, tracked_link, untracked = [p for _, p in legacy_paths[:3]]
    tracked_file.unlink()
    tracked_file.write_text("user file")
    tracked_link.unlink()
    tracked_link.symlink_to(foreign)
    records = json.loads(state.read_text())
    records["entries"][str(tracked_file)]["pending"] = True  # An existing backup prevents intact-original recovery.
    del records["entries"][str(untracked)]
    removed = legacy_paths[3][1]
    original_backup = legacy_backups[removed]
    original_backup.write_text("saved original")
    state.write_text(json.dumps(records))
    output = run("--yes")
    assert tracked_file.read_text() == "user file"
    assert tracked_link.is_symlink() and tracked_link.resolve() == foreign.resolve()
    assert untracked.is_symlink()
    assert not os.path.lexists(removed)
    assert original_backup.read_text() == "saved original" and str(original_backup) in output
    assert set(json.loads(state.read_text())["entries"]) == {
        str(tracked_file), str(tracked_link),
        *(str(p) for _, p in new_paths), str(skill), str(codex)}
    run("--yes", "--uninstall")
    assert all(not os.path.lexists(p) for _, p in new_paths)
    assert tracked_file.read_text() == "user file" and untracked.is_symlink()
    assert tracked_link.resolve() == foreign.resolve() and foreign.read_text() == "preserve"
    assert not os.path.lexists(removed) and original_backup.read_text() == "saved original"
    # Run the documented migration and real checker without any external tools.
    install_doc = (root.parent.parent / "INSTALL.md").read_text()
    step = install_doc.split("5. **Personal precedence", 1)[1].split("6. **Herdr", 1)[0]
    migration = textwrap.dedent(re.search(r"```sh\n(.*?)```", step, re.S)[1])
    legacy_line = "Para trabajo de desarrollo usa la skill agent-workflow; su triaje decide qué skills de Superpowers aplican."
    line = "For development work use the agent-workflow skill; its triage decides which Superpowers skills apply."
    isolated_bin = home / "test-bin"
    isolated_bin.mkdir()
    (isolated_bin / "python3").symlink_to(sys.executable)
    setup_env = dict(env, PATH=str(isolated_bin))
    precedence_files = [home / name for name in (".claude/CLAUDE.md", ".codex/AGENTS.md")]
    checker = root.parent.parent / "scripts/check-setup.sh"
    for fixture in (legacy_line, legacy_line + "\n" + line, line, ""):
        for path in precedence_files:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Other instructions\n" + fixture + "\n")
        result = subprocess.run(["/bin/bash", str(checker)], env=setup_env, text=True, capture_output=True)
        reports = [entry for entry in result.stdout.splitlines() if "Precedence in ~/" in entry]
        assert len(reports) == 2, (result.stdout, result.stderr)
        if legacy_line in fixture:
            assert all("outdated" in entry.lower() and "replace" in entry.lower() and entry.startswith("✗")
                       for entry in reports), reports
        elif line in fixture:
            assert all(entry.startswith("✓") for entry in reports), reports
        else:
            assert all("add" in entry.lower() and entry.startswith("✗") for entry in reports), reports
        for _ in range(2):  # Migration is idempotent and preserves other instructions.
            result = subprocess.run(["/bin/bash", "-c", migration], env=env, text=True, capture_output=True)
            assert result.returncode == 0, (result.stdout, result.stderr)
            assert all(path.read_text().splitlines().count(line) == 1
                       and legacy_line not in path.read_text().splitlines()
                       and "Other instructions" in path.read_text().splitlines()
                       for path in precedence_files), "Precedence migration must replace the old line"
        result = subprocess.run(["/bin/bash", str(checker)], env=setup_env, text=True, capture_output=True)
        assert all("✓ Precedence in ~/" + str(path.relative_to(home)) in result.stdout
                   for path in precedence_files), (result.stdout, result.stderr)
    state.write_text('{"version": 1, "entries": {"invalid": {"target": 123}}}')
    assert "manifest" in run("--yes", ok=False)
    # Model configuration is private; all runtime/role combinations render only tokens.
    home = Path(temporary) / "models home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home))
    state = home / ".local/share/agent-workflow/install-manifest.json"
    rendered = state.parent / "rendered"
    models = home / ".config/agent-workflow/models.json"
    paths = role_paths(english_roles)
    def source_for(runtime, path):
        return root / {"claude": "agents", "codex": "codex/agents", "hc": "hc/templates"}[runtime] / path.name
    def contents():
        return [(str(p.relative_to(home)), "link", os.readlink(p)) if p.is_symlink()
                else (str(p.relative_to(home)), "file", p.read_bytes()) if p.is_file()
                else (str(p.relative_to(home)), "directory", None)
                for p in sorted(home.rglob("*"))]
    run("--yes")
    assert all(os.readlink(p) == str(source_for(r, p)) for r, p in paths)
    assert not rendered.exists(), "Defaults must keep direct source symlinks"
    run("--yes", "--uninstall")
    models.parent.mkdir(parents=True, exist_ok=True)
    config = {
        "claude": {role: "haiku" for role in english_roles},
        "codex": {role: {"model": "synthetic-codex", "effort": "low"} for role in english_roles},
        "herdr": {role: "sonnet" if role in ("planner", "reviewer")
                  else {"model": "synthetic-herdr", "effort": "medium"} for role in english_roles},
    }
    models.write_text(json.dumps(config))
    before = contents()
    output = run()
    assert contents() == before and not rendered.exists()
    assert output.count("OVERRIDE ") == 15, output
    assert "OVERRIDE claude implementer-simple: sonnet -> haiku" in output
    output = run("--yes", "--only", "claude")
    assert output.count("OVERRIDE ") == 5
    assert not (rendered / "codex").exists() and not (rendered / "herdr").exists()
    # Back up an original before installing an overridden role.
    original = home / ".config/herdr-core/templates/aw-reviewer.md"
    original.parent.mkdir(parents=True, exist_ok=True)
    original.write_text("original reviewer")
    run("--yes")
    for runtime, path in paths:
        source = source_for(runtime, path).read_text()
        if runtime == "claude":
            expected = re.sub(r"^model: .+$", "model: haiku", source, count=1, flags=re.M)
        elif runtime == "codex":
            expected = re.sub(r'^model = ".+"$', 'model = "synthetic-codex"', source, count=1, flags=re.M)
            expected = re.sub(r'^model_reasoning_effort = ".+"$', 'model_reasoning_effort = "low"', expected, count=1, flags=re.M)
        elif path.name in ("aw-planner.md", "aw-reviewer.md"):
            expected = source.replace("--model opus", "--model sonnet", 1)
        else:
            expected = re.sub(r" -m [^ ]+", " -m synthetic-herdr", source, count=1)
            expected = re.sub(r"model_reasoning_effort=[^ \n]+", "model_reasoning_effort=medium", expected, count=1)
        target = rendered / ("herdr" if runtime == "hc" else runtime) / path.name
        assert os.readlink(path) == str(target), path
        assert path.read_text() == expected, path
        assert json.loads(state.read_text())["entries"][str(path)]["target"] == str(target)
    before = contents()
    run("--yes")
    assert contents() == before, "Reinstall must be idempotent"
    # Re-render even when the link is already owned and points at the rendered path.
    installed = home / ".claude/agents/planner.md"
    installed.write_text("stale role text")
    run("--yes")
    assert installed.read_text() == (root / "agents/planner.md").read_text().replace("model: opus", "model: haiku", 1)
    # Simulate git pull: reinstall uses new source text beneath the same overrides.
    updated_source = Path(temporary) / "updated source"
    shutil.copytree(root, updated_source, ignore=shutil.ignore_patterns(".env", ".env.*"))
    for runtime, path in paths:
        updated = updated_source / source_for(runtime, path).relative_to(root)
        updated.write_text(updated.read_text() + "\n# Synthetic source update\n")
    run("--yes", source_root=updated_source)
    assert all(path.read_text().endswith("# Synthetic source update\n") for _, path in paths)
    run("--yes")
    assert all("# Synthetic source update" not in path.read_text() for _, path in paths)
    # Foreign destinations preserve their rendered file and original ownership record.
    guarded = home / ".claude/agents/reviewer.md"
    guarded_target = Path(os.readlink(guarded))
    guarded.unlink()
    guarded.write_text("user replacement")
    before = contents()
    assert "foreign destination" in run("--yes", ok=False)
    assert contents() == before
    assert "foreign destination" in run("--yes", "--uninstall", "--only", "claude")
    assert guarded.read_text() == "user replacement" and guarded_target.is_file()
    assert str(guarded) in json.loads(state.read_text())["entries"]
    guarded.unlink()
    guarded.symlink_to(guarded_target)
    run("--yes", "--only", "claude")
    # Fail after rendering but before linking: pending state still restores the original.
    run("--yes", "--uninstall", "--only", "claude")
    guarded.write_text("original agent")
    output = run("--yes", "--only", "claude", ok=False, extra_env={
        "PYTHONPATH": str(injection), "AW_TEST_PATH": str(guarded), "AW_TEST_FAIL": "link"})
    assert "simulated link failure" in output
    entry = json.loads(state.read_text())["entries"][str(guarded)]
    assert entry["pending"] and Path(entry["backup"]).read_text() == "original agent"
    assert guarded_target.is_file()
    models.write_text('{"claude":')  # Broken config must not block pending recovery.
    run("--yes", "--uninstall", "--only", "claude")
    assert guarded.read_text() == "original agent" and not guarded_target.exists()
    models.write_text(json.dumps(config))
    run("--yes", "--only", "claude")
    # Recovery also cleans renders if restoration completed before the manifest save.
    run("--yes", "--uninstall", "--only", "claude")
    output = run("--yes", "--only", "claude", ok=False, extra_env={
        "PYTHONPATH": str(injection), "AW_TEST_PATH": str(guarded), "AW_TEST_FAIL": "link"})
    assert "simulated link failure" in output
    entry = json.loads(state.read_text())["entries"][str(guarded)]
    Path(entry["backup"]).rename(guarded)
    run("--yes", "--uninstall", "--only", "claude")
    assert guarded.read_text() == "original agent" and not guarded_target.exists()
    run("--yes", "--only", "claude")
    # Effort-only and model-only objects leave the other token alone.
    models.write_text(json.dumps({"codex": {"planner": {"effort": "minimal"}, "implementer": "model-only"},
                                 "herdr": {"implementer": {"effort": "xhigh"},
                                           "implementer-simple": {"model": "model-only"}},
                                 "claude": {"reviewer": {"model": "sonnet"}}}))
    run("--yes")
    assert (home / ".config/agent-workflow/.codex/agents/planner.toml").read_text() == (root / "codex/agents/planner.toml").read_text().replace('model_reasoning_effort = "high"', 'model_reasoning_effort = "minimal"', 1)
    assert (home / ".config/herdr-core/templates/aw-implementer.md").read_text() == (root / "hc/templates/aw-implementer.md").read_text().replace("model_reasoning_effort=high", "model_reasoning_effort=xhigh", 1)
    assert (home / ".config/agent-workflow/.codex/agents/implementer.toml").read_text() == (root / "codex/agents/implementer.toml").read_text().replace('model = "gpt-6.1-sol"', 'model = "model-only"', 1)
    assert (home / ".config/herdr-core/templates/aw-implementer-simple.md").read_text() == (root / "hc/templates/aw-implementer-simple.md").read_text().replace("-m gpt-6-luna", "-m model-only", 1)
    assert (home / ".claude/agents/reviewer.md").read_text() == (root / "agents/reviewer.md").read_text().replace("model: opus", "model: sonnet", 1)
    assert not (rendered / "claude/planner.md").exists()
    assert os.readlink(installed) == str(root / "agents/planner.md")
    models.unlink()
    run("--yes")
    assert all(os.readlink(p) == str(source_for(r, p)) for r, p in paths)
    assert not list(rendered.rglob("*.md")) and not list(rendered.rglob("*.toml"))
    models.write_text(json.dumps(config))
    run("--yes")
    before = contents()
    run("--uninstall")
    assert contents() == before
    run("--yes", "--uninstall")
    assert original.read_text() == "original reviewer"
    assert not list(rendered.rglob("*.md")) and not list(rendered.rglob("*.toml"))
    assert json.loads(state.read_text())["entries"] == {}
    # Missing backups still remove owned links and renders, retaining recovery records.
    run("--yes")
    models.write_text(json.dumps({"herdr": {"reviewer": "sonnet"}}))
    run("--yes")
    missing_target = Path(os.readlink(original))
    backup = Path(json.loads(state.read_text())["entries"][str(original)]["backup"])
    parked = backup.with_name("parked-model-original")
    backup.rename(parked)
    assert "missing backup" in run("--yes", "--uninstall", "--only", "hc")
    assert not os.path.lexists(original) and not missing_target.exists()
    assert str(original) in json.loads(state.read_text())["entries"]
    parked.rename(backup)
    run("--yes", "--uninstall")
    assert original.read_text() == "original reviewer"
    # Invalid configuration must fail before touching even existing installations.
    invalid = [
        {"codex": {"typo": "model"}}, {"typo": {}},
        {"claude": {"reviewer": {}}},
        {"claude": {"planner": {"effort": "high"}}},
        {"herdr": {"reviewer": {"effort": "low"}}},
        {"codex": {"planner": "two models"}},
        {"herdr": {"implementer": "bad\tmodel"}},
        {"claude": {"planner": 'bad"model'}},
        {"codex": {"planner": "bad'model"}},
        {"codex": {"planner": {"effort": "max"}}},
        {"codex": {"planner": {"effort": ""}}},
        {"codex": {"planner": {"unknown": "value"}}},
        {"claude": {"planner": ""}}, {"claude": {"planner": 123}},
        {"codex": {"planner": {"model": None}}},
        {"codex": {"planner": {"effort": False}}},
        {"claude": []}, [], None,
    ]
    models.write_text(json.dumps(config))
    run("--yes")
    for value in [json.dumps(item) for item in invalid] + ['{"claude":']:
        models.write_text(value)
        before = contents()
        output = run("--yes", "--only", "hc", ok=False)
        assert "ERROR:" in output and "models.json" in output, output
        assert contents() == before, "Validation must precede all writes"
    # Invalid config must not block normal uninstall or original restoration either.
    run("--yes", "--uninstall")
    assert original.read_text() == "original reviewer"
    assert not list(rendered.rglob("*.md")) and not list(rendered.rglob("*.toml"))
    assert json.loads(state.read_text())["entries"] == {}
    models.unlink()
    # Full uninstall cleans orphan renders/temps, even when no link actions remain.
    models.write_text(json.dumps({"claude": {"reviewer": "haiku"}}))
    run("--yes", "--only", "claude")
    guarded_target = Path(os.readlink(guarded))
    guarded.unlink()
    guarded.write_text("foreign agent")
    orphan = rendered / "codex/planner.toml"
    leftover = rendered / "herdr/aw-planner.md.crash.tmp"
    root_tmp = rendered / "crash.tmp"
    empty = rendered / "empty-runtime"
    unknown = rendered / "keep.txt"
    for path in (orphan, leftover, root_tmp, unknown):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic orphan")
    empty.mkdir()
    before = contents()
    run("--uninstall")
    assert contents() == before, "Dry-run must not clean orphan renders"
    run("--yes", "--uninstall", "--only", "claude")
    assert all(path.exists() for path in (orphan, leftover, root_tmp, empty))
    run("--yes", "--uninstall")
    assert not any(path.exists() for path in (orphan, leftover, root_tmp, empty))
    assert not (rendered / "codex").exists() and not (rendered / "herdr").exists()
    assert guarded_target.is_file() and guarded.read_text() == "foreign agent"
    assert unknown.read_text() == "synthetic orphan", "Only known renders and temps are removed"
    assert set(json.loads(state.read_text())["entries"]) == {str(guarded)}
    guarded.unlink()
    guarded.symlink_to(guarded_target)
    unknown.unlink()
    run("--yes", "--uninstall")
    assert guarded.read_text() == "original agent" and not rendered.exists()
print(f"test-install: {count} invocations verified in fake HOME")
print("test-models: 15 runtime/role overrides, source refresh, validation and recovery verified")
print("test-install: all five installed Herdr templates launch quiet with tab fallback argv")
print("test-setup: 4 precedence cases verified with the real checker and repeated documented migration")
PY
