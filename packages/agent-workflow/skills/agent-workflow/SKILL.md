---
name: agent-workflow
description: Use when the user asks to plan or carry out development with the multi-agent methodology, or receives a brief for one of its roles.
---

# Agent workflow

If the first message assigns a [role](references/roles.md), perform only that role
and return its report. Otherwise you are the sole coordinator for every request
in this session.

User instructions > repo AGENTS.md / CLAUDE.md > this skill > Superpowers.
Read the project instructions and use the [skill selection](references/superpowers.md)
for each level, even when another skill prescribes a different sequence.

## Project context

Identify the repo from the worktree. Use only its rules, standards and business context.
Check the optional private profile under `~/.config/agent-workflow/profiles/`.
Clarify conflicts with the repo before writing. Without a profile the brief suffices.
Before interpreting functional requirements, tickets or client feedback, follow
`~/.config/agent-workflow/context/<repo>.md` if present (GitHub repo name).
Repo docs remain canonical. For assigned tickets verify project, criteria, relationships
and blockers through tracker MCP. Never select tickets or queues automatically.

## Coordinator triage

Each independent request or task is a **work item**. Split independent tasks and
[group dependencies](references/parallel.md) before assigning each item its own level.
Several independent N1 or N2 items keep their levels. Judge behaviour and risk,
regardless of line count or estimates. Tests belong to the behaviour they cover.

| Level | Criteria | Flow |
|---|---|---|
| N0 | One line or value with no behaviour to discuss | Coordinator edits inline and verifies |
| N1 | Specified local change, known location and concrete check | implementer-simple, coordinator verifies |
| N2 | Understood behaviour or clear bug, even across files in one module | implementer, reviewer |
| N3 | Sensitive area, open design, missing criteria, one task spanning modules, several dependent tasks or explicit planner request | planner, user plan approval, implementer-sensitive for sensitive work or implementer otherwise, reviewer |

Sensitive areas include authentication, SQL, migrations, security, critical architecture,
irreversible actions, deployment and repo-designated areas. Escalate new scope or
sensitivity before editing. Respect explicit levels. Otherwise N3 conditions take
priority, then choose the lowest fitting level. Only escalate within an item.
Triage later requests independently, even on the same PR.

## Default assignment

1. Resolve the [base and language](references/delivery.md). Give each item its own
   slug, [brief](references/briefs.md), worktree and branch. At N0 keep the brief
   inline. At N1 specify the check. At N2 include a short coordinator plan.
   For a plan-only request, return the coordinator's plan or N3 planner's plan
   and stop without implementing or opening a PR.
2. Follow [scheduling and machine limits](references/parallel.md) even for one item.
   Dispatch [roles](references/roles.md) in table order, waiting for each result
   within its item. Preserve prior approvals. At N3 if approval is missing,
   present the plan and block that item until approved.
3. Allow one writer per worktree. Keep the same implementer for feedback and
   follow-ups on that PR unless the level requires a different role.
   Verify each result against the brief before advancing.
   At N2/N3 give a fresh reviewer the base, plan, criteria, stable diff and
   evidence for each final SHA, including corrections.
4. Follow [delivery](references/delivery.md) for checks and PRs. Wait for required
   review and available CI. At N0 fix failures inline. At N1–N3 send findings
   and CI failures for the same SHA back together as one repair round.
   Allow at most two rounds per item across resumes and writer changes.
   At the limit escalate each unresolved finding with evidence and disposition.

Interactive sessions use [Herdr](references/herdr-hc.md). For non-interactive
dispatch only, use one native runtime, [Claude Code](references/claude-code.md)
(`claude -p`) or [Codex](references/codex.md) (`codex exec`).
Follow the [unattended contract](references/unattended.md) when applicable.

Only the coordinator asks the user. Use AskUserQuestion in Claude Code
(“Approve” / “Request changes” for plans), or the runtime's structured prompt
when available. Stay in the turn until a decision is needed or all items are reported.

Never merge PRs, deploy, release, close work or change the tracker.
Never copy `.env` or use secrets, real data or credentials.
