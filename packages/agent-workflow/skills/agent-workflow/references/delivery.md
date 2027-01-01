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

At each step, run only targeted tests for the changed behaviour and a fast
typecheck (incremental `tsc`, editor/LSP diagnostics or the affected project)
without the heavy lock. Keep TDD red/green per step where required.
After changing a shared interface or contract, typecheck consumers immediately
so errors identify affected call sites.

At the end of each round, before review, the implementer runs the repo's final
gate once under the [heavy lock](parallel.md#share-machine-capacity). Include
the full typecheck, lint, build and full suite as required by the repo. In repair
rounds, rerun only checks affected by the fix, then the final gate once.

If CI covers the entire gate, the implementer may skip the local gate and
report it as “delegated to CI” instead of omitted. The coordinator pushes the branch
and opens or updates the draft PR. Review can proceed while CI runs. Keep the
PR in draft until CI passes on the final SHA.

Visual changes are verified with a screenshot, never with tests alone. When
placement or design is not explicit, show a screenshot or mockup and get the
user's confirmation before tests and review. Do not claim a visual change is
done without a screenshot.

Run checks once per SHA across roles. The reviewer reads the diff and evidence
and never reruns full suites. A targeted check may confirm a suspected finding.
The coordinator runs `git rev-parse HEAD`, inspects `git diff <base> HEAD` and
`git status --short`, and cross-checks the evidence and reviewed SHA against HEAD.
The coordinator reruns a check only if its evidence is missing, stale or for
a different SHA. A terminal's "done" status does not prove criteria. Review
before repairs does not cover the corrected SHA. Keep the PR in draft with
open checks or findings. Beyond that PR, do not publish without applicable
authorisation.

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
If several candidates are reasonable, ask before opening the PR. With required
checks pending or open findings, the PR is a draft and lists them. In the
delivery, the coordinator gives the PR URL (or the SHA of the direct commit).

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
