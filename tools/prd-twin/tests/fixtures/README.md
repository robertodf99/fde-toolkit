# Skill fixtures

`skill-repo/` is a synthetic two-service monorepo. Its Python files are evidence
stubs, not runnable applications. No endpoint, credentials or runtime data are
needed. It contains two PRDs, an API/router/service, audit service, worker/consumer,
table queue, logical database, external model and prompt. The expected bootstrap
result lives in its `.prd-twin/` directory.

`skill-repo-selection.yaml` records the proposed paths and one-line reasons,
default exclusions, and a human-confirmed two-document selection. A README that
states a requirement is proposed, but the human does not select it; setup README,
draft, notes and ADR are excluded. Explicit paths and `docs/0*.md` select the same
two documents without a new confirmation. The test expands these inputs with
actual `git ls-files` in a temporary repository and compares the result with
`requirements.yaml` → `documents`. This fixture records the selection contract;
it does not simulate an agent asking for confirmation.

Expected discovery: PRD-1 (orders) has modules M1/M2 and keeps explicit IDs F1/UC06;
PRD-2 (audit) has module M3 and generated requirement M3.R1. Deployable domains
are `api` and `worker`, with shared `data` and `external`. The complete fixed kind
catalog appears in the profile; unused kinds do not create nodes.
`data.orders` comes from `CREATE DATABASE orders` in the schema;
`external.model` comes from the declared `TARGET_SYSTEM` in `model_client.py`,
so both use declared names ahead of file stems. The audit PRD explicitly names
the audit table, but it stays in `data.orders`' description, without a table node.
Only the jobs table queue is its own node, with core Queue. F1, UC06 and M3.R1 include their
written data stores; UC06 also covers the claimed/acknowledged queue. Deployables
provide boundary context and do not appear in `realized_by`.
UC06 describes enrichment rather than its trigger, so `worker.jobs` is context
and stays outside its realization list.

`skill-repo-update/feature.diff` adds a confirmation service called by the router,
a table in the existing logical database, and updates F1's source text. The
affected requirement ID is F1. `twin.diff` is the minimal expected manifest patch;
`expected/.prd-twin/` holds the entire resulting manifest for byte comparison.
Ordinary tables never become DataStores; this table stays in `data.orders`' description. Existing profile,
data, external and worker files stay byte-identical. New nodes/relations are
inserted at their sorted positions, matching bootstrap order;
unrelated requirement records remain unchanged.

`test_skills.py` copies the fixture to a temporary directory, validates the
bootstrap state, applies both patches with `git apply`, validates the resulting
state, compares expected bytes, checks filtered Mermaid, and generates HTML.
It does not execute the stubs or simulate agent reasoning.

`unsorted-api.yaml` is an alternative legacy API domain with intentionally
unsorted nodes, relations and an evidence-path list. Apply `feature.diff` and `unsorted-twin.diff` to
this baseline: new records append independently to those unsorted lists, while
the existing order and unrelated manifests stay unchanged. The ordinary
`twin.diff` still inserts at sorted positions when the lists are sorted.

## Monorepo acceptance case

`skill-monorepo/` is a synthetic TS evidence tree, also never executed. Its
expected `.prd-twin/` covers the pilot rules without customer code or data:

| Rule | Evidence and expected result |
| --- | --- |
| Component trimming | `services.invoice-extraction` realizes requirements through an indirect call; `web.receipt-dispatch` is a direct Entrypoint callee without a requirement. Helpers, utilities, repository, DTO, mapper, formatter, validator and model client files do not become Components. The validator is even called directly by the webhook. |
| Shared ownership | Both deployment Entrypoints call `api.invoicing-email-intake`, which calls `services.invoice-extraction`; consumers are traced transitively per package. The standalone `prompts/extract.md` belongs to the shared `prompts` directory domain, with no `runs_in`. The notifications package is reached only from web, so its receipt Component stays in `web.yaml` with `runs_in`, not a notifications domain. |
| Deployment cleanup | The tracked descriptor has `${...}`, `{{...}}`, `var.`/`local.` references and declared `demo`/`preview` prefix/environment values. The semantic deployable domains/IDs are `web`/`web.web` and `jobs`/`jobs.jobs`. `web-staging` and `web-prod` in the environment descriptor remain the same web unit; the orchestrated name wins over its `apps/frontend` Docker build directory. |
| Several PRDs per use case | Both document titles retain UC02; document IDs are PRD-1/PRD-2. Distinct F1 requirements collide and become PRD-1.F1/PRD-2.F1. Unique F2/T1 stay verbatim. F2 describes processing, so neither Entrypoint realizes it. |
| Concrete-kind collision | Database and bucket both declare their own name `docuseal` inside the web descriptor. Their IDs are `data.docuseal-database` and `data.docuseal-bucket`, not `data.web` or full paths. |

