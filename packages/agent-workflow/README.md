# Agent Workflow

Agent Workflow is a common way of working with agents in Claude Code and Codex,
orchestrated through Herdr Core and proposed as a shared standard.
This package's shared source is the
[`agent-workflow` skill](skills/agent-workflow/SKILL.md), written in English;
the five roles keep the same body in all three formats.

## How it works

One coordinator handles every request in your session. It splits independent
tasks into work items and chooses the level and roles for each. The diagram
shows the default PR flow for one item with Herdr. See [roles.md](skills/agent-workflow/references/roles.md)
for native models.

```mermaid
flowchart TD
    U(["Your requests and tickets"]) --> C["<b>Coordinator</b> · your session<br/>groups dependent tasks and splits independent work"]
    C --> T{"Triage each work item"}

    T -->|"N3 · plan required"| P["<b>planner</b><br/>Claude Opus 5.6, high · read-only"]
    P --> A{"You approve<br/>the plan"}
    A -->|"Approved"| I
    A -->|"Changes requested"| P
    T -->|"N1 · N2"| I["<b>Implementer</b> · Codex<br/>gpt-6.3-astra<br/>simple: medium<br/>standard: high<br/>sensitive: xhigh"]

    T -->|"N0 · edited inline"| D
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
    class C,T,D,V coord
    class P,R claude
    class I codex
```

Amber marks your decisions, indigo the coordinator, orange Claude and green Codex.
Each worktree has one writer. Roles never publish, merge or change the tracker.

| Level | When it applies | Who works on it |
|---|---|---|
| N0 | One line or value with no behaviour to discuss | Coordinator inline |
| N1 | Known local change with a concrete check | Simple implementer, coordinator verifies |
| N2 | Understood behaviour or clear bug | Implementer and fresh reviewer |
| N3 | Sensitive area, open design, missing criteria, one task across modules, dependent tasks or explicit planner request | Planner, your approval, standard or sensitive implementer and fresh reviewer |

Install Superpowers via [INSTALL.md, step 2](../../INSTALL.md).
[Triage](skills/agent-workflow/SKILL.md#coordinator-triage) determines
[which practices apply](skills/agent-workflow/references/superpowers.md).

## Parallel work

Send new requests in the same session, even while work is running. The coordinator
[schedules work](skills/agent-workflow/references/parallel.md) automatically and
reports progress in one line, such as “2 running, 1 queued”. Two independent
bug fixes can both stay N2, each with its own branch, worktree, PR and review.
A pending decision on one item leaves the others free to proceed.

Dependent tasks in one request share an implementer and PR. When separate requests
overlap, the second PR targets the first branch so work continues before you merge.
You get one summary with PR links and merge order.

## Quick start

Follow [INSTALL.md](../../INSTALL.md) to set up the packages, dependencies,
permissions and precedence from a terminal, and check the environment with one command.
Then, in any project, ask “use the Agent Workflow methodology” or invoke
`$agent-workflow`. Installation and restoration details follow below.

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

- Claude: `~/.claude/skills/agent-workflow` and five `~/.claude/agents/*.md`.
- Codex: `~/.codex/skills/agent-workflow` and five TOMLs in
  `~/.config/agent-workflow/.codex/agents/` (does not change global config).
- Herdr: five `~/.config/herdr-core/templates/aw-*.md`.

Originals stay in `~/.local/share/agent-workflow/backups/`; the main manifest
is at `~/.local/share/agent-workflow/install-manifest.json`.
Repeating installation is idempotent. Upgrades remove owned links for retired
skills and restore their originals. Uninstall also restores originals.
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
verifies parity, models, Herdr flags, relative Markdown links and anchors, and privacy in this package
(including the [unattended contract](skills/agent-workflow/references/unattended.md))
and in the root AGENTS.md / CLAUDE.md, INSTALL.md and setup checker. If
`~/.config/agent-workflow/private-terms.txt` exists, it adds its terms (one string per
line, comments with `#`) to the local scan without printing them. It does not create that file.
The [triage test](tests/triage-cases.md) is a written walkthrough, not a trial
with independent agents or a live Herdr Desktop test.
