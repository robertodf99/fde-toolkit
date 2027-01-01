# Parallel work

Use a separate coordinator session for each request. For one request with
independent parts, keep one coordinator and assign one implementer per part.
This changes only coordination. Keep the [triage level, roles and approvals](../SKILL.md#coordinator-triage).
Sensitive work still follows N3.

## Check independence

Run parts in parallel only when all four conditions hold.

- They edit disjoint files.
- They share no migration or schema change.
- No design decision is open.
- Every shared contract has already been merged.

If in doubt, run the parts serially.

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

## Share machine capacity

Start with 3 implementers and 1 heavy check at a time across the whole machine.
Tune these limits to available memory. Queue full typechecks, builds, full test
suites and end-to-end tests under the same lock. Never skip a check to save resources.

First run `mkdir -p "$HOME/.local/share/agent-workflow"`. Lock only the outermost
command because nested locks can deadlock.

- macOS — `lockf -k "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
- Linux — `flock "$HOME/.local/share/agent-workflow/heavy.lock" <command>`

## Finish first

While 3 PRs from this request await the user, hold off starting another part.
The user merges one PR at a time. After each merge, update the next branch.
Generate migrations last on the updated branch to avoid numbering conflicts.
Rerun its checks and repeat review if the diff changed.

After a merge, remove only your own worktree, and only if it is clean and
has no unpushed commits. Leave everyone else's worktrees alone.
