# Agent Workflow

Agent Workflow is a common way of working with agents in Claude Code and Codex,
orchestrated through Herdr Core and proposed as a shared standard.
It is a methodology, not a tool. The shared source is the
[`agent-workflow` skill](skills/agent-workflow/SKILL.md), written in English;
the five roles keep the same body in all three formats.

## How it works

Your session is the coordinator: it triages the request, then dispatches only the
roles that level needs, one at a time, waiting for each result. Models shown are the
Herdr defaults and can be changed; native defaults are in [roles.md](skills/agent-workflow/references/roles.md).

```mermaid
flowchart TD
    U(["You: request or ticket"]) --> C["<b>Coordinator</b> · your session<br/>reads the brief and repo rules, triages"]

    C -->|"N3 · sensitive, open design<br/>or several tasks"| P["<b>planner</b><br/>Claude Opus · read-only"]
    P --> A{"You approve<br/>the plan"}
    A --> I
    C -->|"N1 · N2"| I["<b>Implementer</b> · Codex<br/>simple: gpt-6-luna, high<br/>standard: gpt-6.1-sol, high<br/>sensitive: gpt-6.1-sol, xhigh"]

    I -->|"N2 · N3"| R["<b>reviewer</b><br/>Claude Opus · fresh context, read-only"]
    R -.->|"findings · same implementer,<br/>max 2 repair rounds"| I
    R -.->|"still open after 2 rounds"| E(["Escalated to you"])

    C -->|"N0 · one line or value,<br/>edited inline"| V
    I -->|"N1 · no reviewer"| V
    R -->|"approved"| V["<b>Coordinator</b> verifies<br/>SHA, diff and evidence"]
    V --> PR(["Open PR · you merge"])

    classDef you fill:#fef3c7,stroke:#b45309,color:#1f2937
    classDef coord fill:#e0e7ff,stroke:#4338ca,color:#1f2937
    classDef claude fill:#fde2d4,stroke:#c2410c,color:#1f2937
    classDef codex fill:#d1fae5,stroke:#047857,color:#1f2937
    class U,A,E,PR you
    class C,V coord
    class P,R claude
    class I codex
```

Amber: you · indigo: coordinator · orange: Claude roles · green: Codex roles.
Triage picks the implementer: simple for N1, standard for N2–N3, sensitive for N3
work in sensitive areas (auth, data, migrations, security, deployment).
Only one implementer writes; roles never publish, merge or change the tracker.

| Level | Flow |
|---|---|
| N0 | Coordinator inline |
| N1 | Implementer-simple; the coordinator reviews and verifies |
| N2 | Implementer and independent reviewer |
| N3 | Planner, implementer or implementer-sensitive and reviewer |

N0–N2 do not invoke brainstorming or writing-plans. N3 activates them only
for open design or more than one task, respectively. Superpowers must be
installed for the selected practices; this package does not vendor or copy it.
The agent installs it as described in [INSTALL.md, step 2](../../INSTALL.md).

## Choosing models

Pick models per role and runtime in the optional private file
`~/.config/agent-workflow/models.json`. Without it, these defaults stay in place:

| Role | Claude (effort) | Codex (effort) | Herdr |
|---|---|---|---|
| planner | opus, high | gpt-6.1-sol, high | Claude opus |
| implementer-simple | sonnet, high | gpt-6-luna, high | Codex gpt-6-luna, high |
| implementer | opus, high | gpt-6.1-sol, high | Codex gpt-6.1-sol, high |
| implementer-sensitive | opus, xhigh | gpt-6.1-sol, xhigh | Codex gpt-6.1-sol, xhigh |
| reviewer | opus, high | gpt-6.1-sol, high | Claude opus |

Start with [models.example.json](models.example.json), or use this example:

```json
{
  "claude": {"implementer-simple": "haiku", "reviewer": {"model": "sonnet"}},
  "codex": {"implementer": {"model": "gpt-6.1-sol", "effort": "xhigh"}},
  "herdr": {
    "implementer-simple": {"model": "gpt-6-luna", "effort": "medium"},
    "reviewer": "sonnet"
  }
}
```

A value is a model string or an object with `model`, `effort`, or both.
Claude roles (including Herdr planner/reviewer) accept only `model`.
Codex roles accept `effort`: `minimal`, `low`, `medium`, `high` or `xhigh`.
Values must be non-empty strings without whitespace or quotes. Unknown runtimes,
roles or keys and invalid values stop installation before any files change.
Check that your CLI supports the model you choose. The config key `herdr`
corresponds to `--only hc`.

