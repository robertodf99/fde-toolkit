# Agent Workflow

Agent Workflow is a common way of working with agents in Claude Code and Codex,
orchestrated through Herdr Core and proposed as a shared standard.
This package's shared source is the
[`agent-workflow` skill](skills/agent-workflow/SKILL.md), written in English;
the five roles keep the same body in all three formats.

## How it works

Your session coordinates the request, triages it and dispatches only the roles
that level needs. Within each part, the coordinator waits for each role's result
before the next phase. Models shown are the Herdr defaults. Native dispatch
uses the ones in [roles.md](skills/agent-workflow/references/roles.md).

```mermaid
flowchart TD
    U(["You: request or ticket"]) --> C["<b>Coordinator</b> · your session<br/>reads the brief and repo rules, triages"]

    C -->|"N3 · sensitive, open design<br/>or several tasks"| P["<b>planner</b><br/>Claude Opus 5.6, high · read-only"]
    P --> A{"You approve<br/>the plan"}
    A --> I
    C -->|"N1 · N2"| I["<b>Implementer</b> · Codex<br/>gpt-6.3-astra<br/>simple: medium<br/>standard: high<br/>sensitive: xhigh"]

    C -->|"N0 · edited inline"| D
    I --> D["<b>Coordinator</b> opens or updates the draft PR"]
    D -->|"N2 · N3"| R["<b>reviewer</b><br/>Claude Opus 5.6, xhigh · fresh context, read-only"]
    D -->|"N0 · N1"| V
    R --> V["<b>Coordinator</b> verifies SHA, diff and evidence<br/>and marks ready when checks and review allow"]
    V -.->|"N0 · coordinator fixes CI failures inline"| D
    V -.->|"N1–N3 · findings or CI failures<br/>same implementer, max 2 repair rounds"| I
    V -.->|"still open after 2 rounds"| E(["Escalated to you"])
    V -->|"all required checks pass"| PR(["Ready PR · you merge"])

    classDef you fill:#fef3c7,stroke:#b45309,color:#1f2937
    classDef coord fill:#e0e7ff,stroke:#4338ca,color:#1f2937
    classDef claude fill:#fde2d4,stroke:#c2410c,color:#1f2937
    classDef codex fill:#d1fae5,stroke:#047857,color:#1f2937
    class U,A,E,PR you
    class C,D,V coord
    class P,R claude
    class I codex
```

Amber: you · indigo: coordinator · orange: Claude roles · green: Codex roles.
Triage picks the implementer: simple for N1, standard for N2–N3, sensitive for N3
work in sensitive areas (auth, data, migrations, security, deployment).
Only one implementer writes per worktree. Roles never publish, merge or change the tracker.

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

## Parallel work

For separate requests, the coordinator asks you to open a second session.
Otherwise it handles them serially. For one request with several independent
parts (N3), one coordinator gives each [part](skills/agent-workflow/references/parallel.md)
its own [brief](skills/agent-workflow/references/briefs.md), implementer, worktree,
branch and PR. You merge one PR at a time.

## Quick start

Follow [INSTALL.md](../../INSTALL.md) to set up the packages, dependencies,
permissions and precedence from a terminal, and check the environment with one command.
Then, in any project, ask “use the Agent Workflow methodology” or invoke
`$agent-workflow`. Installation and restoration details follow below.

## Side tasks

Run `/side-task <request>` in Claude Code or `$side-task <request>` in Codex to
move a request to its own session. In plain mode, the
[command](skills/side-task/SKILL.md) opens a new Herdr tab with a compact private
handoff, then returns to the current task.
Without arguments, it uses the user's most recent request that is not the current task.
Without Herdr, it writes the handoff and provides a command for a new terminal.
Role workers never spin off; requests without the command follow normal behaviour.
In a fresh tab, run `/side-task from <tab> <request>` (Claude Code) or
`$side-task from <tab> <request>` (Codex) to resolve it there using read-only
context from the named tab, without contacting the busy session.

## Local installation

Requires Bash and Python 3.9+, available on macOS/Linux. For Herdr, Core 0.1.22
(`hc`) and Desktop (`herdr-app`); Claude Code/Codex must support the models and flags
listed in [roles.md](skills/agent-workflow/references/roles.md).
From a stable checkout, run:

```sh
bash packages/agent-workflow/install.sh                 # dry-run
bash packages/agent-workflow/install.sh --yes           # apply
bash packages/agent-workflow/install.sh --only codex    # preview Codex only
bash packages/agent-workflow/install.sh --yes --only hc
bash packages/agent-workflow/install.sh --uninstall  # dry-run
bash packages/agent-workflow/install.sh --yes --uninstall
```

`--only claude|codex|hc` limits installation and removal. Without `--yes` it creates
or changes no files. With `--yes` it creates these symlinks:

- Claude: `~/.claude/skills/{agent-workflow,side-task}` and five `~/.claude/agents/*.md`.
- Codex: `~/.codex/skills/{agent-workflow,side-task}` and five TOMLs in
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

Optional client context lives in `~/.config/agent-workflow/context/<repo>.md`, named
after the GitHub repository. The skill reads it before interpreting functional
requirements, tickets or client feedback, so code sessions draw on what the client
actually said. Point it at a source the agent can read, such as a locally synced
Drive folder, and keep it short:

```markdown
# Client context for <repo>

Source: `<absolute path to the client folder>`

- When: ambiguous tickets, client feedback, docs and code disagreeing. Not for
  purely technical work.
- How, cheapest first: project summary → open items and decisions (search, don't
  read whole) → per-source summaries → raw sources only for exact wording.
- Precedence: the repo's docs stay canonical; report contradictions with both sources.
- Boundaries: read-only from code sessions; never copy client content into code,
  fixtures, commits, PRs, trackers or logs.
```

Grant the agent access to that folder too: `permissions.additionalDirectories` in
`~/.claude/settings.json`; Codex already reads outside the workspace and needs
`sandbox_workspace_write.writable_roots` only to write there.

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
bash packages/agent-workflow/tests/check-roles.sh
bash packages/agent-workflow/tests/test-install.sh
```

Installer tests use only a temporary HOME. The role check
verifies parity, Herdr models and flags, and generic privacy in this package
(including the [unattended contract](skills/agent-workflow/references/unattended.md))
and in the root AGENTS.md / CLAUDE.md, INSTALL.md and setup checker. If
`~/.config/agent-workflow/private-terms.txt` exists, it adds its terms (one string per
line, comments with `#`) to the local scan without printing them. It does not create that file.
The [triage test](tests/triage-cases.md) is a written walkthrough, not a trial
with independent agents or a live Herdr Desktop test.
