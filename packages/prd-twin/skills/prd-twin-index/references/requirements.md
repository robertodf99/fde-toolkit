# Document selection and requirement scope

The selected PRD list is a deliberate boundary, not the result of extracting
requirements from every Markdown file. During discovery, inspect enough content
to propose paths with one-line reasons. Drafts, notes, ADRs and READMEs are excluded
by default; include them in the proposal when they actually state requirements.
Linked technical evidence may inform the graph without becoming another PRD.
Current-feature guides and marketing descriptions contain no requirement items and
are capability evidence, not PRDs. A "Technical requirements" or prerequisites
section listing tools/platforms is not a PRD either; none triggers confirmation.

When candidates exist without caller-supplied paths/globs, stop after the proposal and ask for human
confirmation. Do not extract requirements, allocate IDs or write `.prd-twin/`
until the answer arrives. An explicit list or globs already authorizes that
selection; expand repo-relative Git pathspecs over tracked files, sort and
deduplicate, and proceed without asking. Respect explicit selection even when
discovery would otherwise exclude a document. Report unreadable/missing paths
and unmatched globs instead of silently changing the list. Drop and report
non-document or credential/runtime-data matches without reading sensitive files;
if no eligible documents remain, stop.

`requirements.yaml` → `documents` must contain exactly the confirmed/explicit
eligible paths/URIs, one unique document ID per source. Incremental work uses those records as
the source of truth. Do not rediscover extra documents for an ordinary feature
PR. Add only a clearly identifiable PR-added PRD/spec or an explicitly requested
document; report ambiguous additions as candidates for the human.
A rename updates the existing document path and keeps its ID. A previously
unindexed document merely discovered or modified by the PR is a reported candidate,
not permission to add it. Requirements added to an already selected PRD remain
within that document, without creating a new document identity.

## Product areas

Declare `areas: [{id: intake, name: Item intake}]` in `requirements.yaml` whenever
the twin has document requirements or inferred capabilities. Architecture-only
twins have no requirements: report product areas as not applicable.
IDs use the ordinary ID pattern in their own namespace; names must be nonempty.
An `area: intake` on a document assigns its modules and requirements.
A requirement's own `area` overrides its document's; inferred capabilities set
`area` directly. There is no null override to clear inherited membership. Do not put
`area` on modules or architecture nodes. Undeclared and duplicate area IDs
are errors. These fields remain optional in the schema; the skills require them
as above. Require PRD Twin 0.3.0 or a compatible schema; keep manifest `version: 1`.

Ground areas in sources, in this order:

1. Explicitly named product areas, use cases, screen groups or feature groups.
2. Otherwise, the documents' top-level feature sections.
3. In code-only mode, the main user-facing feature groups, such as frontend route
   groups or Entrypoint groups.

Use source wording for names. Titles are hints to verify against content, never
automatic prefix rules. Never fabricate unsupported areas; report missing evidence
as a coverage limitation. Assign a document only when all its requirements belong
to one area; otherwise leave it unassigned and assign each area-specific requirement
individually. Leave cross-cutting requirements/capabilities unassigned. Report
each area's source section or code path/group, area counts and unassigned
documents/requirements/capabilities with reasons.

HTML membership propagates through requirements to directly realizing nodes,
counting all scopes including superseded and gap. A node collecting more than one
area, or none, belongs to no cloud. Modules do not inherit from requirements.
Areas affect only the HTML view, not SQLite.

## External PRDs

### Files on disk and synced folders

A caller may select any local file or folder outside the repo, including synced
Google Drive for desktop, OneDrive, Dropbox or Box Drive folders. Real files have
content: read `.md`/`.txt` directly; read `.docx`/`.pdf`/`.odt` only with a text
extractor already installed (e.g. pandoc or pdftotext), never install one. If none
is installed, use the source's MCP connector when available and able to identify
that file; otherwise report and skip the file as a coverage limitation.

Native cloud `.gdoc`/`.gsheet`/`.gslides` files are JSON stubs, not content.
Project only their `doc_id` field with an available local JSON reader; do not
print/use/retain account/email fields. Fetch content by that id through the source
connector; missing connector/authentication means STOP/report. Record the cloud
URL, e.g. `https://docs.google.com/document/d/FAKE_PRD_ID/edit` for a `.gdoc`.
Use the corresponding spreadsheets/presentation URL for the other Google stubs.

Never record absolute local paths in manifests or reports; roots are transient
tool inputs only. For a disk-read file use its cloud URL when known, otherwise a
mount-independent `<provider>:<path>` below the synced root or caller-given folder:
`gdrive:Shared drives/Product/prd.md`, `onedrive:Specs/prd.docx`,
`dropbox:Product/prd.pdf`, `box:Product/prd.odt`, or `local:specs/prd.md`.
Use the provider established by caller/sync-root context, otherwise `local`;
never guess a cloud URL from a filename. For a single file without a supplied or
known synced root, use its parent as the transient root.
Normalize relative path separators to `/` and remove surrounding whitespace;
references must not contain `..` segments or backslashes. Revision is the content
file's mtime as UTC ISO 8601, e.g. `2000-01-01T00:00:00Z`, not the extraction time.
Stub mtime is not a cloud content revision; use connector modifiedTime/version.

