# Writing a brief

The coordinator turns even a rough or dictated request into a brief. Preserve
the user's intent and quote requirements exactly. Ask only about gaps that
would change the result. Writing a brief adds no approval step at N0–N2.

## Template

Skip fields that do not apply.

- **Goal and reason** — What should change and why?
- **Context** — Include decisions, links or screenshots the agent cannot find in the repo.
- **Target** — What measurable result counts as success?
- **Check and evidence** — Give a pass/fail test and specify what to return.
  Pass on the fast and full check commands if the repo lists them in `AGENTS.md`.
  Give implementers the exact platform [lock command](parallel.md#share-machine-capacity)
  for heavy checks. State whether CI covers every full check on PRs, including drafts.
  For [N0, visual or copy changes](delivery.md#minimum-evidence), leave full checks
  to CI even if it skips drafts and run uncovered checks once locally.
  For other changes, delegate only with full draft coverage. Otherwise run locally.
- **Scope** — Separate required work from optional improvements.
- **Ownership** — Name the worktree, branch, files and [shared resources](parallel.md) assigned to this part.
- **Limits** — State exclusions, constraints and when to escalate.
- **Delivery** — Specify the [report format](delivery.md#minimum-evidence) and where to leave it.

Read it as someone joining with no prior context. Could they start from the
brief alone? Include any missing decisions or instructions before dispatch.

## Example

**Before** — “Optimise the list.”

**After** — “Optimise the list.” With 1,000 synthetic rows, opening the list
should fetch only the first 25. Run the pagination test and return the request
count and row count. Pass if one request returns 25 rows.

## Keep rules useful

Use calm wording and explain why each rule matters. Avoid shouting or threats.
Enforce rules that have no exceptions with a hook, lint rule, type or CI check.

The second time the same correction comes up, propose a lint rule, type, test
or CI check. Use documentation as a last resort. Keep the proposal separate
from unrelated work.

Sources — [Swarms](https://www.paradigm.xyz/writing/swarms), [Claude Code best practices](https://code.claude.com/docs/en/best-practices) and [pstack](https://github.com/cursor/plugins/tree/main/pstack).
