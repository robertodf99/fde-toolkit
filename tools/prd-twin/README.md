# PRD Twin

Map PRD requirements and modules to an architecture graph: APIs, deployables,
workers, queues, data stores, external services and prompts. Version the YAML
specification with the repository; rebuild the SQLite index and views whenever
needed. Evidence paths are optional in the manifest format. The CLI validates
YAML; the included agent skills discover architecture and maintain evidence links.

## Run

Requires [uv](https://docs.astral.sh/uv/) and Python 3.9 or newer. From this directory:

```sh
uv run --locked prd-twin check --root examples/invoice-extraction --strict
uv run --locked prd-twin build --root examples/invoice-extraction
uv run --locked prd-twin view --root examples/invoice-extraction
uv run --locked prd-twin export --mermaid --root examples/invoice-extraction
uv run --locked prd-twin export --mermaid --overview --root examples/invoice-extraction
uv run --locked prd-twin export --mermaid --root examples/invoice-extraction --requirement F1
uv run --locked prd-twin export --mermaid --root examples/invoice-extraction --requirement F1 --no-flow
uv run --locked prd-twin export --mermaid --root examples/invoice-extraction --module M3 --out /tmp/erp.mmd
```

Open the printed HTML path in a browser. Choose Overview or Detail, filter by
module or requirement, select a node for details, and scroll to zoom. Paste
Mermaid output inside a fenced `mermaid` block in a GitHub PR.

To check a different repository from any directory:

```sh
uv run --project /path/to/fde-toolkit/tools/prd-twin --locked prd-twin check --root /path/to/repository
```

Alternatively, install this directory with `python3 -m pip install .` and run
`prd-twin` directly. PyYAML safely reads YAML; jsonschema validates the closed
manifest vocabulary. SQLite and the CLI use the Python standard library; the main test suite uses
`unittest`.
To remove a pip installation: `python3 -m pip uninstall prd-twin`. With uv, the
local `.venv/` and generated `.prd-twin/build/` can simply be deleted.

For a CLI on PATH from a stable toolkit checkout, after installation approval:

```sh
uv tool install --from /path/to/fde-toolkit/tools/prd-twin prd-twin
```

Remove it with `uv tool uninstall prd-twin`. This is separate from skill links.

## View levels

- **Detail** shows architecture nodes and their deployment boundaries. Matching
  `runs_in` edges are represented by containment. The layout uses bounded cose
  iterations for small selections and a grid above 300 visible nodes, with a
  grid fallback if a force layout returns invalid positions.
- **Overview** shows Deployable, Queue, DataStore and External nodes, arranged
  in columns by core kind with curved connections. Queue, DataStore and External
  nodes remain visible even when hosted by a Deployable. Their hosting
  (`runs_in`) is shown only in Detail. Hosted Component,
  Entrypoint and Prompt nodes collapse into their deployment; unhosted nodes of
  those kinds are omitted.
  Endpoints of collapsed nodes are lifted to their Deployables; connections
  are aggregated by directed source/target pair. Labels list distinct profile
  relation names and the total original edge count, for example `calls, reads (3)`. Self-edges after lifting
  are omitted; Detail retains genuine self-loops such as job transitions.

Known limitation: Overview curves only clear adjacent cells. Edges spanning
several columns can pass under intermediate nodes. Use filters or Detail to
read their endpoints.

An unfiltered graph with more than 150 nodes opens in Overview; smaller graphs
open in Detail. Selecting a module or requirement switches to Detail. You can
then choose Overview for that filtered selection. Reset filters restores the
size-based default.

HTML and Mermaid use the same slice rule. Start with the requirement/module's
realizing nodes. **Downstream flow is on by default:** for each selected node
that enqueues to a Queue, include that Queue and all nodes that consume it.
Repeat from the consumers until there are no new queue hops. Profile aliases
use their core `enqueues`/`consumes` relations; only core Queue targets expand
flow. Queues with no consumers remain visible, and cycles terminate safely.
Calls, reads, writes and deployment containment do not expand the slice. A Queue
selected on its own does not add consumers without an enqueue from the slice.

Show edges whose original endpoints are both in the resulting selected set.
Deployment parents added as context do not introduce edges or start new flow.
Uncheck **Downstream flow** in the HTML or pass `export --mermaid --no-flow` to
use only explicit realization links. The setting affects slices; an unfiltered
view still includes the whole graph. Expansion and filtering happen before
Overview lifting and aggregation. Use `export --mermaid --overview`, optionally
with `--requirement` or `--module`, for the same Overview projection.

## Agent skills

Two repo-agnostic skills support both Claude Code and Codex:

- [prd-twin-index](skills/prd-twin-index/SKILL.md) proposes a PRD/spec path list
  with one-line reasons and stops for human confirmation before extraction.
  Explicit caller lists/globs bypass that question. It reads the selected PRDs
  and architecture evidence, assigns stable IDs where absent, maps kinds to the closed
  core, and writes the graph domain by domain. It checks strictly before viewing.
- [prd-twin-update](skills/prd-twin-update/SKILL.md) reviews a feature PR's diff
  and requirement IDs, patches only affected YAML, validates, and suggests a
  Mermaid excerpt and [CI gate](skills/prd-twin-update/references/ci.md).

From a **stable clone**, preview installation; after approval repeat with `--yes`:

```sh
bash /path/to/fde-toolkit/tools/prd-twin/install.sh
bash /path/to/fde-toolkit/tools/prd-twin/install.sh --yes
```

The installer links `skills/prd-twin-{index,update}` into both `~/.claude/skills/`
and `~/.codex/skills/`. Add `--only claude` or `--only codex` for one runtime.
The installer refuses symlinked `~/.claude`, `~/.codex` or their `skills/`
directories; configuration parents must be real directories.
Restart the runtime to discover skills. Links require the checkout to stay at
that path; do not install from a disposable worktree. The installer does not
install the CLI or dependencies. Without a CLI on PATH, skills use uv with the
physical checkout's locked project, resolving installed skill symlinks first.

Example requests in the target repo:

```text
Use prd-twin-index to map all PRDs and the whole repository's architecture.
Use prd-twin-index with PRDs docs/01-orders.md and docs/02-audit.md.
Use prd-twin-index with the explicit PRD glob docs/0*.md.
Use prd-twin-update for this feature PR against origin/main, requirement F1.
```

Bootstrap requires a clean repo and no `.prd-twin/`; it preserves existing IDs
such as `F1` and `UC06`, reports generated IDs, and never fabricates links to
silence validation. The fixed [inventory](skills/prd-twin-index/references/evidence.md),
[catalog](skills/prd-twin-index/references/kinds.md), deployable/shared-package domains and
architecture-level granularity make runs comparable. Interpretation still needs
review; a strict pass proves manifest consistency, not requirement implementation.
Missing PRDs, unsupported evidence or unresolved gaps are reported as incomplete.
The confirmed/explicit list becomes `requirements.yaml` → `documents`, the source
of truth. Discovery excludes drafts, notes, ADRs and READMEs unless they state
requirements; the caller's explicit selection overrides that heuristic. Update
adds documents only for PR-added PRDs/specs or an explicit human request.

DataStores represent logical databases or buckets. PRD-named ordinary tables stay
inside the database description; only a table used as a queue has its own node,
mapped to Queue. Requirement `scope` is optional and uses only `architecture`
(the default), `ui`, `superseded` or `gap`. UI/copy and superseded history stay
unlinked; missing architectural evidence is an explicitly reported gap. Explicit
scope fields require a compatible CLI/schema; the skills report that prerequisite
instead of changing the CLI or discarding classifications. See
[selection and scope rules](skills/prd-twin-index/references/requirements.md).

Update accepts an explicit base; otherwise it uses the local remote default
branch's merge-base. Provide requirement IDs in the request. Purely internal
changes can be a no-op; architecture changes and renames keep existing IDs and
unrelated YAML bytes. The skills do not modify application code, install CI, or
publish changes.

Preview removal with `bash /path/to/fde-toolkit/tools/prd-twin/install.sh --uninstall`;
after approval repeat with `--yes`. Only symlinks whose target exactly matches
this checkout's source are owned. Any foreign file, directory or link causes
refusal before changes, including during removal. Originals are never replaced,
so removal needs no backups to restore. Other skills and configuration directories
are retained. Keep the checkout until owned links are removed; report and resolve
conflicts explicitly instead of deleting foreign content.

## Manifest

The source of truth is `<repository>/.prd-twin/`:

```text
profile.yaml               Concrete architecture kinds mapped to closed core kinds
requirements.yaml          Documents, modules and stable requirement IDs
components/<domain>.yaml   Architecture nodes and their interconnections
build/                     Generated, ignored SQLite and HTML (never source)
```

Every file has `version: 1`. IDs are globally unique across documents, modules,
requirements and nodes, and match `[A-Za-z0-9][A-Za-z0-9_.-]*`. A dotted domain
prefix (for example `ingestion.jobs`) is a convention, not a requirement.
The bootstrap skill uses one domain per deployable slug or shared package/directory, plus
`data` and `external`, with IDs `<domain>.<kebab-slug>`. Shared modules have no
`runs_in`; transitive Entrypoint usage determines shared ownership per package,
or per directory outside a declared package. A single-consumer package belongs
to its deployable. Components are trimmed
to requirement-realizing services or direct Entrypoint callees, excluding plumbing
such as validators, repositories and clients. The target is roughly tens of
Components per deployable; the skill reports counts and explains exceptions.
See the [naming rules](skills/prd-twin-index/references/naming.md) for compact IDs,
deployment template cleanup and different-kind collisions. Existing manifests, including the
invoice example, may use another valid convention; incremental updates preserve it.
Unknown fields and duplicate YAML mapping keys are rejected. Schemas live in
[src/prd_twin/schemas](src/prd_twin/schemas/).

A minimal profile:

```yaml
version: 1
name: small-service
node_kinds:
  container: {core: Deployable}
  handler: {core: Component}
  table_queue: {core: Queue}
relation_kinds:
  runs_in: {core: runs_in}
  dispatches: {core: enqueues}
```

The architecture core kinds are **Deployable, Entrypoint, Component, DataStore,
Queue, External, Prompt**. Module and Requirement represent the PRD side.
Profiles can restrict or alias the core relation kinds: `calls`, `enqueues`,
`consumes`, `reads`, `writes`, `runs_in`, `triggers`, `transitions`, `realized_by`,
`part_of`. Profiles cannot extend the core vocabulary. All views use core colours
and shapes, regardless of profile names; see the
[CQRS fixture](tests/fixtures/cqrs/.prd-twin/profile.yaml) for CommandBus and
CommandHandler mappings.

`requirements.yaml`:

```yaml
version: 1
documents:
  - {id: PRD-1, title: Example PRD, path: docs/prd.md}
modules:
  - {id: M1, name: Ingestion, document: PRD-1}
requirements:
  - id: F1
    module: M1
    title: Queue uploaded invoices
    description: Retain uploads for asynchronous processing.
    realized_by: [api.handler, ingestion.jobs]
```

`components/ingestion.yaml` (relations may cross domain files):

```yaml
version: 1
domain: ingestion
nodes:
  - id: ingestion.jobs
    kind: table_queue
    name: extraction_jobs
    description: A database table used as a durable queue.
    paths: [apps/api]
relations:
  - {from: api.handler, to: ingestion.jobs, kind: dispatches}
```

Requirements may set `scope: architecture` (the default), `ui`, `superseded`,
or `gap`. Only an architecture requirement with empty `realized_by` warns.
Other scopes can have empty or populated realization links; references are
validated for every scope. All requirement IDs remain available in HTML and
Mermaid filters. The details panel shows the selected requirement scope and
includes scopes alongside a node's related requirements. SQLite stores scope
on each requirement; rebuild the derived index to update existing databases.

Document `path` and node `paths` are optional existing paths relative to `--root`.
Files, directories and contained symlinks are accepted; paths escaping the root
are rejected. `runs_in` points from a component/entrypoint to its Deployable.
The view uses the first valid deployment by ID when several are declared and
reports a warning. A non-Deployable `runs_in` target also warns. Containment
replaces its corresponding `runs_in` edge in Detail; other `runs_in` edges
remain visible when their endpoints match the selection. Mermaid IDs derive from escaped node IDs, so adding a node
does not renumber the existing graph. Relations are architectural: no
endpoint-type constraint matrix or code-level rules. PRD `realized_by` and
`part_of` links are derived from `requirements.yaml`, so do not repeat them in components files.

The [fictional invoice extraction example](examples/invoice-extraction/) has
five requirements in three modules, an API, worker, database table queue,
OCR HTTP service, LLM, extraction prompt, blob storage and scheduled ERP sync.
Its evidence tree contains documentation placeholders only.

## Checks and outputs

All commands accept `--root DIR` (default: current directory). `build`, `view`
and `export --mermaid` run validation before generating output.

| Command | Output |
| --- | --- |
| `check [--strict]` | Diagnostics as `<file>: error: <message>` or `warning` on stderr |
| `build [--out PATH]` | `.prd-twin/build/twin.sqlite`, printed on stdout |
| `view [--out PATH]` | `.prd-twin/build/twin.html`, printed on stdout |
| `export --mermaid [--overview] [--no-flow] [--out PATH] [--requirement ID \| --module ID]` | Deterministic Mermaid on stdout, or in the chosen file |

Exit codes: **0** success (warnings allowed), **1** validation errors or warnings
with `check --strict`, **2** usage error, missing `.prd-twin/`, or I/O failure.
Schema violations, unknown profile kinds/relations, dangling references,
duplicate IDs and missing paths are errors. Architecture requirements with no realization,
orphan nodes with no edges/realization, multiple `runs_in` links and non-Deployable
`runs_in` targets are warnings.
Unknown export filter IDs are usage errors.

The index is rebuilt in one transaction in a temporary SQLite file, then replaced
atomically; no migrations or timestamps. Tables: `meta`, `node_kind`,
`relation_kind`, `document`, `module`, `requirement`, `node`, `node_path`, `edge`.
Edges include derived requirement-to-node and PRD membership links. YAML remains
the source of truth: the HTML and Mermaid views render directly from the same
validated in-memory model, without requiring an index build.

The default output directory gets a `.gitignore` containing `*`. Custom output
locations are your responsibility to ignore. The HTML embeds data, styles and UI;
its one runtime dependency is Cytoscape **3.30.4** from jsDelivr with SHA-384 SRI.
It needs network access when opened. Manifest text uses `textContent` and escaped
inline JSON. No server, customer data or credentials are required.

## Validation and CI

From the toolkit root:

```sh
make prd-twin-test prd-twin-test-install prd-twin-check
make -C tools/prd-twin view-example export-example
```

From this directory:

```sh
make test test-install check-example
uv run --python 3.9 python -m unittest discover -s tests -v
```

Tests mutate temporary copies of the example: schema and reference errors,
warning behavior, CLI exit codes, atomic/repeatable builds, core mapping,
requirement scopes, transitive queue flow, HTML data escaping,
deterministic/filtered Mermaid, and a synthetic manifest
with 1,027 nodes and 4,400 edges (27 nodes / 144 aggregated edges in Overview).
The small example's index rebuild is checked against a one-second budget. For browser verification,
open the example HTML, filter F1, select a node and inspect its evidence and
requirements. For repeatable headless checks with an installed Chrome browser:

```sh
uv run --with playwright python tests/browser_smoke.py
# Optionally save example and synthetic Overview screenshots:
uv run --with playwright python tests/browser_smoke.py --screenshots /tmp/prd-twin-screenshots
```

Run `browser_smoke.py` as a **required manual check whenever `projectGraph`
changes**. It remains optional for CI and requires an installed browser. The
CI-safe unit suite and this browser check use the same hand-checked
[projection fixture](tests/fixtures/projection.json).

The browser check compares the browser and Mermaid projection rules, exercises
levels and filters, and checks finite positions and non-overlapping Overview
nodes. Playwright is a transient test dependency; no browser is installed by the
script. `make clean` removes generated example outputs.

Skill packaging checks validate metadata, local reference links, catalog/schema
agreement and privacy patterns. Set `PRD_TWIN_PRIVATE_TERMS` to a comma-separated
list to additionally scan for private terms (keep that list outside the repo).
Synthetic [bootstrap and update fixtures](tests/fixtures/README.md) exercise strict
validation, view/export and an incremental patch that preserves unrelated YAML
byte-for-byte. The installer suite uses a disposable HOME exclusively, including
preview/conflict/removal tests and a checkout path containing spaces.

These are deterministic fixture checks, not an LLM evaluation. An optional manual
evaluation procedure is in the [fixture guide](tests/fixtures/README.md#manual-skill-evaluation).
It is not run in CI and requires no customer repository or data.

[The module CI workflow](../../.github/workflows/prd-twin.yml) runs tests,
fake-HOME skill installation and example check/export/view smoke checks on
Python 3.9 and 3.14. For a repository
using this tool, the gate after checking out the toolkit is:

```sh
uv run --project /path/to/fde-toolkit/tools/prd-twin --locked prd-twin check --root . --strict
```

The update skill's [workflow snippet](skills/prd-twin-update/references/ci.md)
pins the toolkit by reviewed commit SHA and covers PRs changing code or manifests.