Edit the private file, preview with `bash methodology/agent-workflow/install.sh`,
then rerun `bash methodology/agent-workflow/install.sh --yes` to apply it.
Overridden roles link to copies under `~/.local/share/agent-workflow/rendered/`;
they refresh from the latest repo text only on reinstall. Other roles stay linked
to the repo and follow `git pull` directly. Remove an override and reinstall to
restore its repo link and remove its rendered copy. Uninstall removes rendered
copies and restores originals using the existing manifest.
Overrides apply only to script installs; plugin installs do not apply them.

## Quick start

Follow [INSTALL.md](../../INSTALL.md) to set up the methodology, tools, dependencies,
permissions and precedence from a terminal, and check the environment with one command.
Then, in any project, ask “use the Agent Workflow methodology” or invoke
`$agent-workflow`. Installation and restoration details follow below.

## Local installation

Requires Bash and Python 3.9+, available on macOS/Linux. For Herdr, Core 0.1.22
(`hc`) and Desktop (`herdr-app`); Claude Code/Codex must support the flags in
[roles.md](skills/agent-workflow/references/roles.md) and your models: the defaults
there or your `models.json` choices.
From a stable checkout, run:

```sh
bash methodology/agent-workflow/install.sh                 # dry-run
bash methodology/agent-workflow/install.sh --yes           # apply
bash methodology/agent-workflow/install.sh --only codex    # preview Codex only
bash methodology/agent-workflow/install.sh --yes --only hc
bash methodology/agent-workflow/install.sh --uninstall  # dry-run
bash methodology/agent-workflow/install.sh --yes --uninstall
```

`--only claude|codex|hc` limits installation and removal. Without `--yes` it creates
or changes no files. With `--yes` it creates these symlinks:

- Claude: `~/.claude/skills/agent-workflow` and five `~/.claude/agents/*.md`.
- Codex: `~/.codex/skills/agent-workflow` and five TOMLs in
  `~/.config/agent-workflow/.codex/agents/` (does not change global config).
- Herdr: five `~/.config/herdr-core/templates/aw-*.md`.

Originals stay in `~/.local/share/agent-workflow/backups/`; the main manifest
is at `~/.local/share/agent-workflow/install-manifest.json`.
Repeating installation is idempotent; removal restores originals.
Legacy role backups are kept, not restored; the installer reports their paths.
Destinations no longer owned by the installer are preserved and reported. If a backup
is missing, it warns and removes the owned link; unresolved records are kept.
It never follows or deletes foreign links; on failure, it preserves originals and backups.

Keep the checkout path: deleting a worktree breaks the links. The installer
warns about worktree sources. Do not run two installations at once.

## Private state and dispatch

Profiles, runners and overrides stay outside the repository in
`~/.config/agent-workflow`; reports and state in `~/.local/share/agent-workflow`.
An explicit assignment needs no profile or tracker. A tracker is
queried through MCP (e.g. Linear). Personal pointers in AGENTS.md / CLAUDE.md
are maintained separately.

The optional private profile field `language: es` or `language: en` sets the
language of deliverables (commits, PRs, tickets, plans, reviews, code comments
and role reports). Precedence: repo AGENTS.md / CLAUDE.md → profile `language`
→ predominant language of existing commits and docs → Spanish. The coordinator
states it in the brief; roles apply this rule if absent. The methodology's
language does not override this decision. Existing `language` fields need no changes.
Update private HERDR.md, profiles and runners (`WORKFLOW*.md`) that name old roles
or `aw-*` templates: `planificador` → `planner`, `implementador-simple` →
`implementer-simple`, `implementador` → `implementer`, `implementador-delicado` →
`implementer-sensitive`, `revisor` → `reviewer`. Apply these renames to template
names too. For TOML names/files, use `implementador_simple` → `implementer_simple`
and `implementador_delicado` → `implementer_sensitive`.

## Validation

```sh
bash methodology/agent-workflow/tests/check-roles.sh
bash methodology/agent-workflow/tests/test-install.sh
```

Installer tests use only a temporary HOME. The role check
verifies parity, Herdr models and flags, and generic privacy in this package
(including the [unattended contract](skills/agent-workflow/references/unattended.md))
and in the root AGENTS.md / CLAUDE.md, INSTALL.md and setup checker. If
`~/.config/agent-workflow/private-terms.txt` exists, it adds its terms (one string per
line, comments with `#`) to the local scan without printing them. It does not create that file.
The [triage test](tests/triage-cases.md) is a written walkthrough, not a trial
with independent agents or a live Herdr Desktop test.
