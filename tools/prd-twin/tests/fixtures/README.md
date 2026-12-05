# Acceptance fixtures

All source trees here are synthetic evidence stubs, never executed or deployed.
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
  public SDK, web route group and network evidence. The expected graph has 8 nodes,
  8 relations and three inferred capabilities without documents/modules. Facets are
  hosted by the contract; SDK operations call local facets directly, and event reads
  target the network External. CRUD remains one capability rather than ABI methods.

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