The receipt service builds the subject/body from invoice fields and delegates
delivery to `notifications/mailer-client.ts`. That pure forwarding wrapper
declares the External target and is excluded from Components. An External call
does not disqualify a module that has its own service behavior. Bootstrap node
paths are bytewise sorted; incremental examples preserve existing path order.

Counts: 2 Deployable, 2 Entrypoint, 3 Component, 2 DataStore, 2 External,
0 Queue and 1 Prompt; the PRD side has 2 Module and 4 Requirement records. Of the
Components, one belongs to `web`, one to shared package `api`, and one to shared
package `services`. These are expected manifest contracts, not an automated
implementation of code discovery or proof that a model follows the instructions.

`skill-monorepo-update/feature.diff` adds a scheduled Entrypoint under `apps/jobs`
that imports notifications, making the package shared. `twin.diff` is the scoped
update while the ownership move is pending human approval: existing nodes and
relations stay untouched, and new `web.reminder` follows its sibling's historical
domain. See the [expected ownership report](skill-monorepo-update/ownership-notes.md).
The test applies both patches, runs strict validation, compares every existing
node/relation, checks the unchanged receipt record's bytes, and verifies that
only the two affected domain files and requirements changed.

## Requirement scope cases

`skill-scopes/requirements.yaml` is intentionally outside a `.prd-twin/` directory.
It is a standalone acceptance manifest for the scope-capable core. Its
document is the explicit selection `docs/scopes.md`. The tests combine it with
the synthetic `skill-repo` architecture only in a temporary directory.

A1 omits scope (architecture default); A2 states `architecture`; U1 is `ui`; H1
is `superseded` with an explicit replacement; G1 is `gap` without evidence.
The tests check closed values and empty UI/superseded/gap realization lists.
The active CLI integration test validates the schema,
loads all scopes including the default, and runs `check --strict`. The explicit
gap remains unimplemented; strict manifest success does not claim otherwise.
Scope support is a required core capability; this test no longer skips older schemas.

## Manual skill evaluation

Optional, outside CI: use a disposable copy of `skill-repo`, save the expected
manifest outside the copy, remove only that copy's `.prd-twin/`, initialize a git
repo, and commit its evidence files. From this clean copy, ask Claude Code or
Codex to run `prd-twin-index` using the skill from the toolkit checkout. Set a
synthetic origin with `git remote add origin https://example.invalid/skill-repo.git`
to make the expected profile name independent of the copy's directory name.
When using `claude -p`, provide the explicit skill path in the prompt if not installed.
Do not install skills into your real HOME just for evaluation.

Compare discovered document/module/requirement IDs, node-ID sets, core mappings,
domain ownership, evidence paths and realization links against the expected
manifest. Run the strict check. Repeat on a fresh copy with the other runtime
or a second run to assess determinism. Record missing/extra nodes and any
assumptions; exact wording need not match.

For update evaluation, start from a fresh fixture including its expected
manifest, initialize/commit it, save that base SHA, apply and commit only
`feature.diff`, and request `prd-twin-update` with that explicit base and ID F1.
Compare against `expected/.prd-twin/` semantically, verify unrelated files
byte-for-byte, and run the strict gate. Also try an internal-only code change:
all manifest files should remain byte-identical. These runs test skill behavior;
the automated patch fixture alone does not establish model compliance.
Repeat bootstrap with `skill-monorepo` to assess the trimming/naming cases; use
the synthetic origin basename `skill-monorepo` and compare the table above.
