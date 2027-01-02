# Roles and contracts

[Dispatch](../SKILL.md#default-assignment) authorises these models and efforts.
Check runtime catalogue and schema. Report missing capabilities as blockers.
Never change global configuration to force support or substitute inline review.

| Role | Effort | Herdr CLI |
|---|---|---|
| planner | high | Claude |
| implementer-simple | medium | Codex |
| implementer | high | Codex |
| implementer-sensitive | xhigh | Codex |
| reviewer | xhigh | Claude |

Claude uses `claude-opus-5-6` and Codex uses `gpt-6.3-astra`, including native
dispatch where one runtime serves all roles. Codex TOML names replace hyphens
with underscores.

## Contracts

Workers follow only their assignment. Never create agents, invoke process skills
that dispatch or ask questions, publish, merge PRs or change the tracker.
Return doubts and blockers to the coordinator. Use the Herdr
[question relay](herdr-hc.md#question-relay) for decisions.

- Planner, fresh and read-only — current behaviour, reproduction, level and reasons,
  criteria, exclusions, affected areas, steps, validation and blockers.
- Implementers — edit only the assigned worktree, apply feedback and return
  [evidence](delivery.md#minimum-evidence). Include invariants for sensitive work.
  The simple role stops and returns ambiguity or new risks for reclassification.
- Reviewer, read-only — reviewed SHA, reasoned verdict, findings by priority,
  file/line, consequence and reproduction or reasoning. State unproven criteria
  and limitations. Apply only binding repo standards.

## Permissions

Native Claude disables planner and reviewer edits. Bash and MCP still rely on
the read-only contract. Native Codex TOMLs supply instructions without per-agent
isolation. Permissions never expand scope.

Herdr implementers require `--sandbox danger-full-access` for Git writes,
`--no-daemon` and `-c approval_policy="never"` to avoid invisible approvals.
Herdr planner and reviewer use `--permission-mode dontAsk` outside plan mode.
Allow `Bash,Read,Grep,Glob,WebFetch,WebSearch` and deny
`Edit,Write,NotebookEdit,Agent,Skill,AskUserQuestion,ExitPlanMode,Workflow,Artifact,SendMessage`.
Bash remains unrestricted.
