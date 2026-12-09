---
name: prd-twin-update
description: Use when a feature PR changes an existing PRD Twin graph, maintaining selected PRDs, code-inferred capabilities or a pure architecture map with minimal edits.
---

# Update PRD Twin for a feature PR

Make the smallest evidenced YAML diff for the code change and applicable
requirements or capabilities. Read the repo instructions, existing `.prd-twin/`, the
[manifest reference](../../README.md#manifest), and the bootstrap skill's
[kind catalog](../prd-twin-index/references/kinds.md). Apply the shared
[title/name and description rule](../prd-twin-index/references/naming.md#descriptions):
write descriptions for new documents, modules, requirements/capabilities and
architecture nodes, and refresh affected ones when coverage, roles or key connections
change. Document/module descriptions require PRD Twin 0.4.0 or a compatible schema.
Apply the [technology guidance](../prd-twin-index/references/kinds.md#technology)
to new nodes and to existing nodes the PR touches: set a missing value when evidenced,
and update or remove it when its evidence changes. Do not backfill untouched nodes.
Technology requires PRD Twin 0.7.0; with an older pinned CLI, report it instead.
Keep established IDs, profile aliases, domains, formatting and ordering. Never regenerate the manifest
or reserialize whole YAML files. Do not modify application code or read secrets.

## 1. Establish the change

Resolve the repo root with `git rev-parse --show-toplevel`. Require an existing
`.prd-twin`; otherwise report that bootstrap is needed. Use `prd-twin` on PATH;
if absent resolve this skill directory's symlink to its physical source and run
`uv run --project <physical-skill-directory>/../.. --locked prd-twin`. If neither
CLI nor uv is available, stop with the prerequisite. Pass `--root <repository-root>`.

Use the explicitly supplied base ref when present. Otherwise resolve the local
default-branch ref using `git symbolic-ref --quiet refs/remotes/origin/HEAD`, then
`git merge-base <default-ref> HEAD`. Do not guess `main`, fetch, or change branches;
if the default ref or merge-base is unavailable, report the missing base and stop.
For a supplied ref, also compute its merge-base with HEAD. Record that SHA as
`<base>`. Review `git diff --name-status --find-renames <base>...HEAD` and the full
`git diff --find-renames <base>...HEAD -- <affected-paths>`.

Record `git status --porcelain` and any pre-existing YAML changes first. If an
uncommitted change overlaps an owning YAML file you need to edit, stop and report
the conflict; preserve it. Otherwise leave dirty files alone and state that the
analysis covers committed `<base>...HEAD`, not uncommitted code. In document mode,
require affected IDs from the brief or unambiguous PRD changes; report ambiguity
rather than inventing intent. In code-only mode do not demand IDs: derive affected
capabilities from diff overlap with requirement `paths` and realizing-node paths.
An absent/version-only requirements file is a pure map: make no requirement edits.

Run `prd-twin check --root <repository-root> --strict` before edits and record any
baseline diagnostics. Existing unrelated failures stay reported, not silently
repaired. Exception: backfill missing document/module descriptions as an allowed
scoped repair, including otherwise unaffected records, following the shared
[description rule](../prd-twin-index/references/naming.md#descriptions). Preserve
all other fields; report missing evidence rather than inventing summaries.
Also repair non-logic `realized_by` targets in any record, including otherwise
unaffected document requirements and inferred capabilities, using the
[realization rules](../prd-twin-index/SKILL.md#5-realization). Replace them with
an evidenced Component or qualifying Entrypoint; if no realizing logic is evidenced,
mark a document record `scope: gap` with `realized_by: []`. For inferred records,
report missing evidence as unresolved; never invent links or assign gap scope.
Preserve resource relations and all other fields, and report each replacement,
gap classification or unresolved record. This 0.5.0 repair is allowed when the
only source change is a toolkit version bump.
A successful baseline is useful evidence for a no-op.
Treat `requirements.yaml` → `documents` as the document source of truth. Never
add documents by rediscovery during an ordinary feature PR. Add one only when
the PR clearly adds a PRD/spec or the human explicitly requests it; report
ambiguous additions as candidates for the human. Update an existing
record's path for a rename rather than creating a new document. Follow the
[document and scope rules](../prd-twin-index/references/requirements.md).
For disk-read documents, compare the content file's mtime only when the caller
provides the folder and the source can be resolved beneath it. Otherwise report
**comparison unavailable** and preserve records; never guess a machine-specific
mount from the URI. Use the caller context or bootstrap provenance to distinguish
disk reads from connector reads, including when both use a cloud URL. If that
provenance is unknown, report the mtime comparison unavailable rather than equate
a connector revision with file mtime. A changed mtime means **document revised**;
re-extract/update the recorded revision only on request. For stubs use the cloud
connector revision, never stub mtime.
For other `uri` documents, refetch only when the change touches that document's
requirements or the caller asks. Use the source's available MCP connector and
the bootstrap [external-document rules](../prd-twin-index/references/requirements.md#external-prds).
Compare its revision with the recorded value: changed means report **document revised**;
re-extract or update the recorded revision only on request, preserving the old
extraction until then. If the connector is unreachable or needs authentication,
report it and keep records unchanged. If no comparable revision is provided,
report that limitation instead of claiming the document is unchanged. Never copy
fetched document content into the repository or use curl as a fallback.
Current-feature guides/marketing and prerequisites are not PRDs. For conflicting
prose, pinned dependencies or missing generated artifacts, apply the
[evidence precedence rules](../prd-twin-index/references/evidence.md): map in-repo
source/tracked definitions and report mismatches, never stale comments.

In code-only mode, retain `source: inferred` and stable `cap.<slug>` IDs. A new
Entrypoint/public-interface group can add one cohesive capability following the
[code-only procedure](../prd-twin-index/SKILL.md#2b-capabilities-from-code); merge
CRUD and keep narrow sorted evidence for new records. Remove a capability only
when its evidence is gone, checking renamed/moved paths first, and report it.
Never infer a gap or superseded capability. Mixed mode needs explicit request;
do not switch a code-only or pure map to documents/mixed merely because a new
PRD was found. Report that candidate unless the caller requests the mode change.

## 2. Map paths and decide whether architecture changed

Match each old and new diff path to node `paths` using path segments: a path is
covered if it equals an evidence path or is below its directory prefix (`apps/api`
matches `apps/api/routes.py`, not `apps/api-v2`). For renames/deletions inspect the
base version as well as HEAD. Follow referenced producers/consumers and incoming
relations across files before deciding the owning YAML set. Broad directory
evidence alone does not establish an architecture change.

Inspect newly added paths even when no existing node covers them:

| Architectural trigger | Update to consider |
| --- | --- |
| New/removed deployment descriptor or runtime unit | Deployable and its owning domain |
| New/removed backend router subdirectory or loose root router module | Entrypoint and `runs_in` |
| New/removed frontend/mobile route segment or route file | Entrypoint membership under the [route-group rules](../prd-twin-index/references/kinds.md#frontendmobile-route-groups) and `runs_in` |
| New/removed consumer adapter or executable script | Entrypoint and `runs_in` |
| New/removed service area or loose root file | Area Component, core membership and observed calls |
| Package or shared code/prompt directory outside packages gains/loses deployable consumers | Report proposed ownership moves; preserve existing nodes pending approval |
| Queue/topic or migration introducing/removing a table queue | Queue and producer/consumer relations |
| New/removed logical database or bucket with a code consumer | DataStore and reads/writes; report unused declarations without adding nodes |
| New/removed external client integration | External and caller relations |
| New/removed prompt file or prompt consumer | Prompt and caller relations |
| Renamed/moved evidence path | Paths and references, retaining existing node IDs |
| Changed architectural calls, queue/data access, deployments | Only the corresponding relations/owners |
| Changed technology evidence (dependency, image, IaC resource, connection settings) | `technology` of the owning node |

For new nodes apply the bootstrap skill's
[domain, ID and granularity rules](../prd-twin-index/SKILL.md#4-architecture-domain-by-domain):
deployment and shared-package domains, `data`/`external` resource domains,
`<domain>.<kebab-slug>` IDs and the catalog's
[Entrypoint rules](../prd-twin-index/references/kinds.md#stack-guidance).
Apply the [compact naming rules](../prd-twin-index/references/naming.md): the
node's own declared name, cleaned deployment names, and different-kind suffixes.
For frontend/mobile routes, apply the catalog's
[route-group rules](../prd-twin-index/references/kinds.md#frontendmobile-route-groups).
A new flat route file in an existing segment needs only a `paths` insert in
bytewise position, preserving established entries; a file covered by the segment's
directory path needs no path edit. Add one Entrypoint when a new segment appears.
Removing a route file removes its listed path; removing a segment's last file
removes the node and its relations.
Update observed relations or realization only when they change. For legacy
per-file route graphs, preserve existing IDs and references and report a proposed
collapse; never apply it automatically. If that segment has no group node, add
new route files as individual nodes following their modeled siblings' convention
and report the collapse proposal, as for legacy per-file Components.
Apply [package boundaries](../prd-twin-index/references/kinds.md#package-boundaries)
first: a published facade's public_api stays hosted by its library even when its
implementations are shared. Assess transitive deployable consumers from Entrypoints
per private package: one consumer means deployment ownership; several mean shared-package ownership with
the catalog's node slugs and no `runs_in`. For shared code/prompts outside
a declared workspace package, assess directory consumers in the same way and
use the containing directory's basename when shared. Reach shared nodes through
calls from deployable Entrypoints. For existing nodes preserve
the repo's convention even if it predates those rules. Reuse its profile aliases;
add a catalog mapping only for a newly needed kind. Never extend the core.

If changed consumers imply an ownership move, report the current and proposed
domains with evidence; do not move or edit otherwise untouched existing nodes or
their `runs_in` relations. Until a human explicitly approves that move, new nodes
in the affected package/directory follow their modeled siblings' existing domain,
even when bootstrap would now choose a shared domain. Preserve existing IDs.
New siblings in that now-shared package/directory have no `runs_in`; the retained
historical domain does not assign them to its deployable. Existing `runs_in`
relations remain untouched while the move is pending approval.
If a shared owner loses consumers down to one, report the move back; new siblings
retain the existing shared domain without `runs_in` pending approval.
If siblings have conflicting existing domains, report the ambiguity before
adding nodes rather than silently choosing a migration. A wholly new owner with
no modeled siblings follows the bootstrap ownership rules.

Apply [Component eligibility/exclusions and store granularity](../prd-twin-index/references/kinds.md),
tracing excluded plumbing to its architectural effect. Follow the
[service-area rules](../prd-twin-index/references/kinds.md#component-service-areas)
for new Components. A new file under an existing area needs no node or path edit;
update observed relations or realization only when they change. At the source
root, add one area node when a new subdirectory has eligible modules or an existing
subdirectory gains its first eligible module. A nested subdirectory stays in its
existing area. When a new area's directory slug matches loose files already in
core or in a shorter-matching area, keep them where they are and report the
proposed move. Add a new loose root file to the `paths` of its matching area or
core, inserting it in bytewise order without reordering established entries.
For existing per-file graphs, preserve established IDs and report any proposed
collapse into areas; never apply it automatically or rewrite untouched owners.
In a legacy per-file directory with no area node, add a new eligible module as its own node following its siblings' convention and report a proposal to collapse the directory into an area.
Report area membership/counts and owners above the catalog's soft target without
automatically splitting areas.
Report affected existing nodes that fail eligibility as granularity findings;
never delete them for eligibility alone. Preserve their IDs and references, and
leave unrelated owners intact. Removal requires evidence that the architectural
role is gone, not just the stricter new rule.
Report existing table-level DataStores as granularity findings instead of automatically
consolidating unrelated nodes or creating more of them.

A requirement flow is affected when any old or new diff path overlaps a step's
`paths` or either step node's `paths`, using the same path-segment rules above,
or when a relation used by a step changes or is removed (match `from`, `to` and
resolved core). Include these requirement IDs in the affected set even when
architecture and realization are unchanged. Follow renames and removed evidence
against the base as well as HEAD. Missing step paths do not exempt its node paths
or relation changes from this check.

Internal logic, tests, refactors or dependency bumps without an architectural
trigger normally need no graph edit. Check the affected IDs' `realized_by` before
declaring no-op: a requirement may now be implemented by an existing node.
If architecture, realization and flows are unchanged and no description backfill,
non-logic realization repair or product-area update/backfill (step 3) is needed,
leave all YAML byte-identical,
run the strict gate, and report a no-op with the inspected diff/IDs.

## 3. Edit only owning files

Use textual patches. Preserve unrelated bytes, comments, key order and line
endings. Preserve existing evidence-path order, even when unsorted; bootstrap's
bytewise path sorting does not authorize an incremental reorder. For each node
or relation list, check its order independently. Insert new nodes
by ID and relations by `(from, kind, to)` at sorted positions when that list is
already sorted, matching bootstrap. If an existing list is unsorted, append new
nodes/relations to that list and preserve its existing order. Create a domain only
for a new owner. Keep relations with their source node and avoid duplicates;
preserve existing nodes/relations rather than reserializing or sorting unrelated content.
Remove a node only when its architectural role is gone, not merely because one path was
deleted; update every affected incoming relation and requirement reference. If a
human has explicitly approved a scoped ownership move, keep stable IDs and report
their historical prefixes. Without approval, report the proposed move and retain
the existing ownership as described above.
If removal affects requirement IDs outside the affected set, report those IDs
as a scope decision and stop before editing; do not leave dangling references.

Edit `requirements.yaml` only for affected capabilities, supplied requirement IDs
and explicit PRD changes, or the description/non-logic realization repairs above
and product-area updates below; preserve other requirements.
For new requirements follow the bootstrap skill's
[ID allocation rules](../prd-twin-index/SKILL.md#2-document-requirements); never renumber.
Follow the [requirement and capability title and description rule](../prd-twin-index/references/requirements.md#requirement-and-capability-titles-and-descriptions).
New document records follow [section/explicit-ID granularity](../prd-twin-index/references/requirements.md#common-prd-structure);
fold unlabelled bullets and acceptance criteria into their feature/item, not new
records. Report existing over-fine records without automatically merging their IDs.
Multiple PRDs for the same feature stay separate documents; allocate new ones
the next available unique `PRD-n` IDs without renumbering existing documents.
Keep the feature code in titles. Prefix requirement IDs with their document
ID only on actual collisions, not merely because the feature has several PRDs.
Assign new or changed requirements/capabilities to areas following the shared
[product-area rules](../prd-twin-index/references/requirements.md#product-areas),
adding evidenced areas when needed. If a twin has requirements but no areas yet,
backfill areas and membership for existing records by the same rules; this is an
allowed scoped repair. Report evidence for each area and any unsupported assignments.
Assign per requirement for mixed-area documents and leave cross-cutting requirements
unassigned. A new/changed area-specific requirement in an assigned document sets its
own `area`. For a new cross-cutting requirement in an assigned document, an allowed
scoped repair is to move the document's area onto its existing requirements that
inherit it, leave the document and cross-cutting requirement unassigned, and report
the repair. Architecture-only twins have no requirements: report areas as not
applicable. Preserve unrelated effective membership; do not rename or remove existing areas
unless asked. These fields require PRD Twin 0.3.0 or a compatible schema; report a
missing prerequisite rather than dropping them.
For document-sourced requirements, reclassify affected records only, except for
the allowed non-logic realization repair above, using
`scope: architecture` (or omit it for the default), `ui`, `superseded` or `gap`. Pure UI/copy is `ui`; explicitly
replaced history is `superseded`. Before gap, search existing architecture names
and evidence using the [linkage rule](../prd-twin-index/references/requirements.md#document-requirement-scopes);
assign gap when no code-supported Component or qualifying Entrypoint exists. Cite code paths for each
affected realization link in the report. Report inaccessible documents separately
from omitted readable sections as limitations, never invented content.
Keep unimplemented gaps and pure UI/superseded requirements unlinked.
When evidence implements a gap, restore architecture scope and evidenced links.
If the CLI/schema does not support scope, report that prerequisite rather than
dropping tags or editing the schema. Do not silently reclassify unrelated records.
Inferred records allow architecture/ui only, with source and evidence preserved
according to the [code-only procedure](../prd-twin-index/SKILL.md#2b-capabilities-from-code).
Apply the bootstrap skill's [realization rules](../prd-twin-index/SKILL.md#5-realization):
link only directly realizing nodes whose core is Component or Entrypoint, for
document requirements and inferred capabilities alike. Never link DataStore,
Queue, External, Prompt or Deployable nodes; keep their role in the realizing
component's `calls`, `reads`, `writes`, `enqueues`, `consumes` or `runs_in` relations.
If the only evidence is a store, queue or external, link the component that writes,
enqueues/consumes or calls it, or report a document gap if no realizing logic is evidenced.
For document-sourced requirements, include an Entrypoint only
when the requirement describes that trigger/intake, not just because it reaches
the implementing service.
Add/remove `realized_by` links based on evidence; leave missing implementation as
a reported gap for document requirements. Do not introduce fake links to pass strict checks. Keep derived
`realized_by`/`part_of` out of component relations. Do not clean up unrelated YAML.

For affected flows, inspect the call sites and rewrite only the changed trace,
using the bootstrap [flow rules](../prd-twin-index/SKILL.md#5b-flows-optional).
Keep one evidenced happy path of at most 10 steps and cite call-site `paths` on
every step. Use only declared relations in their existing direction; a removed
relation must be reflected in the affected flow, not retained as a stale hop.
Remove/report a flow when no useful evidenced chain remains; never invent a
replacement. Preserve every unaffected flow byte-identically. Existing flows
require PRD Twin 0.8.0 or newer; report an older CLI instead of dropping the field.

## 4. Verify and report

Run `prd-twin check --root <repository-root> --strict`; fix only caused or scoped
diagnostics or the allowed description/non-logic realization/product-area repairs,
at most five repair rounds. Stop and report remaining failures
without weakening validation. Inspect `git diff -- .prd-twin` and confirm only
owning files and scoped nodes/relations or requirements changed; compare unrelated files with their
pre-edit bytes, including pre-existing changes.

After strict success, follow the bootstrap skill's
[served-view delivery](../prd-twin-index/SKILL.md#6-validate-and-deliver): before
starting a new server, stop any `prd-twin view --serve` process this session started
for the same root; if unable, report its URL as stale. Start
`prd-twin view --serve --root <repository-root>` using the runtime's background
mechanism, report the full tokenized loopback URL and leave the process running.
Use static `prd-twin view` only for an explicitly requested offline file.

Report affected and removed IDs in the suggested PR body. A no-op needs only
the validation summary and served URL (or explicitly requested offline HTML path).
Suggest the [CI gate](references/ci.md) when one is absent; do not install CI or
publish a PR without a separate request.

Deliver: base SHA, mode and affected IDs; architecture triggers/no-op evidence;
changed YAML files/nodes/links; affected/removed flow IDs, flow counts and skipped
traces with reasons; gaps/assumptions and baseline diagnostics; exact checks/results; proposed ownership moves and pending approvals; unrelated-file
preservation result; counts per core kind and
Component counts per affected deployable/shared package or directory; document
additions with their authorization; evidence per product area, area counts and
unassigned documents/requirements/capabilities with reasons;
requirement counts per affected document and exceptions, scope counts and individual
gaps; service-area membership and owners above the soft target; unused
infrastructure, evidence mismatches and coverage limitations; CI suggestions;
full served URL (HTML path only for an explicitly requested offline file).
