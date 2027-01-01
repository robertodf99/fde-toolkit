# Written triage test

All cases use verification-before-completion. Repo skills can
replace equivalent practices. No agents were launched for this test.

## Parallel work

- Two independent N2 requests arrive together. Ask the user to open a second
  coordinator session or handle the requests serially. Each request keeps
  its own implementer and fresh reviewer.
- One request has two independent tasks with disjoint files, no shared schema
  change or migration, settled design and merged contracts. Keep N3 for multiple
  tasks. After planning and approval, one coordinator launches two implementers,
  each with a separate worktree, branch, PR, fresh reviewer and two-round limit.
- Both tasks need the same migration. Keep N3 and assign the shared migration
  to `implementer-sensitive` first. Once the user merges it, check independence
  again. Run the remaining parts in parallel only if they now qualify.
- A fourth part is ready while three implementers are active across the machine.
  Wait for a slot. Even with a free slot, defer it while three PRs from this
  request await the user.

## Levels

| Assignment and explicit conditions | Level and literal reason | Roles | Additional skills | Expected evidence |
|---|---|---|---|---|
| Change a button's color, exact value and known location, one token | N0: one value with no behavior to discuss | Coordinator inline | None | Diff and visual color check |
| Fix a typo, one word in static text | N0: one line with no behavior to discuss | Coordinator inline | None | Corrected text and diff |
| Add an endpoint with tests, existing contract and module, no auth/SQL or open design | N2: understood behavior; its tests are part of one task | Implementer + fresh reviewer | test-driven-development | Test fails before, passes after, endpoint response and reviewed SHA |
| Bug with a clear symptom in three files for the same behavior, no sensitive area | N2: several files do not imply several modules/tasks | Implementer + fresh reviewer | systematic-debugging, test-driven-development | Prior reproduction and regression test on verified cause |
| UI tweak requested after an N3 change in the same PR: move a selector to the header, no logic change | N1: each request is triaged on its own; the earlier N3 does not carry over | The same implementer session if alive, otherwise implementer-simple; no reviewer | None | Screenshot confirmed by the user, diff and only the checks that cover the change. Leave full checks to CI and report them as omitted locally. |
| Move a block or change a text in the UI, exact location given | N0: one small tweak with no behavior to discuss | Coordinator inline | None | Screenshot and diff |
| Database migration with already approved design and one task | N3: migrations are sensitive | Planner + implementer-sensitive + fresh reviewer | test-driven-development for the behavior change | Invariants and migration test on synthetic data; no production |
| Feature with ambiguous requirements that breaks down into several tasks | N3: missing criteria and open design | Planner + implementer + fresh reviewer | brainstorming, writing-plans, test-driven-development | Reviewable design and plan, approval before writing, tests per criterion |

## Side-task cases

- Plain [command](../skills/side-task/SKILL.md) invoked → always spin off; arguments are the request, or use the latest non-current-task request when omitted.
- `from <tab> <request>` in a fresh tab → resolve ID or exact `where` among non-role terminals, ask on zero/many matches, read mapped Claude/Codex transcripts read-only (tail first), answer here without messaging/modifying the busy session or creating a tab/handoff; mapping failure → ask for pasted context or plain command in the busy session.
- Role worker → never spin off; record the request in the role report.
- Command not invoked → normal behaviour.
