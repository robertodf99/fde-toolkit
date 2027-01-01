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

Launch via [Herdr](herdr-hc.md#launching) and confirm each turn started. Run one `hc wait` per
tool call. Never script the loop because messages arrive only when the call ends.
With `hc wait --children any`, handle the parent's unseen news first or the next child to stop.
A message to the coordinator also ends the wait (reason `message`). Fallback tabs are outside
`--children`, so use `hc wait <id>` for each. On timeout (default 180 seconds), check `hc get` and
`hc read` and resume if still working. While other parts run, use `hc send` without `--wait`
for answers and findings once the recipient's turn ends, then return to the loop.

When no role of this request is working and progress depends on user merges or a slot
held by another coordinator, stop waiting. Report open PRs and use the structured
prompt to ask the user to merge the next PR or specify when to resume.

## Share machine capacity

Start with 3 implementers and 1 heavy check at a time across the whole machine.
An idle implementer frees a slot and takes one again when you send them work.
Tune these limits to available memory. Per-step checks should be light enough
to run without the lock. Any full typecheck, build, full suite or E2E run takes
it, normally only in the [final check run](delivery.md#minimum-evidence).
Never skip a required check to save resources.

First run `mkdir -p "$HOME/.local/share/agent-workflow"`. Lock only the outermost
command because nested locks can deadlock. For compound commands, replace
`<command>` with `sh -c 'a && b'` so the lock covers both steps.

- macOS — `lockf -k "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
- Linux — `flock -o "$HOME/.local/share/agent-workflow/heavy.lock" <command>`
  so a lingering child cannot hold the lock.

## Finish first

While 3 PRs from this request await the user, hold off starting another part.
The user merges one PR at a time. After each merge, the next part's existing implementer
merges the updated base into their branch without rebasing or force pushing. They regenerate
any migration last to avoid numbering conflicts, then follow the
[delivery rules](delivery.md#minimum-evidence) for local and CI checks.
The update uses no repair round. Fixes for failures it reveals count as a repair round.
If the diff changed, the coordinator requests a fresh review before the next merge.

After a part merges, retire its implementer before removing its worktree.
Remove only worktrees you created for this request, and only when clean
with no unpushed commits.
