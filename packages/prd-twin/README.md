# PRD Twin

Map selected PRD requirements or code-inferred capabilities to a versioned
architecture graph. YAML is the source of truth; the CLI validates it and produces
an interactive HTML graph and a disposable SQLite index.
The agent skills analyze repository evidence. The CLI is not a code-discovery engine.

## Run

### Install a release

Requires Python 3.9+ with `python3` on PATH to extract the archive,
[uv](https://docs.astral.sh/uv/), Git, curl and Bash.
No toolkit clone is needed. Preview the latest stable `prd-twin-vX.Y.Z` tag:

```sh
curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash
```

Review the CLI command and skill destinations. After approval, repeat with `--yes`:

```sh
curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash -s -- --yes
prd-twin --version
prd-twin check --root /path/to/repo --strict
prd-twin build --root /path/to/repo
prd-twin view --root /path/to/repo
```

The installer resolves package tags independently of GitHub's Latest release.
It installs the CLI with `uv tool install --force
"git+https://github.com/robertodf99/fde-toolkit@prd-twin-vX.Y.Z#subdirectory=packages/prd-twin"`
and copies both skills from that tag. `--force` replaces an existing PRD Twin CLI,
including a checkout installation. Git installs resolve dependencies from the
package requirements; they do not use `uv.lock`.

Pass `--version 0.10.0` (or `PRD_TWIN_VERSION=0.10.0` on the Bash invocation) to
pin a release. `--only claude` or `--only codex` limits skill copies; the CLI is
always installed. Re-run the installer to upgrade. Preview removal, then repeat
with `--yes` after approval:

```sh
curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/prd-twin/install.sh | bash -s -- --uninstall
```

Removal deletes unchanged owned copies. Without `--only`, it also uninstalls the
CLI when uv is on PATH and `uv tool list` shows `prd-twin`. With `--only`, the
shared CLI is retained. If uv is absent, the CLI step is reported as skipped and
the owned copies are still removed. Project `.prd-twin/` manifests remain in
their repositories.
See [CHANGELOG.md](CHANGELOG.md) for version changes and compatibility notes.

### From a checkout

Contributors can use the locked CLI directly:

```sh
uv run --project packages/prd-twin --locked prd-twin check --root /path/to/repo --strict
uv run --project packages/prd-twin --locked prd-twin build --root /path/to/repo
uv run --project packages/prd-twin --locked prd-twin view --root /path/to/repo
```

Open the printed HTML path to explore the offline knowledge graph. Search by
name, ID or technology, filter kinds and relations, and select nodes for context.
The generated SQLite schema is version 4 and is rebuilt, not migrated.

To install the CLI from a stable checkout, after approval:

```sh
uv tool install --from /path/to/fde-toolkit/packages/prd-twin prd-twin
```

Remove that CLI with `uv tool uninstall prd-twin`. The project-local `.venv/` is separate.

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

The skill builds architecture first, then groups feature prose, Entrypoint groups
and SDK exports into cohesive capabilities. It merges CRUD and
excludes operational/development plumbing. It targets roughly one capability per
entry group, tens per repo at most, with counts and exceptions reported.

Node cards show type, optional technology, name and description, plus domain and product area membership for architecture nodes; titles and prose follow the shared [writing rule](skills/prd-twin-index/references/naming.md#descriptions).
A gap is a separate document-requirement classification, not an inferred capability.

## Mapping granularity

For Entrypoint grouping, including frontend/mobile routes, see the
[catalog rules](skills/prd-twin-index/references/kinds.md#stack-guidance).

Document records preserve explicit IDs; without IDs, one lowest feature section
becomes one record summarizing its bullets, must/shall sentences and acceptance
criteria. Target tens per document and report counts/exceptions. Before marking
gap, search existing names/evidence for a Component or qualifying Entrypoint;
a link describes architecture, not proof of every acceptance condition. Every
realization link may target only a Component or Entrypoint core and needs a
code-path citation in the bootstrap report. Include an Entrypoint only for the
required trigger/intake (or an inferred capability's exposure chain).
DataStore, Queue, External, Prompt and Deployable nodes never realize requirements;
their role is expressed by the realizing component's `calls`, `reads`, `writes`,
`enqueues`, `consumes` and `runs_in` relations. When only a store, queue or external
is evidenced, link the component that writes, enqueues/consumes or calls it;
without evidenced realizing logic, mark a document requirement as gap. Modules group sibling
unlabelled sections under their parent heading. Explicit IDs lead their item or
ID column and are followed by `:` or whitespace, not merely mentioned mid-text. Report
inaccessible documents separately from omitted readable sections as limitations.
See the [requirement rules](skills/prd-twin-index/references/requirements.md).

Map one Component per eligible top-level area under the most specific conventional code root, descending through single directories with no eligible files; see the [rules](skills/prd-twin-index/references/kinds.md#component-service-areas).
Loose root modules use the longest matching area slug; unmatched files join `core/` only when it is an area, otherwise `<domain>.core`.
Use `<domain>.<area-slug>` IDs (kind suffix on collisions), area names and behavioral descriptions.
Area paths list the directory plus matched loose root files in bytewise order; root-only core lists loose files.
New files in an area need no edit; new areas add nodes; loose files join an area or core.
Preserve existing per-file IDs and propose any collapse instead of applying it.

Unused infrastructure declarations are reported, not
nodes. Published libraries/SDKs retain their library boundary and hosted public_api
facade; private packages belong to their one consumer or a shared domain without
`runs_in` for several consumers.
Publication needs publishConfig/release/registry evidence; exports alone does not
establish it, and `private: true` means private.
See the [catalog](skills/prd-twin-index/references/kinds.md).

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
The CLI never fetches URIs. The view's node details show document source/revision,
linking only HTTP(S) sources; SQLite stores URI/revision as nullable columns in
schema version 4 (rebuild existing indexes with a compatible toolkit checkout).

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

Release installation copies both skills to `~/.claude/skills/prd-twin-{index,update}`
and the corresponding `~/.codex/skills/` directories. Use `--only claude` or
`--only codex` for one runtime. Restart the runtime to discover them.
Each copy has a `.prd-twin-install` marker containing the release tag and SHA-256
hashes of all installed files. Re-running the installer preserves identical copies
and stages upgrades beside the destination, restoring the previous copy if the
replacement fails. Edited or extra files make a copy non-owned: the whole run is
refused before changes. Foreign destinations and symlinked runtime/skills parent
directories are also refused. User files are never replaced.

For contributors, preview skill links from a **stable checkout**, then repeat
after approval (add `--release` to this script to select release copies instead):

```sh
bash /path/to/fde-toolkit/packages/prd-twin/install.sh
bash /path/to/fde-toolkit/packages/prd-twin/install.sh --yes
```

Keep the checkout at that path. Without a CLI on PATH, symlink installs can use
the checkout's locked CLI through uv. Copied release skills stop and report a
missing CLI. The two installation modes refuse each other's destinations;
remove the previous mode with its own `--uninstall` before switching.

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
workers, serverless, frontend/mobile, CLI and library/SDK systems
without adding core kinds. Profile aliases always map to the closed core.

Preview removal with `bash /path/to/fde-toolkit/packages/prd-twin/install.sh --uninstall`;
after approval repeat with `--yes`. Only links exactly owned by that checkout,
including its previous package location, are removed; conflicts are preserved/reported.
No backup restoration is needed because user files are never replaced.
Other skills/configuration directories remain.

## Graph view

The prebuilt React app opens as one self-contained offline HTML file with a dark, force-directed canvas. Users do not need Node. Architecture,
documents, modules and requirements share one graph; dashed links show membership
and realization. Colours identify core kinds and relation types, and node size
reflects the visible degree range, with a uniform option.
Deployables are ordinary nodes. Labels scale with node size and suppress overlaps,
including in Always mode.

Use the docked, collapsible sidebar to search node names or technologies, or toggle
relations and kinds. Filter rows show totals, or “hidden” when disabled; press `/` to focus search.
Non-matches and their edges leave the simulation; matching nodes stay highlighted.
Adjust labels and arrows under Display.
Hover highlights neighbours; click opens the docked inspector. Overview shows
the node identity, description, kind, technology and domain where applicable.
A requirement's **Flow** tab opens in **Whole flow** mode: all step
edges are numbered and highlighted, involved nodes stand out, and the camera fits
them together. Steps sharing a node pair share one ordered number badge, including
different relation kinds and opposite directions. Highlighted edges show arrows
in their declared direction in both flow modes, even with **Arrows** off.
Short-edge badges move beside the line to leave arrowheads clear at low zoom.
Click a numbered row or **Next** to enter the step player; **Back**
and **Next** move between steps, and **Whole flow** returns to the complete view.
In step mode the camera pans without changing zoom. Everything outside the flow
or active step dims. Steps hidden by filters are muted and their edges are skipped;
they do not move the step camera. Esc, closing the inspector, selecting
another node or returning to Overview leaves the player.
Non-requirement nodes touched by visible requirement flows have a **Flows** tab
with requirement titles, IDs and touching step numbers. It shows five flows;
**Show more (N)** reveals the rest and **Show less** collapses them. Click a flow
to open its requirement at the first touching step. Nodes without flows show
Overview only. Scrolling Flow and Flows lists fade at edges with more content;
the step controls and status stay pinned and unfaded.
Drag nodes or pan the background, scroll to zoom, use
**Fit graph** to reframe, and press Esc to clear selection.

Optional product areas appear as soft, labelled clouds behind their members,
with a legend and **Show clouds** toggle under Areas. Membership flows from a
document through its modules and requirements to directly realizing nodes.
A requirement's own area overrides its document's area, including for inferred
capabilities. All requirement scopes count. Nodes realized by more than one area
stay unassigned, as do nodes with no area; shared code sits between clouds.
Area membership is shown by the canvas clouds and sidebar legend.
Clouds follow visible nodes when filtering and disappear below two visible members.
Turning clouds off restores ordinary centring forces. Without declared areas the
view and layout work as before. Areas do not change SQLite output.

## Flow chat (`view --serve`)

```sh
prd-twin view --serve --root /path/to/repo
prd-twin view --serve --agent claude --model sonnet --port 8765 --timeout 180
```

Open the printed URL and ask how part of the product works in the bottom composer.
Click the agent icon to choose Claude or ChatGPT.
Enter sends; Shift+Enter adds a line. Each question is independent and answers from
the twin graph only: nodes, relations, requirements, flows and descriptions. The
agent runs in a temporary scratch directory and receives the twin on stdin. Answers use graph entity names in a concise
summary, without code files, functions, line numbers or citations.
The card header's **History** button opens earlier answers for this browser session. An answer opens an
existing requirement's Flow tab when available, or plays its own declared steps
through the same Whole flow/step player in the inspector.
**Play flow** fits the whole flow and **Open requirement** opens its details. Close
the answer card to recover graph space. Fit and step panning reserve the visible
chat area. Esc clears the highlight. Steps outside declared twin relations are
dropped and counted; unknown requirement IDs become null. Answers describe what
the twin declares, and do not verify its implementation in application code.

The agent CLI must already be installed and logged in. Automatic selection prefers
`claude`, then `codex` on PATH.
The composer model picker shows **Claude** and **ChatGPT** (Codex). Availability is
detected at startup and checked again against that allowed set on every request.
The picker remembers a valid choice in local storage; an unavailable saved choice
falls back to `--agent`.
`--agent` sets the default and optional JSON `agent` on `/api/ask` selects an
available agent for that question; unknown or unavailable values return 400.
`--model` applies only to the default agent selected at startup; other picker agents
use their own model defaults. Omitting it uses the CLI's default. `--port 0` (the default) chooses a free port, and
`--timeout` defaults to 180 seconds. These options require `--serve`, which cannot
be combined with `--out`. Ctrl-C stops the server. The twin loads once at startup;
restart after editing its YAML. One question runs at a time; the panel explains
busy, timeout, invalid answer and access errors.

The server binds only to `127.0.0.1`. Its per-run token remains in the printed URL
so reload works; API requests send it in a header. Exact Host/Origin checks and
JSON requests prevent cross-site triggering; no CORS is enabled. Responses use
`no-referrer`, `no-store`, `nosniff` and a restrictive Content Security Policy.
Request bodies are limited to 16 KB and questions to 2,000 characters. Timed-out
agent process groups are killed, and closing the server cancels its active agent.
This is a local tool, not a remote/shared hosting service.

Claude runs with `--restricted`, `--tools ""` (no built-in tools),
`--permission-mode dontAsk --permission-prompts none`, `--strict-mcp-config`,
`--disable-slash-commands`, `--no-session-persistence` and a JSON output schema.
Codex runs with `exec -s read-only`, `--ephemeral --ignore-user-config --ignore-rules`,
`-c mcp_servers={}`, `-c approval_policy="never"`, a scratch working directory and
schema/output files. The question and twin payload go through stdin. No dangerous
bypass flags are used. Ignoring user configuration also ignores custom model/provider
defaults. Questions and the twin payload are sent to the selected agent's provider
under its existing login.
`--skip-git-repo-check` allows the temporary scratch directory, which is not a Git repository.

No Codex flag that disables MCP servers has been verified here. Connectors configured
for Codex may be available to the agent despite the read-only sandbox. Answers only
need the twin in the prompt; the prompt tells both agents to use that payload alone.

## Contributor build

Use Node 22 from `web/.nvmrc` only when changing the frontend:

```sh
cd packages/prd-twin/web
npm ci
npm run typecheck
npm test
npm run build
git diff -- ../src/prd_twin/static
```

Commit both `src/prd_twin/static/*.html` outputs with their source changes.
Vite builds separate offline and served entries: the offline bundle contains no
chat code or network calls and has `connect-src 'none'`. Both keep React's MIT
and d3's ISC license notices. CI rebuilds and rejects stale or untracked bundles;
the Python matrix and wheel checks run without Node. To try the app, rebuild,
then run `prd-twin view` or `prd-twin view --serve`; no Vite data server is needed.

See [third-party notices](THIRD_PARTY_NOTICES.md) for the served chat's agent symbol attributions.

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
areas:
  - {id: intake, name: Item intake}
documents:
  - id: PRD-1
    title: Product requirements
    description: Covers item management in the intake product area. Functional requirements group creating and updating items.
    path: docs/product.md
    area: intake
modules:
  - id: M-1
    name: Functional requirements
    description: Covers creating and updating items in the intake flow. The application router and service realize item management.
    document: PRD-1
requirements:
  - id: FR-1
    module: M-1
    title: Manage items
    description: Accept item creation and update requests through the application router and persist their records.
    realized_by: [app.router, app.service]
    flow:
      - from: app.router
        to: app.service
        kind: calls
        label: Passes the item request to the service
        paths: [src/routes/items.py]
      - from: app.service
        to: data.items
        kind: writes
        label: Persists the item record
        paths: [src/items/service.py]
```

Document/module `description` is optional, but missing values warn and fail `check --strict`.
A requirement can have one optional, nonempty ordered `flow` of steps with `from`,
`to`, profile relation `kind` and nonblank `label`. Each step must match a declared
component relation by direction and resolved core; derived links do not match.
Step evidence `paths` are optional in the schema and required by the skills.
Prefer at most 10 steps. Disconnected adjacent steps, no step touching a
`realized_by` node, and longer flows warn. See the [flow rules](skills/prd-twin-index/references/requirements.md#flows).

Generic code-only records:

```yaml
version: 1
areas:
  - {id: intake, name: Item intake}
requirements:
  - id: cap.manage-items
    source: inferred
    area: intake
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

Architecture nodes may record `technology` as one nonempty string, such as
`technology: PostgreSQL`. Omit it when unknown; absence never warns or fails strict
validation. See the [technology guidance](skills/prd-twin-index/references/kinds.md#technology).

Optional `areas` entries require unique `id` and nonempty `name`. Area IDs follow
the same pattern but have their own namespace. Documents and requirements may
reference a declared ID with `area`; modules and architecture nodes cannot.
Use explicit product areas/use cases from source content, leaving cross-cutting
documents unassigned. The CLI never derives membership from titles.

Requirement scope defaults to `architecture`; document records also allow `ui`,
`superseded` and `gap`. Empty architecture-scope realization warns, as does each
realization target whose core is not Component or Entrypoint, regardless of scope. Inferred
records allow architecture/ui only. A scope tag or strict pass does not prove a
feature is implemented. No document/requirement records is a valid pure map.

## Validation and outputs

All commands accept `--root` (default current directory). `build` and `view`
validate before generating. Exit codes: 0 success, 1 manifest errors (or warnings
under `check --strict`), 2 usage/I/O failures. Unknown profile kinds, duplicate IDs,
dangling references and missing/escaping evidence paths are errors; uncovered
architecture requirements, realization targets outside Component/Entrypoint,
documents/modules without descriptions, orphan nodes
and ambiguous deployments warn.

`build` writes `.prd-twin/build/twin.sqlite` atomically in one transaction.
Tables include nullable module/document membership, requirement source and
`requirement_path` evidence. `flow_step` stores ordered steps with 1-based positions;
`flow_step_path` stores their evidence. YAML remains authoritative; views do not
depend on an existing index. Rebuilds are repeatable and do not contain timestamps.

HTML embeds escaped data and uses `textContent` for manifest strings. Its pinned
d3-force 3.0.0 runtime is bundled from npm with its ISC notices and inlined; opening the view needs
no network access. The offline view needs no server, real data or credentials. Default build
outputs get an ignore file; custom output paths are your responsibility to ignore.

From the toolkit root:

```sh
make prd-twin-test prd-twin-test-install
```

From the package directory:

```sh
make test test-install
uv run --locked --python 3.9 python -m unittest discover -s tests -v
```

The tests exercise loading and validation, CLI/server exit and error behavior, read-only
agent commands, twin-boundary answer validation, interactive graph behavior, safe HTML generation and repeatable,
atomic SQLite builds. They use a small fictional repository in
`tests/fixtures/sample`, copied into temporary directories for mutations.
DOM and chat checks run in headless Chrome/Chromium when installed, otherwise skip.
Vitest covers graph logic, canvas geometry, answer selection and the chat API.
The installer tests use a disposable HOME. The package CI runs both test targets
on Python 3.9 and 3.14 with [path filters](../../.github/workflows/prd-twin.yml).

## Manual evaluation

Use **any repo you choose**: one with a PRD and one without. Make fresh disposable
clones; never install into real HOME for an evaluation. Run `prd-twin-index` with
an explicit document list or code-only, then `check --strict` and `view`.
Score deployable/package boundaries against evidence, Entrypoint coverage,
Components per owner and service areas, requirement counts per document, capability
count/evidence, plumbing leakage, gaps and coverage limitations.
Repeat on a fresh clone and compare ID sets, not descriptive wording. Run
`prd-twin-update` against a past merged PR and verify scoped edits and unchanged
unrelated YAML. Keep the clones, `.prd-twin/` and results local; never commit them
or name the evaluated repositories in public docs.
