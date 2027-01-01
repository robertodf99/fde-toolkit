# Parallel work

For separate requests, ask the user to open a second coordinator session.
Otherwise handle them serially. Coordinators never create other coordinators.

One request with several independent parts is [N3](../SKILL.md#coordinator-triage).
Keep one coordinator and all required roles and approvals. Assign one implementer
per part, using `implementer-sensitive` for sensitive parts.

## Check independence

Run parts in parallel only when all four conditions hold.

- They edit disjoint files.
- They share no migration or schema change.
- No design decision is open.
- Every shared contract has already been merged.

If in doubt, run the parts serially. Do a shared migration first and reassess
the remaining parts once the user merges it.

## Assign and launch

Give each part its own worktree, branch, PR, fresh reviewer and two repair
rounds at most. Only one implementer writes in each worktree. Use `<slug>-<part>`
as the slug and work label. Keep the full name including the role within 32 characters.

Worktrees share ports, databases, logins and migration history. Assign these
resources in each [brief](briefs.md) to prevent collisions. If parts share a
database, only one may run migrations on it.

Launch with the [Herdr commands](herdr-hc.md#launching) and confirm each turn
started. Run `hc wait --children any`, handle whichever child stops first and
repeat. It returns the parent's unseen news first, otherwise the next child
to stop. A message to the coordinator also ends the wait (reason `message`).
A timeout (180 seconds by default) is a checkpoint. Check progress with `hc get`
and `hc read` and resume waiting if work continues. `--children` only covers
children, so use `hc wait <id>` for each fallback tab.

When no child is working and progress depends on user merges or a slot held by
another coordinator, stop waiting. Report open PRs and use the structured prompt
to ask the user to merge the next PR or specify when to resume.

## Share machine capacity

Start with 3 implementers and 1 heavy check at a time across the whole machine.
Count only working implementers. Idle sessions kept for feedback take no slots.
Tune these limits to available memory. Queue full typechecks, builds, full test
suites and end-to-end tests under the same lock. Never skip a required check to save resources.

First run `mkdir -p "$HOME/.local/share/agent-workflow"`. Lock only the outermost
command because nested locks can deadlock. For compound commands, replace
`<command>` with `sh -c 'a && b'` so the lock covers both steps.

- macOS — `lockf -k "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
- Linux — `flock -o "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
  so a lingering child cannot hold the lock.

## Finish first

While 3 PRs from this request await the user, hold off starting another part.
The user merges one PR at a time. After each merge, the next part's existing
implementer updates the branch and regenerates any migration last to avoid numbering
conflicts, then reruns the checks. This routine update does not count as a repair round.
If the diff changed, the coordinator requests a fresh review before the next merge.

After a part merges, retire its implementer before removing its worktree.
Remove only worktrees you created for this request, and only when clean
with no unpushed commits.
