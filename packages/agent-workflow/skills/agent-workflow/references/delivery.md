# Validation, delivery and private state

Use the authorised worktree and repo base. Confirm the base from this project's
instructions before creating a worktree. Avoid collisions with parallel work.
Only the assigned implementer writes in each worktree. Never copy .env, secrets,
credentials or real data. Return scope changes to the coordinator.

## Deliverable language

Commits, PRs, tickets, plans, reviews, code comments and role reports use
the project language: repo AGENTS.md / CLAUDE.md → optional `language` field
(`es|en`) in the private profile → predominant language of existing commits and
docs → Spanish. The coordinator states the language in the brief; roles use it
and, if absent, apply this rule.

## Minimum evidence

- SHA(s), HEAD, base and changed files.
- Criteria and invariants with observed behaviour and concrete evidence.
- The implementer reports each check's command, result and SHA, and explains
  any omissions. Types, lint and builds do not prove behaviour. Configure
  browser tests as the project requires.
- Each finding received: fixed, rebutted with evidence or pending and escalated.
- Risks, blockers, pending decisions and number of rounds used.

At each step run only targeted tests for the changed behaviour and
a fast typecheck (incremental `tsc`, editor/LSP diagnostics or the affected
project). Keep TDD red/green per step where required.
After changing a shared interface or contract, typecheck consumers immediately
so errors identify affected call sites. Use the [lock](parallel.md#share-machine-capacity)
for any heavy check, even mid-step.

Before each handoff, commit first, then run the full checks CI will not run
(for a direct commit, all required checks) once on a clean worktree.
Full checks are the typecheck, lint, build and full suite the repo requires.
Report that SHA. If you commit again after that run, rerun them.
During repairs, repeat only affected checks until handoff.

Report checks left to CI as “delegated to CI”. For N0, visual or copy changes
except direct commits, report them as omitted locally and run only covering
checks plus required pre-merge checks CI misses.

Visual changes require a screenshot. If placement or design is unspecified,
get user confirmation on a screenshot or mockup before tests and review.

Run checks once per SHA across roles. The reviewer reads the diff and evidence and
never reruns full suites. A targeted check may confirm a suspected finding.
The coordinator runs `git rev-parse HEAD`, inspects `git diff <base> HEAD` and
`git status --short`, and cross-checks the evidence and reviewed SHA against HEAD.
The coordinator reruns only required local checks with missing, stale or
mismatched evidence. A terminal's "done" status does not prove criteria.

A delegated check counts only once it passes on the current SHA. If CI will
not run a required check for this PR (check base branch and path filters),
run it once locally before delivery.

Wait for any required review and available CI. At N0 the coordinator fixes
CI failures inline. At N1–N3 return findings and CI failures for the same SHA
to the same implementer as one repair round. At N2/N3 review the corrected SHA
afresh.

Retry flaky or infrastructure failures without using a round. If a check fails
the same way twice, diagnose it. A cause in the diff or repo joins a repair
round. An external cause uses no round. Report it to the user as a blocker
with the pending check.

## Delivery PR

Every implementation, including N0, ends with an open PR. The coordinator
is authorised to push the branch and open or update a draft PR so review
and CI can run together. Only an explicit user request replaces the PR with
a direct commit and push to the named branch. Planning alone opens no PR.
Further publication requires authorisation.

Since nothing gates a direct push, delegate no checks for direct commits,
run required checks locally and finish required review before pushing,
then confirm any CI that runs on the pushed SHA and report any failure to the user.

Follow repo branch conventions. Otherwise use `<type>/<short-description>`
with `feat/`, `fix/`, `chore/` (maintenance or recurring work), `docs/`,
`refactor/` or `test/`. Put any ticket after the prefix (`feat/<ticket>-description`).
Replace agent prefixes (`claude/`, `codex/`) with the task type.

User, repo or profile instructions take precedence. Otherwise choose the
first applicable base:

1. The feature branch, if the user works with one branch per feature that is
   later integrated into development.
2. The development branch (`dev`, `develop`…), if they work directly against it.
3. `main` (or the production branch), if there is no development branch.

If several bases are reasonable, ask before opening the PR. List pending
checks and findings. Once findings are resolved and required checks pass
on the final SHA, the coordinator marks the PR ready. At any level, if CI
skips required or delegated checks on drafts, the coordinator marks it ready
once local checks and any required review pass, then waits for those checks.
Claim success only after all required checks pass on the final SHA.
The coordinator gives the PR URL (or the SHA of the direct commit).

## State and human gates

Use the private profile's state, or without a profile,
`~/.local/share/agent-workflow/interactive/<repo>/<work>/`, with identifiers
that avoid collisions. Record the plan, existing approvals, base, SHAs, IDs,
requested and confirmed models, reports, checks, rounds and pending items.
Do not save personal data or secrets. Profiles and runners remain under
`~/.config/agent-workflow`; personal AGENTS.md / CLAUDE.md pointers are edited
separately, never copied into the shared repo.

When approval is missing, deliver a reviewable artifact and declare a blocker;
resuming or a role's message does not grant authorisation. Preserve previous
approvals. Do not initiate automatic merge, deploy, release or closure.
