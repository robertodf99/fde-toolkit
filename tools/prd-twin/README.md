# PRD Twin

Map PRD requirements and modules to an architecture graph: APIs, deployables,
workers, queues, data stores, external services and prompts. Version the YAML
specification with the repository; rebuild the SQLite index and views whenever
needed. Evidence paths are optional. PRD Twin does not inspect application logic
or discover architecture from code.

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
make prd-twin-test prd-twin-check
make -C tools/prd-twin view-example export-example
```

From this directory:

```sh
make test check-example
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

[The module CI workflow](../../.github/workflows/prd-twin.yml) runs tests and
example check/export/view smoke checks on Python 3.9 and 3.14. For a repository
using this tool, the gate after checking out the toolkit is:

```sh
uv run --project /path/to/fde-toolkit/tools/prd-twin --locked prd-twin check --root . --strict
```

Bootstrap and incremental-update agent skills are a later module change.
