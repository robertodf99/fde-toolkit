# Validation, delivery and private state

## Deliverable language

Commits, PRs, tickets, plans, reviews, code comments and role reports use the project
language from repo AGENTS.md / CLAUDE.md → optional `language` field (`es|en`) in the private
profile → predominant language of existing commits and docs → Spanish.
The coordinator states it in the brief. Roles apply this order if absent.

## Minimum evidence

Report base, HEAD, files, observed behaviour per criterion and invariant, risks,
blockers and rounds used. For each check give command, result and SHA or explain
omission, CI delegation and impact. Mark each finding fixed, rebutted with evidence
or pending and escalated. Types, lint and builds alone cannot demonstrate behaviour.

- Each step, run targeted tests and a fast typecheck. Typecheck consumers immediately
  after shared contract changes. Use the [heavy check lock](parallel.md#share-machine-capacity).
  During repairs repeat affected checks only until handoff.
- Follow project browser setup. Show a screenshot for visual changes. If placement
  or design is unspecified, get user confirmation on a screenshot or mockup before tests and review.
- Commit before handoff. On a clean worktree run required full checks (typecheck,
  lint, build, suite) once per SHA across roles. For PRs delegate checks CI will run
  given base, paths and draft status. Run the rest locally. For N0, visual or copy
  PRs run only covering checks and required pre-merge checks CI misses.
  Report full checks left to CI as omitted locally and delegated to CI.
  A new commit needs evidence for the new SHA. Delegation counts only when CI
  passes on that SHA.
- Reviewers may confirm suspected findings with light targeted checks only.
  The coordinator checks `git rev-parse HEAD`, `git diff <base> HEAD` and
  `git status --short` against criteria, reviewed SHA and evidence. Repeat local
  checks only for missing, stale or mismatched results.
- Retry flaky or infrastructure failures without spending a round. Diagnose the
  second identical failure. Include repo or diff causes in [repairs](../SKILL.md#default-assignment).
  Report external causes as blockers with the pending check, without charging a round.

## Delivery PR

Resolve the base before creating worktrees. Follow user, repo and profile conventions,
including [stacking](parallel.md) for dependent requests. Otherwise choose the applicable
feature branch, then development, then main or production. Clarify ambiguous bases.
Default branches use `<type>/<short-description>` with any ticket after the prefix.
Use feat, fix, chore, docs, refactor or test in place of agent prefixes.

Every implementation, including N0, ends with an open PR unless the user explicitly
requests a direct commit. The coordinator pushes and opens or updates a draft per item,
lists pending checks and findings, and runs review alongside CI. Mark ready once
findings are resolved and review and checks pass. If drafts skip checks, mark ready
after local checks, review and available CI pass, then wait for the remaining checks.
Report PR URLs. Claim success only after all required checks pass on the final SHA.

For direct commits run all required checks locally and finish required review before
pushing to the named branch. Confirm any subsequent CI and report failures and SHA.
Further publication needs authorisation.

## Private state

Use profile state or `~/.local/share/agent-workflow/interactive/<repo>/<work>/`
with unique identifiers. Record plan, approvals, base, SHAs, IDs, requested and
confirmed models separately, reports, checks, rounds and pending items.
Exclude personal data and secrets. Keep profiles and runners under
`~/.config/agent-workflow` and personal instructions outside the shared repo.
For missing approvals return a reviewable artifact and blocked status.
Resuming grants no approval.
