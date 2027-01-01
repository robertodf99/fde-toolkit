# Validation, delivery and private state

Use the authorised worktree and repo base. If one must be created, confirm the
base from the project's instructions, not another profile. Avoid collisions with
parallel work. Only the assigned implementer writes in each worktree. Do not copy
.env, secrets, credentials or real data. Any scope expansion goes back to the coordinator.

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

In repair rounds, repeat only checks affected by the fix before the final
check run. Commit first, then run the repo's full checks (full typecheck,
lint, build and full suite as required) on a clean worktree. Report that SHA
before handing back. If you commit again, rerun them.

Leave to CI the full checks it runs on the PR, whether in draft or once
marked ready. Report them as “delegated to CI”. Run only the rest once locally.

For N0, visual or copy changes, run only the covering checks locally and leave
the full checks to CI. If there is no CI or it misses a check the repo requires
before merge, run that check once locally. Report checks left to CI as omitted locally.

The coordinator opens or updates the draft PR so review and CI can run together.
At any level, if required CI skips drafts, the coordinator marks the PR ready
once local checks and any required review pass, then waits for CI.

Wait for review and any CI that can run, then return findings and CI failures
for the same SHA together to the same implementer as one repair round. Retry
flaky or infrastructure failures without using a round. If a check fails the
same way twice, treat it as a real failure. At N2/N3 the fix gets a fresh review.

Visual changes are verified with a screenshot, never with tests alone. When
placement or design is not explicit, show a screenshot or mockup and get the
user's confirmation before tests and review. Do not claim a visual change is
done without a screenshot.

Run checks once per SHA across roles. The reviewer reads the diff and evidence
and never reruns full suites. A targeted check may confirm a suspected finding.
The coordinator runs `git rev-parse HEAD`, inspects `git diff <base> HEAD` and
`git status --short`, and cross-checks the evidence and reviewed SHA against HEAD.
For checks left to CI, the coordinator waits for CI on the current SHA.
The coordinator reruns only required local checks whose evidence is missing,
stale or for another SHA. A terminal's "done" status does not prove criteria.
Review before repairs does not cover the corrected SHA. Beyond the delivery PR,
do not publish without applicable authorisation.

## Delivery PR

Every assignment that implements changes ends with an open PR, at every level
including N0 inline edits. A session is forgotten once its tab closes, and the
work done in it with it: the PR is the durable record, so the work never stays
only in the worktree or in the terminal session. This rule authorises the
coordinator to push the work branch and open the PR. It is replaced by a direct
commit with push only when the user asks for one, to the branch they name.
A planning-only assignment does not open a PR.

Name the work branch `<type>/<short-description>` after the task: `feat/` for
features, `fix/` for fixes, `chore/` for maintenance or recurring tasks, and
`docs/`, `refactor/` or `test/` when they fit better. If there is a ticket, put
it after the prefix (`feat/<ticket>-description`). This prefix replaces the
agent's (`claude/`, `codex/`); authorship is already in commits and the PR. The
repo's convention, if any, prevails.

The base is the least productive branch that applies, given the work in progress
and how the repo is set up:

1. The feature branch, if the user works with one branch per feature that is
   later integrated into development.
2. The development branch (`dev`, `develop`…), if they work directly against it.
3. `main` (or the production branch), if there is no development branch.

Instructions from the user, the repo or the profile set the base and prevail.
If several candidates are reasonable, ask before opening the PR. List pending
checks and findings. Keep the PR in draft until findings are resolved and
required checks pass, except to start required CI that skips drafts.
Wait for all required checks on the final SHA before claiming success.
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
