# Parallel work

Run work items together unless they edit the same files or share a migration, schema or contract change.
For overlap or doubt, work in order without asking. Within one request group dependent tasks into
one item with one implementer, worktree and PR. When sequencing separate requests, branch the second
from the first and target the first branch with a stacked PR. Never wait for a user merge to continue.

Launch ready items before asking for N3 approval or an answer. Only the affected item waits.
Never ask about sessions, parallelism, order or slots. Give one status line, e.g. “2 running, 1 queued”.
On a new request [triage](../SKILL.md#coordinator-triage) and add it, then resume [waiting](herdr-hc.md#waiting).

## Share machine capacity

Across the machine allow at most 3 working implementers and 1 heavy check at a time.
Idle implementers release slots and need one to resume. Start queued work as slots free, regardless of open PRs.
If another coordinator holds the slots, wait on its terminal with `hc wait <id>`.
Assign ports, databases and logins per item in [briefs](briefs.md). Only one writer migrates a shared database.

Run `mkdir -p "$HOME/.local/share/agent-workflow"` first. Lock only the outermost command
for full typechecks, builds, suites and E2E, including mid-step. Wrap compound commands in `sh -c 'a && b'`.

- macOS — `lockf -k "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
- Linux — `flock -o "$HOME/.local/share/agent-workflow/heavy.lock" <command>`

Finish with one summary listing PRs and merge order. After a merge, the same implementer resolves
conflicts by merging the updated base into their branch without rebasing or force pushing.
Regenerate migrations last and [verify](delivery.md#minimum-evidence). Get fresh review if the diff changed.
Only fixes for resulting failures cost a round. After an item merges, retire its implementer
before removing its worktree. Remove only worktrees you created, clean and fully pushed.