Use the same selection filter, common PRD parsing, no-copy policy, path-then-URI
ordering and confirmation gate for discovered folders. Keep only successfully
read document records, report skipped files, and stop if all selected sources
are unreadable. Disk-read provenance is reported alongside the mount-independent
reference and revision; never persist machine-specific roots or source content.

### Cloud sources

Explicit external links/file IDs use the source's available MCP connector to
read/export text or Markdown; only an explicitly named external folder permits
external candidate discovery, and its proposed documents require confirmation.
Apply the same selection, ID, module, scope and realization rules as repo files.
No connector/authentication means stop and report, never guessed content or curl.
Do not copy fetched text into the repository or `.prd-twin`; keep document metadata
and extracted requirements/modules only. Documents have exactly one of `path`
or `uri`, with optional connector modifiedTime/version `revision` only for `uri`.
Order repo paths bytewise first, then external URIs bytewise, before assigning PRD-n.
For example `https://docs.google.com/document/d/FAKE_PRD_ID/edit` or
`gdrive://FAKE_PRD_ID` identifies a synthetic source, never a repo evidence path.
The CLI stores metadata and never fetches a URI. Update refetches only affected
documents or on request; a changed revision is reported as "document revised",
with re-extraction/revision changes only on request. Unreachable connectors leave
records unchanged. An external extraction retains `source: document`.
URI accepts any `<scheme>:<reference>`; `file:` references and absolute/home paths
are rejected, including when a local path follows the scheme. URI references are
metadata only: the CLI never resolves them against the local filesystem.

## Common PRD structure

A requirement record is either an explicit-ID item or one record per feature
section with no explicit IDs. An ID must lead the item or heading after removing
Markdown bullet/heading markup, or lead its table's ID column, followed by `:` or
whitespace or the end of the payload. Match that normalized payload with:

```regex
^([A-Z]{1,6}[-_]?\d+(?:\.\d+)*)(?=[:\s]|$)
```

Examples are `FR-1:`, bare `FR-1` (heading or trimmed ID column), and `US-3:`.
A leading token with a common requirement prefix (`FR`, `NFR`, `REQ`, `US`, `AC`,
`BR`) is always an ID, even without a peer. For other prefixes, require at least
one other distinct item in that document using the same letter prefix as
requirement IDs. Inventory those leading candidates before allocating records.
A singleton technical token in "S3 uploads must be encrypted", "HTTP2 support"
or "ISO27001 compliance" is not an ID. Mid-text references never become IDs.
Use the lowest feature heading
holding requirement content; acceptance-criteria subheadings are part of that
feature, not separate features. Summarize its bullets, user stories, numbered
must/shall sentences and acceptance criteria in that record's description.
When a section has explicit IDs, preserve those records verbatim and fold
unlabelled supporting prose into its owning item; do not add a section record.
An acceptance criterion with its own explicit ID remains its own record.
Target tens of records per document; report counts per document and exceptions.
Do not discard explicit IDs to meet the target. For example, two unlabelled
feature sections with five bullets each yield two records, not ten.
Nonfunctional records link only the Component or qualifying Entrypoint that
enforces the constraint, never every node or the constrained resource itself.

Overview, Background, Problem, Goals, Non-goals, Out of scope, Metrics, Milestones,
Open questions, Glossary and Appendix are not requirement sections; an explicit
requirement ID on an item overrides that exclusion. Do not treat every explanatory
sentence or heading as a requirement.

For a document without explicit IDs, the module is the parent heading of each
record's feature section, or the document itself when there is no parent heading.
Sibling feature sections therefore share a module (e.g. Item lifecycle and
Activity history under Requirements are two records in one Requirements module).
For documents with explicit IDs, use the lowest heading directly containing the
items; a flat list uses Functional requirements and no headings uses the document.
Allocate modules in source order.
Document IDs are `PRD-n` in the path-then-URI order above; module IDs are `M-n`; missing requirement
IDs are `<module>.R<n>`. Reserve explicit IDs first and retain the collision rules
in the skill. Two documents may share a feature code in their titles while keeping
unique document IDs.

Report an inaccessible/unreadable document separately from a readable PRD with
sections omitted from the analysis: name the omitted sections and reason as a
coverage limitation. Never invent missing content or treat unread content as gaps.

## Requirement and capability titles and descriptions

