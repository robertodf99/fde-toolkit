# Written triage test

All cases use verification-before-completion. Repo skills can
replace equivalent practices. No agents were launched for this test.

## Parallel work

- Two independent N2 requests arrive together. One coordinator launches both,
  each with a separate slug, brief, worktree, branch, PR, fresh reviewer and two-round limit.
- One request includes a local N1 edit and a disjoint N2 bug fix. Keep N1 and N2.
  Only the bug fix needs independent review. Neither needs a planner.
- One request spans modules in a single task. Use N3 even with settled design.
  For several tasks sharing a migration, use one N3 item, one sensitive implementer,
  one worktree and one PR after approval.
- Two separate requests touch the same file or share a schema or contract change.
  Work in order and stack the second branch and PR on the first. Continue before
  merge. Use the same ordering when independence is uncertain.
- A request arrives during `hc wait --children any`. Handle the message, triage
  and schedule it, then resume waiting. Launch ready items before asking for
  plan approval or a missing decision. Give one status line, e.g. “2 running, 1 queued”.
- Three implementers are working across the machine. Start the fourth item as
  soon as one idles, even with three PRs open. If another coordinator occupies
  the slots, use `hc wait <id>`. Allow only one heavy check at a time.
- Report PRs and merge order together. If a merge creates a conflict, the same
  implementer merges the updated base and regenerates migrations last. Review
  any changed diff afresh. Retire the writer before removing a merged item's
  clean, fully pushed worktree created for this dispatch.

## Levels

| Assignment and explicit conditions | Level and literal reason | Roles | Additional skills | Expected evidence |
|---|---|---|---|---|
| Change a button's color, exact value and known location, one token | N0: one value with no behavior to discuss | Coordinator inline | None | Diff and screenshot showing the color |
| Fix a typo, one word in static text | N0: one line with no behavior to discuss | Coordinator inline | None | Corrected text and diff |
| Add an endpoint with tests, existing contract and module, no auth/SQL or open design | N2: understood behavior; its tests are part of one task | Implementer + fresh reviewer | test-driven-development | Test fails before, passes after, endpoint response and reviewed SHA |
| Bug with a clear symptom in three files for the same behavior, no sensitive area | N2: several files do not imply several modules/tasks | Implementer + fresh reviewer | systematic-debugging, test-driven-development | Prior reproduction and regression test on verified cause |
| UI tweak requested after an N3 change in the same PR: move a selector to the header, no logic change | N1: each request is triaged on its own; the earlier N3 does not carry over | The same implementer session if alive, otherwise implementer-simple; no reviewer | None | Screenshot, diff, covering checks and required pre-merge checks CI misses. Report checks left to CI as omitted locally. |
| Move a block or change a text in the UI, exact location given | N0: one small tweak with no behavior to discuss | Coordinator inline | None | Screenshot and diff |
| Database migration with already approved design and one task | N3: migrations are sensitive | Planner + implementer-sensitive + fresh reviewer | test-driven-development for the behavior change | Invariants and migration test on synthetic data; no production |
| Feature with ambiguous requirements that breaks down into several dependent tasks | N3: missing criteria and open design | Planner + implementer + fresh reviewer | brainstorming, writing-plans, test-driven-development | Reviewable design and plan, approval before writing, tests per criterion |
