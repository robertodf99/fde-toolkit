# Document selection and requirement scope

The selected PRD list is a deliberate boundary, not the result of extracting
requirements from every Markdown file. During discovery, inspect enough content
to propose paths with one-line reasons. Drafts, notes, ADRs and READMEs are excluded
by default; include them in the proposal when they actually state requirements.
Linked technical evidence may inform the graph without becoming another PRD.

Without caller-supplied paths/globs, stop after the proposal and ask for human
confirmation. Do not extract requirements, allocate IDs or write `.prd-twin/`
until the answer arrives. An explicit list or globs already authorizes that
selection; expand repo-relative Git pathspecs over tracked files, sort and
deduplicate, and proceed without asking. Respect explicit selection even when
discovery would otherwise exclude a document. Report unreadable/missing paths
and unmatched globs instead of silently changing the list. Drop and report
non-document or credential/runtime-data matches without reading sensitive files;
if no eligible documents remain, stop.

`requirements.yaml` → `documents` must contain exactly the confirmed/explicit
eligible paths, one unique document ID per path. Incremental work uses those records as
the source of truth. Do not rediscover extra documents for an ordinary feature
PR. Add only a clearly identifiable PR-added PRD/spec or an explicitly requested
document; report ambiguous additions as candidates for the human.
A rename updates the existing document path and keeps its ID. A previously
unindexed document merely discovered or modified by the PR is a reported candidate,
not permission to add it. Requirements added to an already selected PRD remain
within that document, without creating a new document identity.

Use only these optional requirement `scope` values:

| Scope | Classification | Realization and report |
| --- | --- | --- |
| `architecture` | Current requirement with evidenced architectural behavior; default when `scope` is omitted | Link the directly realizing nodes using the skill's realization rules. |
| `ui` | Pure UI appearance, wording or copy with no architectural behavior | Keep `realized_by: []`; do not invent Components for presentation text. |
| `superseded` | Historical rule explicitly replaced by another requirement or decision | Keep `realized_by: []`; report the replacement/evidence, keeping the old stable ID. |
| `gap` | Architectural requirement with no implementation evidence after the repository evidence pass | Keep `realized_by: []`; report the missing evidence and assumption, never a fake link. |

A UI flow that submits a job or changes persisted state has architectural behavior;
it is not pure `ui`. A historical date alone does not establish `superseded`.
Use `gap` for missing evidence rather than relabeling missing architecture as UI.
Retain requirements and their stable IDs across classifications. Update a gap to
architecture when implementation evidence appears; do not mark a linked requirement
as implemented just because validation succeeds. On incremental work, reclassify
only scoped/affected requirements; report ambiguity rather than changing unrelated
records. Schema acceptance does not waive validation errors or warnings.

Explicit scope fields require a CLI/schema that supports this optional field.
With an older CLI, report the version/schema prerequisite; never extend its schema,
drop a scope tag or substitute an unlisted value to force validation. The
architecture default can be represented by omission.