Apply the shared [title/name and description rule](naming.md#descriptions) to
documents, modules and requirements/capabilities, as well as architecture nodes.

## Modes without documents

No candidate PRDs means code-only inference without a confirmation stop; report
the mode. When candidates exist, the proposal offers "none: code-only". Mixed
inference alongside selected documents requires an explicit request. An explicit
architecture-only request uses no requirements (`requirements.yaml` may be absent
or contain just `version: 1`).

Code-inferred capabilities have `source: inferred`, `cap.<slug>` IDs, nonempty
validated `paths`, no module and scope architecture or ui only. Their purpose is
to describe evidenced behavior, never to claim product intent or missing features.
Document records default to `source: document` and require a module linked to a
real document. For document requirements, evidence paths are optional.

## Document requirement scopes

Use only these optional requirement `scope` values:

| Scope | Classification | Realization and report |
| --- | --- | --- |
| `architecture` | Current requirement with evidenced architectural behavior; default when `scope` is omitted | Link only directly realizing Component or qualifying Entrypoint nodes using the skill's realization rules. |
| `ui` | Pure UI appearance, wording or copy with no architectural behavior | Keep `realized_by: []`; do not invent Components for presentation text. |
| `superseded` | Historical rule explicitly replaced by another requirement or decision | Keep `realized_by: []`; report the replacement/evidence, keeping the old stable ID. |
| `gap` | Architectural requirement with no code-supported Component or qualifying Entrypoint after the linkage search below | Keep `realized_by: []`; report the searched evidence and missing logic, never a fake link. |

A UI flow that submits a job or changes persisted state has architectural behavior;
it is not pure `ui`. A historical date alone does not establish `superseded`.
Use `gap` for missing evidence rather than relabeling missing architecture as UI.
Before assigning gap, search existing Entrypoint/route/job/Component names and
their evidence for each architecture requirement. Link only Component nodes and
Entrypoints describing the required trigger/intake, supported by code. DataStore,
Queue, External, Prompt and Deployable nodes never realize requirements. If only
a store, queue or external is evidenced, find the component that writes,
enqueues/consumes or calls it; link that component or mark gap if no realizing logic
is evidenced. Preserve resource interactions as component relations.
Exact acceptance-policy correctness is a separate
question, not a reason to omit an evidenced architectural link. Every `realized_by`
pair must cite a repo-relative code path and relevant entrypoint/route/job/component
symbol in the bootstrap report; a name or prose alone is not evidence. Omit links
without code evidence; if none remains for a document architecture requirement,
mark gap and report the searched evidence. Report prose/code mismatches with
code taking precedence for the map; do not rewrite the requirement's source meaning.
Retain requirements and their stable IDs across classifications. Update a gap to
architecture when implementation evidence appears; do not mark a linked requirement
as implemented just because validation succeeds. On incremental work, reclassify
only scoped/affected requirements; report ambiguity rather than changing unrelated
records. Schema acceptance does not waive validation errors or warnings.

Explicit scope fields require a CLI/schema that supports this optional field.
With an older CLI, report the 0.2.0/schema prerequisite; never extend its schema,
drop a scope tag or substitute an unlisted value to force validation. The
architecture default can be represented by omission.


## Flows

A requirement may have one optional, nonempty ordered `flow`. Array order is the
step number. Each step needs `from`, `to`, `kind` (a profile relation alias) and a
nonblank behavioral `label`. Step `paths` are optional in the schema; the index
and update skills require call-site evidence on every step. Requires PRD Twin
0.8.0 or newer, with manifest `version: 1` unchanged.

```yaml
flow:
  - from: app.router
    to: app.service
    kind: calls
    label: Passes the upload to the item service
    paths: [src/routes/items.py]
  - from: app.service
    to: data.jobs
    kind: enqueues
    label: Queues item processing
    paths: [src/items/service.py]
  - from: worker.consumer
    to: data.jobs
    kind: consumes
    label: Picks up the item processing job
    paths: [src/worker/consumer.py]
```

Declare these relations in the component files first. Matching uses the same
`from`, `to` and resolved core kind; aliases with the same core match, reversed
relations and derived `realized_by`/`part_of` links do not. Unknown endpoints or
profile relation kinds, undeclared relations and missing/absolute/escaping evidence
paths are errors. Adjacent steps sharing no node, a flow touching no `realized_by`
node (including gaps), and flows longer than 10 steps warn and fail strict checks.
Queue consumption keeps its declared direction: consumer → queue; its label carries
the story. Include the prompt load as a `reads` step (loader → prompt) before the
LLM call it feeds, so Prompt nodes show their flows. Branches, parallel steps and
standalone flows are unsupported.

The SQLite index stores steps in `flow_step` and evidence in `flow_step_path`;
positions start at 1. Schema 4 is rebuilt rather than migrated. The HTML payload
includes ordered steps without evidence paths. Requirement cards with a flow have
a Flow tab. Non-requirement nodes touched by visible requirements' flows have a
Flows tab listing requirement titles, IDs and touching step numbers: five flows
initially, with Show more/Show less. Selecting one opens its first touching step.
Other cards show Overview only. Scrollable flow lists fade at overflowing edges;
step controls and status stay pinned and unfaded.
