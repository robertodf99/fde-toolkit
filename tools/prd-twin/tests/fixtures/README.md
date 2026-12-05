# Acceptance fixtures

All source trees here are synthetic. Only the isolated in-memory Python API in
`skill-requirements` is executed to verify its evidence; nothing is deployed.
No endpoints, credentials, runtime data or real-repository outputs are needed.

- `sample/`: document-based map with 16 architecture nodes and 21 explicit edges.
  The sample and `projection.json` preserve their checked topology after neutral
  ID renaming; shared projection tests verify Detail, Overview and queue flow.
- `skill-repo/`: two selected PRDs, item API, worker, table queue, logical database,
  external model and prompt. `skill-repo-selection.yaml` records proposal reasons,
  exclusions and confirmed paths. Explicit paths/Git globs select the same documents.
  A PRD-named ordinary table remains in its logical database; only the queue table
  is a Queue node. `skill-repo-update/` contains feature and minimal manifest patches,
  exact expected output and an unsorted legacy alternative whose bytes/order stay intact.
- `skill-monorepo/`: web/jobs deployments and shared api/services packages.
  Two documents share a feature title while retaining unique PRD identities.
  Colliding explicit requirements receive document prefixes; unique IDs are kept.
  Plumbing is excluded, the notification service has its own behavior, and its
  transport client is represented by an External relation. Shared prompts outside
  packages have no deployment; single-consumer packages stay with their deployment.
  Database/bucket names exercise kind suffixes; environment variants share a boundary.
- `skill-monorepo-update/`: a new job imports the notifications package. Its
  [expected report](skill-monorepo-update/ownership-notes.md) proposes a move without
  changing any existing nodes/relations. New siblings keep their old shared domain
  with no `runs_in`; only affected owner/requirement files change.
- `skill-scopes/`: standalone scope records combined with `skill-repo` in a temporary
  directory. The test validates default/explicit architecture, ui, superseded and gap,
  including strict CLI validation. A valid gap remains an unimplemented requirement.
- `skill-code-only/`: no PRDs; README feature prose, a deployed proxy with two facets,
  a factory and its created contract type, a deployed on-chain link library, public
  SDK, web route group and network evidence. The graph has 11 nodes, 10 relations
  and three inferred capabilities without documents/modules. Two factory creation
  sites produce one type boundary, not instance nodes; the link library is contract
  kind, not library. Facets are
  hosted by the contract; SDK operations call local facets directly, and event reads
  target the network External. CRUD remains one capability rather than ABI methods.
- `skill-requirements/`: two selected PRDs. Two unlabelled feature sections fold
  their bullets, must/shall sentences, user story and acceptance criteria into two
  records; the explicit-ID PRD keeps four records, including two acceptance items
  with a common requirement prefix. Both link existing API evidence rather than becoming gaps. Every feature
  section is covered; document counts are 2 and 4. The two unlabelled sections share
  their parent Requirements module. `bootstrap-report.yaml` cites code paths and
  symbols for every realization pair; the API test verifies lifecycle, visibility,
  missing-key rejection and activity ordering instead of relying on route-name strings.
  `id-cases.yaml` distinguishes leading IDs from mid-text technical references.
  Current-feature and setup guides
  are excluded from PRD discovery despite a "Technical requirements" heading.
- `skill-packages/`: pure architecture map with a published SDK facade hosted by
  its library, private notices owned by its one web app, and a private service shared
  by web/SDK/jobs with no `runs_in`. `ItemApi` wins over its implementation class
  for the public ID; `ItemProcessor` becomes `item-processor`.
  The unused IaC bucket has no code consumer and no node; report it as unused
  infrastructure. These are eight nodes and eight relations, not one Deployable
  per workspace package.
- `skill-grouping.yaml`: generated owners with 40 eligible modules plus excluded
  helpers, 41 modules across directories, 41 modules in a flat directory, and an
  update adding a 41st module beside ungrouped siblings. Expected outputs retain
  coverage, group only the split-directory bootstrap case, and propose grouping
  without migrating legacy nodes. The staged-check test temporarily omits a domain:
  `check` exits non-zero with `Unknown relation endpoint` until it is restored.
- `skill-external/`: one URI document with synthetic revision metadata and two
  document-sourced requirements. No fetched document content is stored. The CLI
  strict check/build/view/export never fetch the fake URL; the browser renders
  HTTP(S) as links, connector references as text and revision text safely.
  ID cases cover bare IDs and document-level prefix evidence; grouping cases also
  cover 40 flat + 1 elsewhere and 41 flat + 2 elsewhere without collapsing the flat set.
- `local-documents/`: fake native-cloud stub identity and provider-relative
  references, including spaces, with a fixed UTC modification-time revision.
  Tests keep synthetic source files outside the temporary target repo, retain
  only the stub document id and reject local paths without echoing them in errors.

`test_skills.py` and the CLI tests validate these contracts, IDs, evidence, catalog
mappings and minimal patches. They do not prove that a model follows the skills.
`test_privacy.py` scans all public module files; extra terms come only from the
caller-provided `PRD_TWIN_PRIVATE_TERMS` environment variable.

## Manual skill evaluation

Use the procedure in the [module README](../../README.md#manual-evaluation) on any
repo you choose. To evaluate these synthetic fixtures, copy one into a disposable
repo, keep its expected manifest outside that copy, remove only the copy's manifest,
initialize/commit its evidence, and invoke the skill. Use selected document paths
or code-only mode as appropriate. Compare IDs, ownership, kind mapping, evidence,
realization and counts; exact wording need not match. For update evaluation apply
only a supplied feature patch first, then compare the skill's manifest patch with
the expected result. Never install into real HOME for tests or commit real outputs.
