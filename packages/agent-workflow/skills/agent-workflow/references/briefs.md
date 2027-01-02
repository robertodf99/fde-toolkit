# Writing a brief

Make the brief self-contained. Quote requirements exactly, including dictated requests.
Clarify only gaps that change the outcome. A brief adds no approval gate.

- Give the goal, reason, measurable criteria, exclusions and escalation limits.
- Include role, project instructions, [language](delivery.md#deliverable-language),
  context unavailable in the repo, decisions, interfaces and approved plan.
- Specify slug, absolute worktree, branch, base, writable files and
  [shared resources](parallel.md#share-machine-capacity).
- Give pass/fail tests, repo fast and full commands, CI coverage for draft and ready PRs,
  and local checks per [delivery](delivery.md#minimum-evidence). Give only implementers
  the exact platform [lock command](parallel.md#share-machine-capacity).
- Specify PR or direct commit, evidence and report format. Include a private report
  path only when authorised.

For example, “Optimise the list” becomes a check with 1,000 synthetic rows.
Open the list and report requests and rows returned. Pass if one request returns the first 25 rows.

On a repeated correction propose a separate lint rule, type, test or CI check.
Prefer automatic enforcement for unconditional rules.
