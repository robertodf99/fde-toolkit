---
name: prd-twin-index
description: Use when bootstrapping PRD Twin from selected repo or external PRDs, code-inferred capabilities, or architecture alone, including repositories and monorepos without a PRD.
---

# Bootstrap PRD Twin

Produce a reviewable `.prd-twin/` from repository evidence. Apply the same rules
across domains and languages. The CLI validates YAML; the agent discovers and
analyzes evidence. Read [evidence.md](references/evidence.md),
[kinds.md](references/kinds.md), and the [profile template](references/profile.yaml)
before writing; apply [naming.md](references/naming.md) to names and collisions
and its [title/name and description rule](references/naming.md#descriptions) to every
document, module, requirement/capability and architecture node. Document/module
descriptions require PRD Twin 0.4.0 or a compatible schema; keep `version: 1`.
The [manifest reference](../../README.md#manifest) defines fields. Apply the
per-package eligibility, service areas and soft count target in
[kinds.md](references/kinds.md#component-service-areas), then report counts and
any owners above the target.

## 0. Preflight

Read the repository's instructions. Resolve its root with `git rev-parse
--show-toplevel`. If `.prd-twin` already exists, stop and use `prd-twin-update`;
never bootstrap over it. Require a clean `git status --porcelain` before starting;
report dirty paths and stop. Read the whole repository, not just the current app.
Do not install software, read secrets or runtime data, or modify application code.

Use `prd-twin` on PATH. If absent, resolve this skill directory's symlink to its
physical source, then use `uv run --project <physical-skill-directory>/../..
--locked prd-twin`. This is the toolkit checkout, not the target repo. If neither
CLI nor uv is available, report the prerequisite and stop. Always pass `--root
<repository-root>` to commands. Do not silently run an unlocked dependency install.

## 1. Select the mode and documents

Run the tracked-file inventory in [evidence.md](references/evidence.md). An
explicit request for **architecture only** skips extraction and inference: write
`requirements.yaml` with only `version: 1` (or omit it), then build the map.

For explicit document paths/globs, expand tracked files with `git ls-files --
<paths-or-globs>`, apply the [selection filter](references/requirements.md), sort
bytewise and use the eligible list without asking again. Report invalid paths
and unmatched explicit globs rather than silently changing the requested list.

For a caller-supplied local file/folder outside the repo, read real files directly
before considering a connector: Markdown/text as-is; DOCX/PDF/ODT only through a
text extractor already installed, never install one. Without an extractor use
the source's MCP connector if available and resolvable; otherwise report and skip
that file as a coverage limitation. Native cloud stubs (`.gdoc`, `.gsheet`,
`.gslides`) contain no document content: emit only `doc_id` from their JSON,
ignoring account/email fields, then fetch by id through the connector. Missing
connector/authentication for a stub means STOP/report, not invented content.
Store the cloud URL when known; otherwise use a mount-independent
`<provider>:<relative-path>` below the synced root or caller's folder, never an
absolute local path. For disk-read content, revision is file mtime in UTC ISO 8601;
stub content uses connector revision instead. Follow the [local source rules](references/requirements.md#external-prds).

For caller-supplied external links, file IDs or cloud folders, search available tools
by source name (e.g. Google Drive/Docs, Notion, Confluence or SharePoint) for an
MCP connector. Fetch each selected document through that connector as text/Markdown
and apply the same selection filter and common PRD structure. If no connector is
available or authentication is needed, STOP and report; never guess content or
fetch it outside the connector (no curl or ad-hoc HTTP).
Do not write fetched content into the repo or `.prd-twin`;
retain only document metadata (`id`, `title`, `uri`, optional `revision` and
`description` as a summary, not copied content) and the extracted module/requirement
records. Use the connector's stable reference/URL and
modifiedTime/version ID as revision when available; never invent a revision.
Candidate discovery stays repo-only unless the caller names an external folder.
Folder candidates need human confirmation; explicit external document selections
need no second approval. See [External PRDs](references/requirements.md#external-prds).

Caller-named local folders use the same selection filter and confirmation gate as
discovered cloud folders; explicit files need no second confirmation. Do not copy
local source content into the repo or `.prd-twin`. Report skipped sources and
retain only successfully read selections; if all selected files are unreadable,
stop rather than switch to code-only.

When no explicit document selection was supplied, propose repo PRD/spec candidates
with one-line reasons, applying the
[content selection rules](references/requirements.md); guides/marketing and
prerequisites are not PRDs. Exclude drafts, notes, ADRs and READMEs unless they
state requirements. If candidates exist,
**STOP and ask the human to confirm/revise the list or choose "none: code-only"**.
Wait before extracting, allocating IDs or writing manifests. With neither selected
documents nor PRD candidates, proceed in **code-only** mode without stopping and report that choice.
Non-PRD feature prose remains evidence for capabilities, not another document.

The successfully read selected paths/URIs become exactly `requirements.yaml` → `documents`, the source
of truth. Document mode never supplements them with inferred capabilities unless
the caller explicitly requests **mixed mode**. Code-only mode has no document or
module records. Read the whole repository's architecture evidence in every mode.

## 2. Document requirements

In document/mixed mode, use [Common PRD structure](references/requirements.md#common-prd-structure)
to identify requirement items, module boundaries and excluded sections. Preserve
explicit IDs such as `FR-1`, `REQ-12` and `US-3`. Allocate `PRD-n` by sorted document
path first, then external documents by URI, both bytewise. Allocate `M-n` modules
in source order; missing requirement IDs use `<module>.R<n>`.
A shared feature code stays in both document titles, not in their document IDs.
Reserve explicit IDs before allocating new ones. Only distinct requirement/module
records with a real ID collision across documents receive a document-ID prefix;
repeated mentions are not new records. Invalid/remaining ambiguous IDs are reported,
not guessed or renumbered. Follow the [requirement and capability title and description rule](references/requirements.md#requirement-and-capability-titles-and-descriptions).
Create an explicit-ID record or, without explicit IDs, one per lowest feature
section; summarize its bullets and acceptance criteria rather than splitting them.
Target tens per document and report each document's count and exceptions. Report
inaccessible documents separately from omitted readable sections as limitations.

Use only scopes `architecture` (default), `ui`, `superseded` and `gap` according to
[requirements.md](references/requirements.md). Pure UI/copy is `ui`; explicitly
replaced history is `superseded`. Before gap, search existing architecture names
and evidence as required by the reference; assign gap when no code-supported
Component or qualifying Entrypoint exists.
Never fabricate links to satisfy coverage. These fields require
PRD Twin 0.2.0 or a compatible schema; do not extend the CLI/schema or drop metadata.

## 2b. Capabilities from code

In code-only mode, or explicitly requested mixed mode, first complete the
architecture inventory and manifests in steps 3–4. Then infer capabilities in
this evidence order:

1. README/docs feature lists that are not PRDs.
2. Entrypoint groups: router/controller resource groups, GraphQL/RPC services,
   CLI command modules, scheduled jobs, consumers, serverless handlers and
   frontend/mobile route or screen groups.
3. Public SDK/library export groups.

Group one cohesive resource/concern into a user-meaningful feature area; merge
CRUD operations. Never create one capability per route or function.
Exclude health checks, metrics, migrations, development/test tooling, internal
admin scaffolding and auth plumbing; a user-facing sign-in flow is a capability.
Aim for roughly one capability per Entrypoint group, tens per repository at most.
Recheck excess granularity and report counts and justified exceptions.

For each capability write: `id: cap.<kebab-slug>` from a stable verb-object/resource
title (for example `cap.manage-items`, `cap.transfer-items`), a description following
the [shared rule](references/naming.md#descriptions), `source: inferred`, nonempty
interface evidence `paths` sorted bytewise, and evidenced `realized_by`. Use `scope: architecture` by default, or `ui`
only for a pure-presentation frontend feature; never `gap` or `superseded` for an
inference. Omit `module`; inferred capabilities have no PRD modules. Reserve the
`cap` domain, keep established slugs and report collisions rather than suffixing
paths or guessing intent. Never call inferred capabilities PRD requirements.

Apply the realization rules in step 5, with this capability-specific rule: `paths`
lists the files defining the capability's interface(s) along the exposure chain;
`realized_by` includes every Entrypoint in that chain. Report missing evidence
instead of inventing a capability. Apply product areas in step 2c, then continue
with strict validation and the view in step 6.

## 2c. Product areas

Whenever the twin has requirements or inferred capabilities, declare `areas` and
assign `area` following the shared [product-area rules](references/requirements.md#product-areas):
use explicitly named areas/use cases/screen or feature groups first, otherwise
top-level document feature sections, or main user-facing route/Entrypoint groups
in code-only mode. Use source wording and report evidence for each area; never
fabricate unsupported areas. Assign per requirement when a document spans areas;
leave cross-cutting requirements unassigned. Architecture-only twins have no
requirements: report areas as not applicable. Do not assign areas to modules or
architecture nodes. Require PRD Twin 0.3.0 or a compatible schema rather than
dropping fields or changing the CLI.

## 3. Profile

Copy the [profile template](references/profile.yaml). Derive `name` from the local
origin URL (`git remote get-url origin`): strip trailing `/`, take its basename
(the last `/` segment, or the part after `:` in SCP-style `host:repo` URLs),
remove a trailing `.git`, then normalize to
kebab-case. Read the URL locally without fetching or printing credentials. If
origin is absent or its basename is empty, use the repository directory's
kebab-case name. Retain the template's catalog mappings. Select concrete
kinds using [kinds.md](references/kinds.md) and observed evidence, not the framework
name alone. Keep relation names identical to the core names. Add a concrete kind
only when no catalog kind fits; map it to an existing core kind and report why.
Never add a core kind, schema field, or relation kind to make validation pass.

## 4. Architecture, domain by domain

Use `components/data.yaml` for DataStore and Queue nodes, `external.yaml` for
External nodes, and one `<deployable-slug>.yaml` per deployment unit for its owned
Deployable, Entrypoint, Component and Prompt nodes. Apply the
[published/private package boundaries](references/kinds.md#package-boundaries)
first: published facades keep their public_api hosted by the library, including
when implementations are shared. Assess private-package consumers transitively
from deployable Entrypoints: exactly one means ownership by that deployable;
several means shared.
For qualifying modules in such a shared package, use `components/<package-slug>.yaml`
and IDs following the [node granularity rules](references/kinds.md) (for example
`services.processing`, `api.intake`). These shared nodes
have no `runs_in`; reach them through calls starting at the deployables'
Entrypoints. For code or prompts outside a declared workspace package, assess
consumers per containing code/prompt directory: exactly one means deployment
ownership; several mean using that directory's basename as the shared domain
(`common/` → `common`, `prompts/x.md` → `prompts.x`). Shared
directory nodes also have no `runs_in`. Do not assign shared code to the first
consumer or duplicate it.
Omit empty domains. Resolve ownership from consumers before allocating IDs.

Apply the exact [naming rules](references/naming.md): the node's own declared name
has precedence; strip deployment template and evidenced environment/prefix
tokens before slugging; use compact semantic names, never flattened full paths.
Different concrete kinds sharing a name use the concrete-kind suffix, e.g.
`data.assets-database` and `data.assets-bucket`. Keep established IDs after
renames in incremental work.

Apply this granularity:

| Core kind | One node per |
| --- | --- |
| Deployable | Runtime or published library/SDK boundary under the [catalog rules](references/kinds.md) |
| Entrypoint | Router or frontend/mobile route group under the [Entrypoint rules](references/kinds.md#stack-guidance), consumer adapter or executable script |
| Component | Service area under the [Component rules](references/kinds.md#component-service-areas) |
| DataStore | Logical database or bucket; apply the [store rules](references/kinds.md) |
| Queue | Queue, topic, asynchronous bus or table used as a queue (classify table queues here) |
| External | Third-party system, regardless of number of API operations |
| Prompt | Versioned prompt file |

Use [kinds.md](references/kinds.md) as the single source for Component eligibility,
exclusions and DataStore/table granularity.
Trace through excluded plumbing to retain the meaningful call/read/write relation.
Do not recursively turn every imported or called module into a Component.

Use `version: 1`, `domain`, `nodes`, `relations` in each file. Every node has a
short name, a description following the [shared rule](references/naming.md#descriptions),
optional `technology` following the [catalog guidance](references/kinds.md#technology),
and the narrowest existing repo-relative `paths` that support its architectural role. Sort each node's `paths` bytewise
(`LC_ALL=C` order) during bootstrap. Connect observed interactions only;
`runs_in` goes from owned Entrypoint/Component to its Deployable; shared-package/directory
nodes have none. Store each relation in
the source node's file; sort by `(from, kind, to)` and deduplicate. Do not repeat
derived `realized_by` or `part_of` relations in component files.

Write data, then external, then shared package/directory domains alphabetically, then
deployment domains alphabetically; sort nodes by
ID. Run `prd-twin check --root <repository-root>` after each file. During this
staged pass, unknown targets/forward references are expected until later domain
files are written: checks exit non-zero with `Unknown relation endpoint`.
Record these and empty-realization warnings, then resolve all
at the final gate. Fix schema/path mistakes immediately. Keep a domain
inventory and an ID ledger in the working context so a large monorepo can be
processed in bounded sections without skipping PRDs or duplicating shared nodes.

## 5. Realization

Only nodes whose core is Component or Entrypoint may appear in `realized_by`,
for both document requirements and inferred capabilities. Link directly realizing
logic supported by the requirement and code.
Include an Entrypoint only when the requirement describes that trigger or intake;
an entrypoint that merely reaches the implementation is context, not realization.
For inferred capabilities, keep the exposure-chain rule in step 2b.
Never link DataStore, Queue, External, Prompt or Deployable nodes as realizations.
Express their role through the realizing component's observed `calls`, `reads`,
`writes`, `enqueues` or `consumes` relations; deployment boundaries provide
context through `runs_in`. If the only evidence is a store, queue or external,
link the component that writes, enqueues/consumes or calls it when supported by code;
otherwise report a gap for a document requirement, never invent an inferred capability.
Sort the resulting IDs, including multiple domains
when necessary. Do not assign arbitrary nodes to silence a
coverage warning. Before gap, search Entrypoint/route/job/Component names and
evidence for each architecture requirement, applying the
[linkage search](references/requirements.md#document-requirement-scopes).
Set `scope: gap` when no code-supported Component or qualifying Entrypoint exists, with `realized_by: []`
and the searched evidence reported. For every `realized_by` pair cite a code path
and relevant entrypoint/route/job/component symbol in the bootstrap report;
names/prose alone are insufficient. Remove unsupported links; no evidenced links
means gap for a document architecture requirement. Keep pure `ui` and `superseded`
requirements unlinked rather than creating architecture nodes for them. Recheck
scope against [requirements.md](references/requirements.md) after evidence review;
classification does not prove implementation or excuse unresolved diagnostics.
For inferred capabilities follow [step 2b](#2b-capabilities-from-code) and retain `source`/`paths`;
never turn missing inferred evidence into a gap record.

## 5b. Flows (optional)

For each architecture-scope requirement or inferred capability with an evidenced
trigger, trace one happy path from its Entrypoint through the realizing Components
to stores, queues, prompts and externals, including the producer/consumer hop across
a queue and the prompt load before an LLM call.
Record at most one ordered `flow` per requirement, using only already-declared
component relations in their declared direction and matching their profile core.
Use 10 steps or fewer and a short behavioral `label` for each step. Cite repo-relative
call-site `paths` on every step; the schema allows omission, but this skill requires
evidence. Do not invent hops or reverse `consumes` to make the sequence continuous.
Skip single-hop chains and flows without sufficient code evidence. On large repos,
prioritize requirements spanning two or more domains. Flows are optional: leave
requirements without a useful trace unchanged and report their IDs and reasons.
See the [flow example and validation rules](references/requirements.md#flows).
Requires PRD Twin 0.8.0 or newer; keep manifest `version: 1`.

## 6. Validate and deliver

Run `prd-twin check --root <repository-root> --strict`. Correct evidenced manifest
mistakes and repeat, at most five repair rounds. If warnings/errors remain, stop
and report each unresolved diagnostic, assumption and missing input; strict
failure is an incomplete graph. Do not weaken the gate or fabricate evidence.
After strict success, before starting a new server, stop any `prd-twin view --serve`
process this session started for the same repository root: the twin loads only at
startup. If stopping is not possible, report earlier URLs as stale.
Also tell the caller that URLs from earlier sessions for this root are stale.
Start `prd-twin view --serve --root <repository-root>` as a
long-running background process using the runtime's background mechanism. It
prints a tokenized loopback URL and runs until stopped: report the full URL,
including its token, and leave the process running for graph exploration and flow
chat. If startup fails, report the failure and mention
`prd-twin view --root <repository-root>` as an offline option the caller can opt into.
Run static `prd-twin view` only when the caller explicitly
asks for an offline file; report its HTML path instead. Generated `.prd-twin/build/`
is ignored, never committed as source.

Deliver: PRDs/domains covered; assigned or disambiguated IDs and source sections;
mode and confirmed repo paths/mount-independent references (if any), disk/connector
provenance and revision (never absolute local paths); requirement counts per document with exceptions,
document/inferred counts, evidence per product area, area counts and unassigned
documents/requirements/capabilities with reasons,
code citations per realization link, flow counts and skipped requirement IDs/reasons, scope counts and each
gap/superseded decision with evidence;
profile choices and any added concrete kinds; counts per core kind and Component
counts per deployable/shared package or directory, service-area membership and
owners above the soft target; unused infrastructure, evidence mismatches and coverage
limitations; gaps and assumptions with evidence;
changed YAML paths; exact validation result and full served URL (HTML path only
for an explicitly requested offline file). Show the diff for review.
