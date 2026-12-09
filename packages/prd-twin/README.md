# PRD Twin

See how product requirements connect to the system that delivers them. PRD Twin
turns selected PRDs or code-inferred capabilities into a versioned architecture
graph, with an interactive view for exploring components and following flows.
It helps developers, product teams and agents build a shared picture of a repository,
whether it has a PRD or only code.

YAML is the source of truth. Agent skills discover and analyze repository evidence;
the CLI validates the map, builds a disposable SQLite index and generates the view.
The CLI does not discover architecture from code by itself.

![Full PRD Twin graph showing architecture, requirements and six product area clouds](docs/images/graph-overview.png)

*All screenshots use a fictional supplier-management demo with synthetic data.*

[Quick start](#quick-start) · [Agent skills](#agent-skills) ·
[Explore the view](#exploring-the-view) · [Manifest](#manifest) ·
[CLI reference](#cli-reference)

## Quick start

Requires **Python 3.9+** and [uv](https://docs.astral.sh/uv/). The view ships prebuilt;
opening it needs a browser, with no Node installation or network connection.
Using the skills also requires Claude Code or Codex. Flow chat additionally needs
an agent CLI already installed and logged in.

Use a stable FDE Toolkit clone; see the repository [setup guide](../../INSTALL.md)
for cloning and prerequisites. Keep that checkout in place while its skills are linked.

### 1. Install the CLI and skills

Preview the skill links first:

```sh
bash /path/to/fde-toolkit/packages/prd-twin/install.sh
```

After reviewing the plan and approving installation:

```sh
uv tool install --from /path/to/fde-toolkit/packages/prd-twin prd-twin
bash /path/to/fde-toolkit/packages/prd-twin/install.sh --yes
```

The installer links `prd-twin-index` and `prd-twin-update` into
`~/.claude/skills/` and `~/.codex/skills/`. Add `--only claude` or `--only codex`
to select one runtime. Restart the runtime to discover them.

The CLI installation is optional: the commands below run the checkout's locked
CLI through uv. If `prd-twin` is absent from PATH, the skills resolve their physical
symlink source and use that same locked CLI. The skill installer refuses foreign
destinations and symlinked runtime/skills parent directories, never replaces
originals, and repairs owned links into this checkout's previous package location.

### 2. Create a twin in the target repository

Open a **clean** target repository in Claude Code or Codex and ask:

```text
Use prd-twin-index with the explicit PRD list docs/product.md and docs/technical.md.
```

Replace those paths with tracked PRDs in that repository. Without a PRD, ask:

```text
Use prd-twin-index in code-only mode to map this repository's capabilities.
```

The skill writes a reviewable `.prd-twin/` from evidence. If that directory already
exists, use `prd-twin-update` instead. For a map without requirements, ask
`Use prd-twin-index for architecture only.`

### 3. Validate and open it

From the FDE Toolkit checkout, pointing `--root` at the target repository:

```sh
uv run --project packages/prd-twin --locked prd-twin check --root /path/to/repo --strict
uv run --project packages/prd-twin --locked prd-twin build --root /path/to/repo
uv run --project packages/prd-twin --locked prd-twin view --serve --root /path/to/repo
```

Open the full printed loopback URL in a browser; keep the server running for flow
chat. The skills start it in the background and leave it running. With the CLI
installed, the equivalent commands are `prd-twin check --root /path/to/repo --strict`,
`prd-twin build --root /path/to/repo` and `prd-twin view --serve --root /path/to/repo`.
For offline or CI use, `prd-twin view --root /path/to/repo` writes a static HTML file.

## How it works

1. **Keep the map in YAML.** Commit `.prd-twin/profile.yaml`,
   `components/<domain>.yaml` and optional `requirements.yaml` with the project.
   The profile names the concrete kinds used by that repository; component files
   declare architecture and relations; requirements link product intent to code.
2. **Check the evidence.** `prd-twin check --strict` validates the manifest,
   references and local evidence paths, treating warnings as failures.
   It checks the declared map; passing does not prove a feature is implemented.
3. **Build the index.** `prd-twin build` atomically writes
   `.prd-twin/build/twin.sqlite` in one transaction. Rebuilds are repeatable and
   contain no timestamps. The database is derived, never edited or migrated.
4. **Explore the view.** `prd-twin view --serve` validates YAML and serves the graph
   with local flow chat at the printed tokenized loopback URL. It reads YAML
   directly and needs no existing SQLite index. For offline or CI use,
   `prd-twin view` writes `.prd-twin/build/twin.html`.

Default outputs live in `.prd-twin/build/`, which gets an ignore file. Custom
`--out` paths are your responsibility to ignore. The SQLite schema is version 4:
nullable document/module membership, requirement source and `requirement_path`
evidence are indexed; `flow_step` stores ordered steps at 1-based positions and
`flow_step_path` stores their evidence. Product areas affect HTML only.

## Agent skills

Use [prd-twin-index](skills/prd-twin-index/SKILL.md) once to bootstrap, then
[prd-twin-update](skills/prd-twin-update/SKILL.md) during feature PRs. Both work in
Claude Code and Codex.

| Mode | What goes into the twin |
| --- | --- |
| Documents | Selected `documents`, their modules and requirements; source defaults to `document`. |
| Code-only | No documents/modules; capabilities use `source: inferred`, evidence paths and `cap.<slug>` IDs. |
| Architecture only | No requirements; omit `requirements.yaml` or give it only `version: 1`. |

Bootstrap proceeds code-only when no PRD candidates exist. When candidates exist,
it proposes their paths and reasons, then waits for confirmation, offering
**none: code-only**. An explicit list/globs bypasses that question. Inference
alongside selected documents requires an explicit mixed-mode request.
Inferred capabilities describe observed behavior, never invented intent or missing
features. A gap is a document-requirement classification, not an inferred capability.

After changing a feature, ask the agent to update its twin in the same PR:

```text
Use prd-twin-update for this PR against origin/main, affecting requirement FR-1.
```

The update skill patches only affected nodes, relations and requirements.
Document mode uses touched IDs; code-only mode derives affected capabilities from
requirement/node evidence overlap with the diff. Pure maps have no requirement
edits. It also backfills product areas when requirements exist without them.
Review the YAML diff, run `check --strict`, then open `view --serve`.

See [mapping conventions](#mapping-conventions) for granularity and
[external PRDs](#external-prds) for cloud or synced sources.

## Exploring the view

The view is one self-contained HTML file with a dark, force-directed canvas.
Architecture, documents, modules and requirements share a graph. Dashed/dotted
links show membership and realization; colours distinguish core kinds and relation
types. Deployables are ordinary nodes. Node size reflects visible degree, with a
**Uniform** option under **Sizing**. Labels scale with node size and suppress
overlaps, including in **Always** mode.

### Search and filters

Press `/` to focus search, then enter a node name, ID or technology. Toggle kinds
under **Nodes** and relation types under **Edges** in the collapsible sidebar.
Rows show totals, or “hidden” when disabled. Non-matching nodes and their edges
leave the simulation; matches stay highlighted. Use **Display** to adjust labels
and arrows.

![Search for invoice narrowing the graph to matching nodes and their connecting edges](docs/images/search.png)

Drag nodes to move them, pan the background, scroll to zoom, and use **Fit graph**
to reframe. Hover highlights neighbours; click a node to open its inspector.
Press Esc to clear selection.

### Node cards

**Overview** shows the node's name, description, kind, optional technology and
domain where applicable. Titles and descriptions follow the shared
[writing rule](skills/prd-twin-index/references/naming.md#descriptions).

![Selected invoicing Component with its description, kind and domain in the Overview card](docs/images/component-card.png)

Non-requirement nodes touched by visible requirement flows also have a **Flows**
tab listing requirement titles, IDs and touching step numbers. It shows five flows;
**Show more (N)** reveals the rest, and **Show less** collapses them. Click a flow
to open its requirement at the first touching step. Nodes without flows show
Overview only.

### Product areas

The skills require product areas whenever a twin has requirements or inferred
capabilities, using source wording and reporting evidence for each area. Cross-cutting
requirements stay unassigned. Architecture-only twins have no requirements, so areas
do not apply. Source precedence and membership follow the shared
[product-area rules](skills/prd-twin-index/references/requirements.md#product-areas).

Areas appear as soft, labelled clouds behind their members,
with a legend and **Show clouds** toggle under **Areas**. Membership flows from a
document through its modules and requirements to directly realizing nodes.
A requirement's own area overrides its document's area, including for inferred
capabilities. All requirement scopes count. Nodes realized by more than one area,
or by none, stay unassigned; shared code sits between clouds.

The clouds and sidebar legend show membership. Clouds follow visible nodes when
filtering and disappear below two visible members. Turning them off restores
ordinary centring forces. The schema still accepts twins without areas.

### Follow a requirement flow

Select a requirement with a declared flow and open its **Flow** tab. For example,
the demo's `UC6-FR-001` follows supplier invoice upload through extraction,
matching and approved ERP posting:

![Flow tab for UC6-FR-001 showing the whole ten-step supplier invoice flow and numbered graph edges](docs/images/requirement-flow.png)

The tab opens in **Whole flow** mode: all step edges are numbered and highlighted,
involved nodes stand out, and the camera fits them together. Steps sharing a node
pair share one ordered number badge, including different relation kinds and
opposite directions. Highlighted edges show arrows in their declared direction
even with **Arrows** off; short-edge badges move beside the line to leave
arrowheads clear at low zoom.

Click a numbered row or **Next** to enter the step player. **Back** and **Next**
move between steps; **Whole flow** returns to the complete view. In step mode the
camera pans without changing zoom, and everything outside the active step dims.
Steps hidden by filters are muted, their edges are skipped, and they do not move
the step camera. Esc, closing the inspector, selecting another node or returning
to Overview leaves the player. Flow and Flows lists fade at edges with more
content; controls and status stay pinned and unfaded.

## Flow chat (`view --serve`)

```sh
prd-twin view --serve --root /path/to/repo
prd-twin view --serve --root /path/to/repo --agent claude --model sonnet --port 0 --timeout 180
```

Open the printed URL and ask how part of the product works in the bottom composer.
Click the agent icon to choose Claude or ChatGPT.
Enter sends; Shift+Enter adds a line. Each question is independent and answers from
the twin graph only: nodes, relations, requirements, flows and descriptions. The
agent runs in a temporary scratch directory and receives the twin on stdin.
Answers use graph entity names in a concise summary, without code files, functions,
line numbers or citations.
The card header's **History** button opens earlier answers for this browser
session. An answer opens an existing requirement's Flow tab when available, or
plays its own declared steps
through the same Whole flow/step player in the inspector.
**Play flow** fits the whole flow and **Open requirement** opens its details. Close
the answer card to recover graph space. Fit and step panning reserve the visible
chat area. Esc clears the highlight. Steps outside declared twin relations are
dropped and counted; unknown requirement IDs become null. Answers describe what
the twin declares, and do not verify its implementation in application code.

![Flow chat answering how a supplier invoice reaches the ERP, with its requirement flow highlighted](docs/images/flow-chat.png)

*Illustrative answer from a deterministic fixture using the demo's declared flow;
no provider login was used to capture this screenshot.*

### Agent selection and server lifecycle

The agent CLI must already be installed and logged in. Automatic selection prefers
`claude`, then `codex` on PATH.
The composer model picker shows **Claude** and **ChatGPT** (Codex). Availability is
detected at startup and checked again against that allowed set on every request.
The picker remembers a valid choice in local storage; an unavailable saved choice
falls back to `--agent`.
`--agent` sets the default and optional JSON `agent` on `/api/ask` selects an
available agent for that question; unknown or unavailable values return 400.
`--model` applies only to the default agent selected at startup; other picker agents
use their own model defaults. Omitting it uses the CLI's default. `--port 0`
(the default) chooses a free port, and `--timeout` defaults to 180 seconds. These options require `--serve`, which cannot
be combined with `--out`. Ctrl-C stops the server. The twin loads once at startup;
restart after editing its YAML. One question runs at a time; the panel explains
busy, timeout, invalid answer and access errors.

### Security model

The server binds only to `127.0.0.1`. Its per-run token remains in the printed URL
so reload works. Keep that URL private. API requests send the token in a header.
Exact Host/Origin checks and JSON requests prevent cross-site triggering; no CORS is enabled. Responses use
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

## Manifest

The repository owns `.prd-twin/profile.yaml`, optional `requirements.yaml`, and
`components/<domain>.yaml`. Generated SQLite/HTML live in ignored `.prd-twin/build/`.
Every manifest file keeps `version: 1`. Unknown fields and duplicate mapping keys
are rejected; schemas are in [src/prd_twin/schemas](src/prd_twin/schemas/).
For profile syntax, start with the [profile template](skills/prd-twin-index/references/profile.yaml);
the [sample manifest](tests/fixtures/sample/.prd-twin/) shows all three file types together.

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
Architecture-node paths and document-requirement code paths are optional. Local paths must be
relative and stay inside the root; documents require one local path or external URI.
Document requirements must have a module linked to a document; inferred requirements
must omit module membership. Modules may omit document membership. Derived `part_of` links skip
missing membership; write realization in `requirements.yaml`, not duplicate edges.

Architecture nodes may record `technology` as one nonempty string, such as
`technology: PostgreSQL`. Omit it when unknown; absence never warns or fails strict
validation. See the [technology guidance](skills/prd-twin-index/references/kinds.md#technology).

The schema's optional `areas` entries require unique `id` and nonempty `name`.
Area IDs follow the same pattern but have their own namespace. Documents and requirements may
reference a declared ID with `area`; modules and architecture nodes cannot.
The skills require areas and evidenced membership as described under
[Product areas](#product-areas); the CLI never derives membership from titles.

Requirement scope defaults to `architecture`; document records also allow `ui`,
`superseded` and `gap`. Empty architecture-scope realization warns, as does each
realization target whose core is not Component or Entrypoint, regardless of scope. Inferred
records allow architecture/ui only. A scope tag or strict pass does not prove a
feature is implemented. No document/requirement records is a valid pure map.

## Mapping conventions

The skills keep maps small enough to review. These rules apply across HTTP,
workers, serverless, frontend/mobile, CLI and library/SDK systems; profile aliases
always map to the closed core.

| Mapping decision | Rule and detailed reference |
| --- | --- |
| Document records | Preserve explicit IDs. Without IDs, make one record per lowest feature section, summarizing bullets, must/shall sentences and acceptance criteria; group sibling sections into modules. Target tens of records per document and report exceptions. [Requirement and ID rules](skills/prd-twin-index/references/requirements.md#common-prd-structure). |
| Inferred capabilities | Build architecture first, then group feature prose, Entrypoint groups and SDK exports into cohesive capabilities. Merge CRUD, exclude operational/development plumbing, and target roughly one capability per entry group, tens per repo at most. [Code-only procedure](skills/prd-twin-index/SKILL.md#2b-capabilities-from-code). |
| Product areas | Required by the skills for document requirements and inferred capabilities, using source-grounded names and membership. Cross-cutting requirements stay unassigned; architecture-only maps have no areas. [Product-area rules](skills/prd-twin-index/references/requirements.md#product-areas). |
| Components | Map one eligible Component per top-level service area under the most specific conventional code root, descending through lone directories without eligible files. [Service-area rules](skills/prd-twin-index/references/kinds.md#component-service-areas) define loose-file matching, core fallback, IDs, ordered evidence paths and incremental changes. Preserve existing per-file IDs and propose any collapse. |
| Entrypoints | Group routes and handlers at their meaningful intake boundary, including frontend/mobile groups. [Stack guidance](skills/prd-twin-index/references/kinds.md#stack-guidance). |
| Realization | Link only directly realizing Component or qualifying Entrypoint cores, with a code-path citation per link in the bootstrap report. Include an Entrypoint for the required trigger/intake or an inferred capability's exposure chain. Before marking a document gap, search names/evidence for realizing logic. [Realization rules](skills/prd-twin-index/SKILL.md#5-realization). |
| Resources | DataStore, Queue, External, Prompt and Deployable never realize requirements. Express their role through the realizing component's `calls`, `reads`, `writes`, `enqueues`, `consumes` and `runs_in`. If only a resource is evidenced, find its calling/writing/consuming logic or report a document gap. [Kind catalog](skills/prd-twin-index/references/kinds.md). |
| Package boundaries | Report unused infrastructure declarations without making nodes. Published libraries/SDKs keep their library boundary and hosted `public_api` facade; publication needs publishConfig/release/registry evidence, not exports alone. `private: true` means private; one-consumer packages belong to that consumer, shared ones to a shared domain without `runs_in`. [Package rules](skills/prd-twin-index/references/kinds.md#package-boundaries). |

Code takes precedence over prose for architecture. Report mismatches, including
pinned versions differing from in-repo source; use tracked sources for generated
artifacts absent in a fresh clone, not stale comments. Guides, marketing and
platform prerequisites are not PRDs. Report inaccessible documents separately
from omitted readable sections as coverage limitations.

Use kebab-case for CamelCase names and prefer public export names for SDK entry
IDs; see [naming rules](skills/prd-twin-index/references/naming.md). Staged checks
may exit non-zero with `Unknown relation endpoint` until later domains are
written. Resolve every such diagnostic before the final strict gate. A realization
link describes architecture, not proof of every acceptance condition.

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
The CLI never fetches URIs. SQLite stores URI/revision as nullable columns in
schema version 4 (rebuild existing indexes with a compatible toolkit checkout).

Update refetches only documents whose requirements are affected, or on request.
A changed revision is reported as **document revised**; re-extraction/revision
changes need a request. Unreachable connectors leave records unchanged. See
[the external-document rules](skills/prd-twin-index/references/requirements.md#external-prds).

## CLI reference

All commands accept `--root PATH`, defaulting to the current directory.
`build` and `view` validate before generating. Use `prd-twin --help` or
`prd-twin <command> --help` for usage.

| Command | Options | Result |
| --- | --- | --- |
| `prd-twin check` | `--root PATH`, `--strict` | Validate YAML and evidence paths; strict mode treats warnings as failures. |
| `prd-twin build` | `--root PATH`, `--out PATH` | Rebuild SQLite; default `.prd-twin/build/twin.sqlite`. |
| `prd-twin view` | `--root PATH`, `--out PATH` | Write offline HTML; default `.prd-twin/build/twin.html`. |
| `prd-twin view --serve` | `--root PATH`, `--agent claude\|codex`, `--model NAME`, `--port N`, `--timeout SECONDS` | Serve loopback-only HTML with flow chat; defaults to a free port, 180 seconds and automatic agent selection. |

`--agent`, `--model`, `--port` and `--timeout` require `--serve`, which cannot be
combined with `--out`. Port must be 0–65535 (`0` chooses a free port); timeout must
be positive and finite, and model must be nonblank. There is no `export` command.

| Exit code | Meaning |
| --- | --- |
| `0` | Success. |
| `1` | Manifest errors, or warnings under `check --strict`. |
| `2` | Usage or I/O failure, including a missing profile file. |

Unknown profile kinds, duplicate IDs, dangling references and missing/escaping
evidence paths are errors. Uncovered architecture requirements, realization
targets outside Component/Entrypoint, missing document/module descriptions,
orphan nodes and ambiguous deployments warn. Flow continuity, realization contact
and length can also warn; see [flow validation](skills/prd-twin-index/references/requirements.md#flows).

## CI

Add `check --strict` to feature PRs so changes to code and `.prd-twin/` are checked
together. Pin a **reviewed full toolkit commit SHA**, then run its locked CLI:

```sh
uv run --project toolkit/packages/prd-twin --locked prd-twin check --root project --strict
```

Here `toolkit` and `project` are separate CI checkouts. The
[example GitHub Actions gate](skills/prd-twin-update/references/ci.md) includes
checkout paths, pinned actions and uv setup. Update the toolkit SHA in a reviewed
PR. The gate validates the manifest and evidence paths; run the update skill in
the feature PR to keep semantic links current. No generated HTML/SQLite is required,
and the gate does not infer a graph or prove implementation.

## Development and tests

From the toolkit root:

```sh
make prd-twin-test prd-twin-test-install
```

Or from the package directory:

```sh
cd packages/prd-twin
make test test-install
uv run --locked --python 3.9 python -m unittest discover -s tests -v
```

Tests exercise loading and validation, CLI/server exit and error behavior,
read-only agent commands, twin-boundary answer validation, interactive graph
behavior, safe HTML generation and repeatable, atomic SQLite builds. They use a
small [fictional repository](tests/fixtures/sample), copied into temporary
directories for mutations. DOM and chat checks run in headless Chrome/Chromium
when installed, otherwise skip. Installer tests use a disposable HOME.

### Frontend contributions

Use Node 22 from [web/.nvmrc](web/.nvmrc) only when changing the frontend:

```sh
cd packages/prd-twin/web
npm ci
npm run typecheck
npm test
npm run build
git diff -- ../src/prd_twin/static
```

Vitest covers graph logic, canvas geometry, answer selection and the chat API.
Commit both `src/prd_twin/static/*.html` outputs with their source changes.
Vite builds separate offline and served entries: the offline bundle contains no
chat code or network calls and has `connect-src 'none'`. Rebuild, then use
`prd-twin view` or `prd-twin view --serve` to try it; no Vite data server is needed.

HTML embeds escaped data and renders manifest strings safely as text. The pinned
d3-force 3.0.0 runtime is bundled from npm and inlined. The offline view needs no
server, real data or credentials. Both bundles keep React's MIT and d3's ISC
license notices.

The [package CI](../../.github/workflows/prd-twin.yml) uses package path filters,
runs both Python test targets on 3.9 and 3.14, and checks the wheel's prebuilt
views without Node. Its frontend job rebuilds and rejects stale or untracked
bundles.

### Manual evaluation

Use any repositories you choose: one with a PRD and one without. Make fresh
disposable clones; never install into real HOME for an evaluation. Run
`prd-twin-index` with an explicit document list or code-only, then `check --strict`
and `view --serve`. Score deployable/package boundaries against evidence, Entrypoint
coverage, Components per owner and service areas, requirement counts per document,
capability count/evidence, plumbing leakage, gaps and coverage limitations.

Repeat on a fresh clone and compare ID sets, not descriptive wording. Run
`prd-twin-update` against a past merged PR and verify scoped edits and unchanged
unrelated YAML. Keep clones, `.prd-twin/` and results local; never commit them or
name evaluated repositories in public docs.

## Upgrading

Keep manifest `version: 1`. Pin a reviewed toolkit commit new enough for the
fields in use; older CLIs reject fields they do not recognize. Rebuild derived
SQLite indexes rather than migrating them; the current schema is **4**.

| Version | Change and action for existing twins |
| --- | --- |
| 0.2.0 | Requirement source/evidence and optional membership. Use a reviewed 0.2.0-or-newer toolkit commit in CI for these fields. |
| 0.3.0 | Schema support for product `areas`/`area` for HTML clouds; requires 0.3.0 or newer. The skills require them for twins with requirements. |
| 0.4.0 | Optional document/module descriptions; missing values warn. Update the pin to 0.4.0 or newer and backfill descriptions in the same change; `check --strict` fails until backfilled. |
| 0.5.0 | Every `realized_by` target outside Component/Entrypoint warns, including inferred capabilities. Link realizing logic and retain resource interactions in component relations; strict checks fail until corrected. |
| 0.6.0 | Removed `export` and its flags. Update scripts to use `view`, the only diagram output. |
| 0.7.0 | Optional node `technology`; requires 0.7.0 or newer. |
| 0.8.0 | Optional requirement `flow` and Flow tab; requires 0.8.0 or newer. Rebuild SQLite for schema 4 and its flow tables. |
| 0.9.0 | Prebuilt React view and local read-only flow chat. Existing YAML and SQLite formats are unchanged. |

## Uninstall

Preview skill removal from the same stable checkout:

```sh
bash /path/to/fde-toolkit/packages/prd-twin/install.sh --uninstall
```

After reviewing and approving the plan:

```sh
bash /path/to/fde-toolkit/packages/prd-twin/install.sh --uninstall --yes
uv tool uninstall prd-twin
```

Only links exactly owned by that checkout, including its previous package
location, are removed. Foreign links/files, including links from a moved checkout,
are preserved and reported; resolve conflicts before retrying. No backup
restoration is needed because user files are never replaced. Other skills and
configuration directories remain, as do each project's `.prd-twin/` manifests.
The project-local `.venv/` is separate from the installed CLI.

## License and notices

PRD Twin is part of FDE Toolkit, released under the [MIT license](../../LICENSE).
See [third-party notices](THIRD_PARTY_NOTICES.md) for the served chat's agent symbol
attributions and trademark information. React and d3 license notices are retained
in the prebuilt HTML bundles.
