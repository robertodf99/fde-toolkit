# Set up FDE Toolkit

Tell your agent: **“Follow https://github.com/robertodf99/fde-toolkit/blob/main/INSTALL.md”.**

Set up the Agent Workflow and Hook Me Up packages for working with agents and
answering macOS notifications. PRD Twin's CLI and agent skills are optional (step 7).

**Upgrade:** after pulling this change, re-run the installers. They repair their
owned links into the previous package locations after the usual preview and approval.
Older Hook Me Up versions' doctor hints and installed scripts point to raw URLs
under `tools/hook-me-up/` that no longer exist; use the new installer URL:
https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/hook-me-up/install.sh

**Agent rules:** ask before installing software or changing user configuration;
show proposed changes first. Never read, paste or use credentials, buy a plan,
or change global settings silently. Let the user handle sign-in. Stop and report
failed steps; preserve existing files and approvals. Every command block is
self-contained. If using another stable checkout path, replace `~/fde-toolkit`
in every command below; never use `/tmp` or a worktree for package symlinks.

1. **Check the two bootstrap tools:** `git --version && python3 --version`
   (Python 3.9+). If missing, ask before installing [Git](https://git-scm.com/downloads/)
   or [Python](https://www.python.org/downloads/).

2. **Clone or update.** For an existing folder, check origin and local changes
   before pulling; stop if it is another repo, a worktree or has changes:

   ```sh
   if [ -e "$HOME/fde-toolkit" ]; then
     [ -d "$HOME/fde-toolkit/.git" ] || { printf 'Not a regular clone\n'; exit 1; }
     origin=$(git -C "$HOME/fde-toolkit" remote get-url origin) || exit 1
     case "$origin" in
       https://github.com/robertodf99/fde-toolkit|https://github.com/robertodf99/fde-toolkit.git) ;;
       *) printf 'Different origin; stop and report\n'; exit 1 ;;
     esac
     changes=$(git -C "$HOME/fde-toolkit" status --short) || exit 1
     [ -z "$changes" ] || { printf 'Local changes; stop and report\n'; exit 1; }
     git -C "$HOME/fde-toolkit" pull --ff-only
   else
     git clone https://github.com/robertodf99/fde-toolkit "$HOME/fde-toolkit"
   fi
   ```

   Run `bash "$HOME/fde-toolkit/scripts/check-setup.sh"` for the full inventory
   (✗ is expected before setup). Ask before installing missing components from
   [Claude Code](https://code.claude.com/docs/en/setup),
   [Codex CLI](https://developers.openai.com/codex/cli), [Herdr Desktop + Core](https://herdr.dev/download/)
   or [jq](https://jqlang.org/download/). After explicit permission, install
   [Superpowers](https://github.com/obra/superpowers#installation) for each available
   runtime with its CLI:

   ```sh
   if command -v claude >/dev/null 2>&1; then
     claude_plugins=$(claude plugin list --json) || exit 1
     claude_plugin_state=$(printf '%s\n' "$claude_plugins" | python3 -c '
   import json, sys

   plugins = json.load(sys.stdin)
   if not isinstance(plugins, list):
       raise SystemExit("Unexpected Claude plugin list format")
   matches = [p for p in plugins if isinstance(p, dict) and p.get("id") == "superpowers@claude-plugins-official"]
   if len(matches) > 1:
       raise SystemExit("Duplicate Claude Superpowers plugin entries")
   if not matches:
       print("absent")
   elif matches[0].get("enabled") is True:
       print("enabled")
   else:
       print("disabled")
   ') || exit 1
     case "$claude_plugin_state" in
       enabled) printf 'Superpowers is already enabled for Claude\n' ;;
       disabled) claude plugin enable superpowers@claude-plugins-official || exit 1 ;;
       absent) claude plugin install superpowers@claude-plugins-official || exit 1 ;;
       *) printf 'Unknown Claude Superpowers state: %s\n' "$claude_plugin_state" >&2; exit 1 ;;
     esac
   else
     printf 'Skipping Claude Superpowers: claude is not on PATH\n'
   fi
   if command -v codex >/dev/null 2>&1; then
     if codex plugin list 2>/dev/null | grep -Eiq 'superpowers.*enabled'; then
       printf 'Superpowers is already enabled for Codex\n'
     else
       codex plugin add superpowers@openai-curated-remote || exit 1
     fi
   else
     printf 'Skipping Codex Superpowers: codex is not on PATH\n'
   fi
   ```

   If a command fails, use that runtime's interactive plugin menu as a fallback.
   [gh](https://cli.github.com/) is optional. Hook Me Up needs macOS 14+
   (`sw_vers -productVersion`); on Linux skip it.

3. **Hook Me Up, after permission to install the app.** Preview the hooks without
   `/dev/tty` prompts, clearing any inherited auto-yes flag:

   ```sh
   env -u HOOK_ME_UP_YES HOOK_ME_UP_NO_TTY=1 bash "$HOME/fde-toolkit/packages/hook-me-up/install.sh"
   ```

   This installs the app, login agent and editor extension but leaves hook settings
   alone. Show the diff for `~/.claude/settings.json`; **only after explicit yes**:
   `HOOK_ME_UP_YES=1 bash "$HOME/fde-toolkit/packages/hook-me-up/install.sh"`.
   Allow notifications, choose **Alerts**, restart Claude Code sessions, then run
   `"$HOME/Applications/Hook Me Up.app/Contents/MacOS/hook-me-up-setup" doctor`.
   [First-run details](packages/hook-me-up/README.md#first-run).

4. **Agent Workflow:** run `bash "$HOME/fde-toolkit/packages/agent-workflow/install.sh"`
   and show its dry-run plan. After approval, repeat with `--yes`.
   It links skills, roles and Herdr templates, backing up originals under
   `~/.local/share/agent-workflow/backups/`. For partial setups use
   `--only claude|codex|hc`; the checker reports omitted components.
   The optional private profile field `language: es` or `language: en` controls
   deliverables: repo AGENTS.md / CLAUDE.md → profile `language` → predominant
   language of existing commits and docs → Spanish. The coordinator states it in
   the brief; roles apply the rule if absent. This covers commits, PRs, tickets,
   plans, reviews, code comments and role reports, independently of the methodology's
   language. Existing `language` fields need no changes. Update private HERDR.md,
   profiles and runners (`WORKFLOW*.md`) that name old roles or `aw-*` templates:
   `planificador` → `planner`, `implementador-simple` → `implementer-simple`,
   `implementador` → `implementer`, `implementador-delicado` → `implementer-sensitive`,
   `revisor` → `reviewer`. Apply these renames to template names too. For TOML
   names/files, use `implementador_simple` → `implementer_simple` and
   `implementador_delicado` → `implementer_sensitive`.
   [Installation details](packages/agent-workflow/README.md#local-installation).

5. **Personal precedence, only with permission.** This prevents Superpowers
   routing before the methodology loads. Replace the old Spanish line with the
   English line below; add it only if neither exists. This preserves other content
   and avoids duplicates:

   ```sh
   python3 - <<'PYTHON'
   from pathlib import Path

   legacy_line = 'Para trabajo de desarrollo usa la skill agent-workflow; su triaje decide qué skills de Superpowers aplican.'
   line = 'For development work use the agent-workflow skill; its triage decides which Superpowers skills apply.'
   for name in (".claude/CLAUDE.md", ".codex/AGENTS.md"):
       path = Path.home() / name
       lines = path.read_text().splitlines() if path.exists() else []
       lines = [entry for entry in lines if entry != legacy_line]
       if line not in lines:
           lines.append(line)
       path.parent.mkdir(parents=True, exist_ok=True)
       path.write_text("\n".join(lines) + "\n")
   PYTHON
   ```

6. **Herdr:** open Desktop and run `herdr-app ls`. Reuse the space named after
   the target repo; stop if ambiguous. Only if absent, after permission, run this
   with the command's working directory set to that project:
   `herdr-app do space.new --name "$(basename "$(git rev-parse --show-toplevel)")" --folder "$(git rev-parse --show-toplevel)"`.
   Optional private `herdr_space` overrides: [Herdr protocol](packages/agent-workflow/skills/agent-workflow/references/herdr-hc.md).

7. **PRD Twin, optional; no clone needed.** Requires Python 3.9+ with `python3`
   on PATH to extract the archive, Git, [uv](https://docs.astral.sh/uv/), curl and
   Bash. Ask before installing a missing prerequisite. Preview the latest stable
   PRD Twin release:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash
   ```

   Show the proposed CLI command and skill copies; after explicit approval:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash -s -- --yes
   prd-twin --version
   ```

   Use `--version 0.10.0` to pin a release. The CLI installs from that Git tag;
   both skills are copied to `~/.claude/skills/prd-twin-{index,update}` and
   `~/.codex/skills/prd-twin-{index,update}`. `--only claude|codex` selects skill
   destinations; the CLI is always installed. The CLI install replaces an existing
   PRD Twin tool and resolves dependencies from package requirements, without
   `uv.lock`. Skill copies carry a tag/hash marker: modified or extra files,
   foreign destinations and symlinked config parents cause refusal before changes.
   No user files are replaced. Restart the runtime to discover the skills, then
   ask it to use `prd-twin-index` in a clean target repo. For feature PRs with a
   graph, use `prd-twin-update` with the affected requirement IDs. A copied skill
   without the CLI reports the missing prerequisite and stops.
   Contributors can still link skills from a stable checkout with its `install.sh`;
   each mode refuses destinations installed by the other mode. Remove the old mode
   before switching. See [usage and checks](packages/prd-twin/README.md#agent-skills).

8. **Verify:** `bash "$HOME/fde-toolkit/scripts/check-setup.sh"` (offline, read-only).
   Fix each ✗; confirm `claude plugin list` and `codex plugin list` show Superpowers
   enabled. For a smoke test, prepare a disposable project's **own Herdr space
   using step 6**, then ask:
   “use the Agent Workflow methodology to fix these two specific typos
   in known files, level N1”. Confirm N1 and a Codex tab in that space.
   A single-value change may be N0 and stay inline.

9. **Update/remove:** repeat step 2, then steps 3–4 (and optional step 7), including dry-run and consent.
   To remove Hook Me Up, after permission, preview hook removal without prompts:
   `env -u HOOK_ME_UP_YES HOOK_ME_UP_NO_TTY=1 bash "$HOME/fde-toolkit/packages/hook-me-up/uninstall.sh"`.
   After explicit yes, run `HOOK_ME_UP_YES=1 bash "$HOME/fde-toolkit/packages/hook-me-up/uninstall.sh"`.
   Preview Agent Workflow removal with `bash "$HOME/fde-toolkit/packages/agent-workflow/install.sh" --uninstall`;
   after approval repeat with `--yes`. Legacy role backups are kept, not restored;
   the installer reports their paths. Uninstall restores other originals; destinations
   no longer owned are preserved and reported. Missing backups are reported;
   owned links are still removed and unresolved entries stay in the manifest.
   Keep the checkout until its links are removed. [Details](packages/agent-workflow/README.md#local-installation).
   To update PRD Twin release copies, repeat step 7 (latest stable tag by default),
   including preview and approval. To remove them, preview:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash -s -- --uninstall
   ```

   After explicit approval, repeat with `--uninstall --yes`. Only unchanged owned
   copies are removed. `--only claude|codex` retains the shared CLI. Full removal
   uninstalls the CLI when uv is on PATH and `uv tool list` shows it; if uv is
   absent, the CLI step is reported as skipped and copy removal continues.
   Conflicts are preserved and reported before changes. Unrelated skills and
   project `.prd-twin/` manifests remain. Checkout symlink installations still use
   `bash "$HOME/fde-toolkit/packages/prd-twin/install.sh" --uninstall`, then `--yes`
   after approval, plus `uv tool uninstall prd-twin` for that CLI. Keep the checkout
   until its links are removed. Only links targeting that checkout or its previous
   package location are owned; foreign files/links, including moved checkouts, are
   preserved and reported. Resolve conflicts explicitly before retrying.
