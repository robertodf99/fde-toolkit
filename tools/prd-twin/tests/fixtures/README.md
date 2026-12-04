# Skill fixtures

`skill-repo/` is a synthetic two-service monorepo. Its Python files are evidence
stubs, not runnable applications. No endpoint, credentials or runtime data are
needed. It contains two PRDs, an API/router/service, audit service, worker/consumer,
table queue, logical database, external model and prompt. The expected bootstrap
result lives in its `.prd-twin/` directory.

Expected discovery: PRD-1 (orders) has modules M1/M2 and keeps explicit IDs F1/UC06;
PRD-2 (audit) has module M3 and generated requirement M3.R1. Deployable domains
are `api` and `worker`, with shared `data` and `external`. The complete fixed kind
catalog appears in the profile; unused kinds do not create nodes.
`data.orders` comes from `CREATE DATABASE orders` in the schema;
`external.model` comes from the declared `TARGET_SYSTEM` in `model_client.py`,
so both use declared names ahead of file stems. F1, UC06 and M3.R1 include their
written data stores; UC06 also covers the claimed/acknowledged queue. Deployables
provide boundary context and do not appear in `realized_by`.

`skill-repo-update/feature.diff` adds a confirmation service called by the router,
a table in the existing logical database, and updates F1's source text. The
affected requirement ID is F1. `twin.diff` is the minimal expected manifest patch;
`expected/.prd-twin/` holds the entire resulting manifest for byte comparison.
The table is not a separate DataStore: the PRD does not name it. Existing profile,
data, external and worker files stay byte-identical. New nodes/relations are
inserted at their sorted positions, matching bootstrap order;
unrelated requirement records remain unchanged.

`test_skills.py` copies the fixture to a temporary directory, validates the
bootstrap state, applies both patches with `git apply`, validates the resulting
state, compares expected bytes, checks filtered Mermaid, and generates HTML.
It does not execute the stubs or simulate agent reasoning.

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
