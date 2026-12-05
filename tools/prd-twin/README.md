# PRD Twin

Map selected PRD requirements or code-inferred capabilities to a versioned
architecture graph. YAML is the source of truth; the CLI validates it and produces
an HTML explorer, filtered Mermaid diagrams and a disposable SQLite index.
The agent skills analyze repository evidence. The CLI is not a code-discovery engine.

## Run

Requires Python 3.9+ and [uv](https://docs.astral.sh/uv/). From a toolkit checkout:

```sh
uv run --project tools/prd-twin --locked prd-twin check --root /path/to/repo --strict
uv run --project tools/prd-twin --locked prd-twin build --root /path/to/repo
uv run --project tools/prd-twin --locked prd-twin view --root /path/to/repo
uv run --project tools/prd-twin --locked prd-twin export --mermaid --root /path/to/repo
uv run --project tools/prd-twin --locked prd-twin export --mermaid --requirement FR-1 --root /path/to/repo
uv run --project tools/prd-twin --locked prd-twin export --mermaid --requirement cap.manage-items --root /path/to/repo
```

Open the printed HTML path. Choose Overview or Detail, filter a selection and
select nodes for their evidence. Paste Mermaid into a fenced `mermaid` block.
Requirement-filtered Mermaid output starts with a frontmatter title marking
document/inferred source; sanitization preserves Unicode text and title separators.

To install the CLI from a stable checkout, after approval:

```sh
uv tool install --from /path/to/fde-toolkit/tools/prd-twin prd-twin
```

Remove it with `uv tool uninstall prd-twin`. The project-local `.venv/` is separate.
Version 0.2.0 adds requirement source/evidence and optional membership. Pin a reviewed
0.2.0-or-newer toolkit commit in CI when using these fields; older CLIs reject them.
The generated SQLite schema is version 2 and is rebuilt, not migrated.

## Without a PRD

Three manifest modes work with the same commands:

| Mode | Requirements |
| --- | --- |
| Documents | Selected `documents`, their modules and requirements; source defaults to `document`. |
| Code-only | No documents/modules; capabilities have `source: inferred`, evidence paths and `cap.<slug>` IDs. |
| Architecture only | No requirements; omit `requirements.yaml` or give it only `version: 1`. |

Bootstrap proceeds code-only when no PRD candidates exist. When candidates exist,
it proposes their paths/reasons and waits for confirmation, offering **none: code-only**.
An explicit list/globs bypasses the question. Inference alongside selected documents
requires an explicit mixed-mode request. Inferred capabilities describe observed
behavior, never invented product intent or missing features.

The skill builds architecture first, then groups feature prose, Entrypoint groups,
contract interfaces and SDK exports into cohesive capabilities. It merges CRUD and
excludes operational/development plumbing. It targets roughly one capability per
entry group, tens per repo at most, with counts and exceptions reported.

HTML selector labels and requirement details mark **inferred**, show scope and list
validated evidence paths. Empty module/requirement selectors are hidden. A gap is a
separate document-requirement classification, not an inferred capability.

## Mapping granularity

Document records preserve explicit IDs; without IDs, one lowest feature section
becomes one record summarizing its bullets, must/shall sentences and acceptance
criteria. Target tens per document and report counts/exceptions. Before marking
gap, search existing architecture names/evidence for plausible building blocks;
a link describes architecture, not proof of every acceptance condition. Every
realization link needs a code-path citation in the bootstrap report; without
evidenced links a document architecture requirement is gap. Modules group sibling
unlabelled sections under their parent heading. Explicit IDs lead their item or
ID column and are followed by `:` or whitespace, not merely mentioned mid-text. Report
inaccessible documents separately from omitted readable sections as limitations.
See the [requirement rules](skills/prd-twin-index/references/requirements.md).

Apply Component eligibility per package. When an owner has more than 40 eligible
Components, group by service directory; each large flat directory stays ungrouped
with an exception report. On update, new nodes follow existing ungrouped siblings
and grouping is proposed in the report. Report membership/counts. Unused infrastructure declarations are reported, not
nodes. Published libraries/SDKs retain their library boundary and hosted public_api
facade; private packages belong to their one consumer or a shared domain without
`runs_in` for several consumers. A deployed on-chain link library is a contract.
Publication needs publishConfig/release/registry evidence; exports alone does not
establish it, and `private: true` means private.
Contract systems include proxy/facets and one boundary per factory-created type,
never per instance; large facet sets are reported exceptions, grouped only for
variants of the same behavior. See the [catalog](skills/prd-twin-index/references/kinds.md).

Code takes precedence over prose for architecture. Report mismatches, including
pinned versions differing from in-repo source. Use tracked sources for generated
artifacts absent in a fresh clone, not stale comments. Guides/marketing and
platform prerequisites are not PRDs. CamelCase names become kebab-case; SDK entry
IDs prefer public export names. Staged checks may report unknown targets until
later domains are written; the final strict gate must resolve them.
These staged checks exit non-zero with `Unknown relation endpoint`.

## External PRDs

For cloud sources, give the bootstrap skill explicit links/file IDs or a cloud folder
whose candidate list you will confirm. It discovers an available MCP connector
for that source, reads/exports text or Markdown and applies the same common PRD
rules. Missing connectors or authentication stop extraction with a report;
there is no curl fallback. Discovery otherwise stays repo-only.

Caller-provided local/synced folders (Google Drive for desktop, OneDrive, Dropbox,
Box Drive or any local folder) use disk first: read Markdown/text directly, and
DOCX/PDF/ODT with an already-installed extractor only. Never install an extractor;
without one, use the source connector if available, otherwise report/skip the file.
Native `.gdoc`/`.gsheet`/`.gslides` JSON stubs contain no document content: read
only `doc_id`, ignore account/email fields and use the connector by id; no connector
means stop/report. Keep the cloud URL when known, otherwise a mount-independent
reference such as `gdrive:Shared drives/Product/prd.md`, `onedrive:Specs/prd.docx`
or `local:specs/prd.md`. Never store absolute local paths or copy source content.
For disk-read content, revision is file mtime in UTC ISO 8601. Discovered folders
still need confirmation. Update compares mtime only with a caller-provided folder;
otherwise it reports comparison unavailable. Stubs use cloud revisions, not stub mtime.

Keep fetched content out of the repo and `.prd-twin`; only metadata and extracted
requirements/modules are retained. For example:

```yaml
documents:
  - id: PRD-1
    title: Item requirements
    uri: https://docs.google.com/document/d/FAKE_PRD_ID/edit
    revision: fake-version-1
```

A document needs exactly one `path` or `uri`; revision is optional and only valid
with URI. Connector references such as `gdrive://FAKE_PRD_ID` are also accepted.
URI accepts `<scheme>:<reference>` including relative paths with spaces; `file:`
and absolute/home paths are rejected with a mount-independent-reference diagnostic.
References with `..` segments or backslashes are rejected with the same diagnostic.
Number repo documents by bytewise path first, then external documents by URI.
External requirements retain `source: document` and ordinary module/ID rules.
The CLI never fetches URIs. The view's Documents disclosure shows source/revision,
linking only HTTP(S) sources; SQLite stores URI/revision as nullable columns in
schema version 2 (rebuild existing indexes with a compatible toolkit checkout).

Update refetches only documents whose requirements are affected, or on request.
A changed revision is reported as **document revised**; re-extraction/revision
changes need a request. Unreachable connectors leave records unchanged. See
[the external-document rules](skills/prd-twin-index/references/requirements.md#external-prds).

## Agent skills

Both skills run in Claude Code and Codex:

- [prd-twin-index](skills/prd-twin-index/SKILL.md) bootstraps selected PRDs, code-only
  capabilities or a pure map. Zero PRD candidates proceeds without a confirmation
  stop; selected documents become the `requirements.yaml` document source of truth.
- [prd-twin-update](skills/prd-twin-update/SKILL.md) patches only affected nodes,
  relations and requirements.
  Document mode uses touched IDs; code-only mode derives affected capabilities from
  requirement/node evidence overlap with the diff. Pure maps have no requirement edits.

Preview skill installation from a **stable clone**, then repeat after approval:

```sh
bash /path/to/fde-toolkit/tools/prd-twin/install.sh
bash /path/to/fde-toolkit/tools/prd-twin/install.sh --yes
```

Links target `~/.claude/skills/prd-twin-{index,update}` and the corresponding
`~/.codex/skills/` directories. Use `--only claude` or `--only codex` for one runtime.
Restart the runtime to discover them. The installer refuses foreign destinations
and symlinked runtime/skills parent directories. It never replaces originals.
Keep the checkout at that path; without a CLI on PATH the skills resolve their
physical symlink source and use the checkout's locked CLI through uv.

Example requests:

```text
Use prd-twin-index with the explicit PRD list docs/product.md and docs/technical.md.
Use prd-twin-index in code-only mode to map this repository's capabilities.
Use prd-twin-index for architecture only.
Use prd-twin-update for this PR against origin/main.
```

See the [document/scope conventions](skills/prd-twin-index/references/requirements.md),
[kind catalog](skills/prd-twin-index/references/kinds.md), and
[naming rules](skills/prd-twin-index/references/naming.md). The catalog covers HTTP,
workers, serverless, frontend/mobile, CLI, library/SDK and smart-contract systems
without adding core kinds. Profile aliases always map to the closed core.

Preview removal with `bash /path/to/fde-toolkit/tools/prd-twin/install.sh --uninstall`;
after approval repeat with `--yes`. Only links exactly owned by that checkout are
removed; conflicts are preserved/reported. No backup restoration is needed because
user files are never replaced. Other skills/configuration directories remain.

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

The repository owns `.prd-twin/profile.yaml`, optional `requirements.yaml`, and
`components/<domain>.yaml`. Generated SQLite/HTML live in ignored `.prd-twin/build/`.
Every manifest file keeps `version: 1`. Unknown fields and duplicate mapping keys
are rejected; schemas are in [src/prd_twin/schemas](src/prd_twin/schemas/).

The core is closed: Deployable, Entrypoint, Component, DataStore, Queue, External,
Prompt, plus Module/Requirement on the specification side. Relations are `calls`,
`enqueues`, `consumes`, `reads`, `writes`, `runs_in`, `triggers`, `transitions`,
`realized_by`, `part_of`. Profiles map concrete kinds and relation aliases to these.
A profile cannot extend the core. `runs_in` goes from a hosted node to its Deployable;
shared-package/directory nodes have no deployment link.

Generic document records:

```yaml
version: 1
documents:
  - {id: PRD-1, title: Product requirements, path: docs/product.md}
modules:
  - {id: M-1, name: Functional requirements, document: PRD-1}
requirements:
  - id: FR-1
    module: M-1
    title: Manage items
    description: Create and update item records.
    realized_by: [app.router, app.service]
```

Generic code-only records:

```yaml
version: 1
requirements:
  - id: cap.manage-items
    source: inferred
    title: Manage items
    description: Create and update items through the public command group.
    paths: [src/commands.ts]
    realized_by: [cli.commands]
```

Use your repository's actual IDs and existing evidence paths. IDs are globally
unique and match `[A-Za-z0-9][A-Za-z0-9_.-]*`. Inferred paths are required/nonempty;
Node paths and document-requirement code paths are optional. Local paths must be
relative and stay inside the root; documents require one local path or external URI.
Document requirements must have a module linked to a document; inferred requirements
must omit module membership. Modules may omit document membership. Derived `part_of` links skip
missing membership; write realization in `requirements.yaml`, not duplicate edges.

Requirement scope defaults to `architecture`; document records also allow `ui`,
`superseded` and `gap`. Only empty architecture-scope realization warns. Inferred
records allow architecture/ui only. A scope tag or strict pass does not prove a
feature is implemented. No document/requirement records is a valid pure map.

## Validation and outputs

All commands accept `--root` (default current directory). `build`, `view` and export
validate before generating. Exit codes: 0 success, 1 manifest errors (or warnings
under `check --strict`), 2 usage/I/O failures. Unknown profile kinds, duplicate IDs,
dangling references and missing/escaping evidence paths are errors; uncovered
architecture requirements, orphan nodes and ambiguous deployments warn.

`build` writes `.prd-twin/build/twin.sqlite` atomically in one transaction.
Tables include nullable module/document membership, requirement source and
`requirement_path` evidence. YAML remains authoritative; views do not depend on an
existing index. Rebuilds are repeatable and do not contain timestamps.

HTML embeds escaped data and uses `textContent` for manifest strings. Its pinned
runtime is Cytoscape 3.30.4 from jsDelivr with SHA-384 SRI, so opening the view needs
network access. No server, real data or credentials are required. Default build
outputs get an ignore file; custom output paths are your responsibility to ignore.

From the toolkit root:

```sh
make prd-twin-test prd-twin-test-install prd-twin-check
make -C tools/prd-twin view-fixture export-fixture
```

From the module directory:

```sh
make test test-install check-fixture
uv run --locked --python 3.9 python -m unittest discover -s tests -v
uv run --with playwright python tests/browser_smoke.py
```

The [neutral acceptance fixtures](tests/fixtures/README.md) cover document, inferred
and pure-map modes, validation, nullable indexing, HTML escaping, filtered Mermaid,
shared ownership and minimal updates. The large graph fixture checks 1,027 nodes /
4,400 edges. The installer always tests with fake HOME. The module CI runs on
Python 3.9 and 3.14 with [path filters](../../.github/workflows/prd-twin.yml).
Run browser_smoke manually when the projection or view behavior changes. It uses
an installed Chrome browser and transient Playwright, never installs a browser,
and accepts `--screenshots /path/to/private-output` for visual evidence.

The privacy scan covers all module paths/text, checks generic-ID conventions, and
reads additional private terms only from `PRD_TWIN_PRIVATE_TERMS` (comma-separated).
Do not commit a private term list, evaluation repository names or outputs.

## Manual evaluation

Use **any repo you choose**: one with a PRD and one without. Make fresh disposable
clones; never install into real HOME for an evaluation. Run `prd-twin-index` with
an explicit document list or code-only, then `check --strict` and `view`.
Score deployable/package/contract boundaries against evidence, Entrypoint coverage,
Components per owner and grouping, requirement counts per document, capability
count/evidence, plumbing leakage, gaps and coverage limitations.
Repeat on a fresh clone and compare ID sets, not descriptive wording. Run
`prd-twin-update` against a past merged PR and verify scoped edits and unchanged
unrelated YAML. Keep the clones, `.prd-twin/` and results local; never commit them
or name the evaluated repositories in public docs.
