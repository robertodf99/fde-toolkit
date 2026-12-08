# Written triage test

All cases use verification-before-completion. Repo skills can
replace equivalent practices. No agents were launched for this test.

| Assignment and explicit conditions | Level and literal reason | Roles | Additional skills | Expected evidence |
|---|---|---|---|---|
| Change a button's color, exact value and known location, one token | N0: one value with no behavior to discuss | Coordinator inline | None | Diff and visual color check |
| Fix a typo, one word in static text | N0: one line with no behavior to discuss | Coordinator inline | None | Corrected text and diff |
| Add an endpoint with tests, existing contract and module, no auth/SQL or open design | N2: understood behavior; its tests are part of one task | Implementer + fresh reviewer | test-driven-development | Test fails before, passes after, endpoint response and reviewed SHA |
| Bug with a clear symptom in three files for the same behavior, no sensitive area | N2: several files do not imply several modules/tasks | Implementer + fresh reviewer | systematic-debugging, test-driven-development | Prior reproduction and regression test on verified cause |
| UI tweak requested after an N3 change in the same PR: move a selector to the header, no logic change | N1: each request is triaged on its own; the earlier N3 does not carry over | The same implementer session if alive, otherwise implementer-simple; no reviewer | None | Screenshot confirmed by the user, diff and only the checks that cover the change |
| Move a block or change a text in the UI, exact location given | N0: one small tweak with no behavior to discuss | Coordinator inline | None | Screenshot and diff |
| Database migration with already approved design and one task | N3: migrations are sensitive | Planner + implementer-sensitive + fresh reviewer | test-driven-development for the behavior change | Invariants and migration test on synthetic data; no production |
| Feature with ambiguous requirements that breaks down into several tasks | N3: missing criteria and open design | Planner + implementer + fresh reviewer | brainstorming, writing-plans, test-driven-development | Reviewable design and plan, approval before writing, tests per criterion |

## Side-task cases

Apply the [side-task skill](../skills/side-task/SKILL.md) before starting the request.

| Request during a task | Expected action and reason |
|---|---|
| "Rename this var in the diff" | Here: corrects the current task |
| "What does flag X do?", known or one quick read | Here: quick answer, no edits or investigation |
| "While you're at it, why does CI fail on main?" | Spin off: separate investigation |
| "Draft the release notes for the other package" | Spin off: separate deliverable, less context |
| "Investigate that other bug in a new session" | Spin off: explicit new-session request |
| "Investigate that other bug here/in this session" | Here: explicit override |
| "Why does CI fail here for the other package?" | Spin off: "here" inside a question is not an explicit session override |
| A role worker or unattended run receives any of these requests | Never spin off: role report or out of scope |
