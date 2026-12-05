---
name: prd-twin-index
description: Use when bootstrapping a repository's PRD Twin graph from a confirmed or caller-supplied PRD list and architecture evidence, including a large monorepo without an existing .prd-twin manifest.
---

# Bootstrap PRD Twin

Produce a reviewable `.prd-twin/` from repository evidence. Apply the same rules
across domains and languages. The CLI validates YAML; the agent discovers and
interprets evidence. Read [evidence.md](references/evidence.md),
[kinds.md](references/kinds.md), and the [profile template](references/profile.yaml)
before writing; apply [naming.md](references/naming.md) to names and collisions.
The [manifest reference](../../README.md#manifest) defines fields. Aim for roughly
tens of Components per deployable at most, so the overview stays readable. This is
a granularity target, not a coverage cap: if exceeded, recheck trimming and shared
ownership, then report the count and evidence for any necessary exceptions.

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

## 1. Select the PRDs before extraction

Run the fixed tracked-file inventory in [evidence.md](references/evidence.md).
If the caller supplies an explicit document list or repo-relative globs, resolve
them against tracked files with `git ls-files -- <paths-or-globs>`, deduplicate
and sort bytewise (`LC_ALL=C`). Use exactly that selection without asking again;
it overrides default document-discovery heuristics. Report missing/unreadable
inputs or empty glob matches and stop rather than substituting another list.

Otherwise propose the complete PRD/spec list as paths with one-line inclusion
reasons. Exclude drafts, notes, ADRs and READMEs unless their content states
requirements; show exclusions and reasons so the boundary is reviewable.
**STOP and ask the human to confirm or revise the proposed list. Wait for their
answer before extracting requirements, assigning IDs or writing any manifest.**
Do not treat silence or continued inventory as confirmation. A revised explicit
list from the human is the confirmed selection and needs no second approval.

After selection, read every selected document and inventory every deploy unit,
entrypoint, store, queue, external and prompt with evidence paths. Linked files
can support interpretation, but do not silently add them as PRDs. The confirmed
or explicit list becomes exactly `requirements.yaml` → `documents`, the source
of truth for document scope. Report inaccessible/ambiguous evidence and missing
deploy units; invent none. Keep excluded generated, vendored and credential files
outside the inventory as specified in the reference.

## 2. Requirements

Write `requirements.yaml` with `version: 1`, `documents`, `modules`, `requirements`.
Use only the selected document paths from step 1. Walk documents by sorted repo-relative path, sections and requirements in source
order. Preserve valid explicit module/requirement IDs verbatim (for example `F1`,
`F12`, `UC06` when used as a requirement ID). Allocate document identities by file:

- Documents: unique `PRD-1`, `PRD-2`, … by sorted path, even when several documents
  describe the same use case. Keep a use-case code such as `UC02` in the title;
  a functional and a technical document are separate documents, not one identity.
- Modules: `M1`, `M2`, … globally by document then top-level content section
  (Markdown `##`; the document title is not a section). Use one module named after
  the document if it has no content sections.
- Requirements: `<module-id>.R1`, `<module-id>.R2`, … within each module.

Reserve all explicit IDs before allocating new IDs, skipping reserved numbers.
IDs are globally unique across documents, modules, requirements and architecture
nodes. Repeated mentions or cross-references are not new requirements. Only
distinct module/requirement records with the same explicit ID are real collisions
between documents; prefix each colliding
ID with its document ID plus `.`; update references and report the mapping. If
the resulting IDs still collide, IDs collide within a document, or any explicit
ID violates `[A-Za-z0-9][A-Za-z0-9_.-]*`, stop and report the ambiguity instead of
guessing. Do not renumber established IDs on later runs.
Capture independently testable requirements, not every explanatory sentence.
Keep the source meaning, a short title, a one-sentence description, document path,
and initially empty `realized_by`. Report assigned IDs with source section anchors.
Classify each requirement with optional `scope`, using only `architecture`
(default when omitted), `ui`, `superseded` or `gap`, following the
[scope rules](references/requirements.md). Pure UI/copy rules are `ui`; explicitly
replaced historical rules are `superseded`. Initially architectural requirements
with no implementation evidence become `gap` after the evidence pass, and are
reported individually. Do not invent a fifth scope or fake architecture links.
Explicit scope fields require a scope-capable CLI/schema; if unavailable, report
the prerequisite before writing scoped requirements. Do not edit the CLI/schema
or silently discard classifications to get a pass.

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
Deployable, Entrypoint, Component and Prompt nodes. Assess consumers transitively
from deployable Entrypoints, per package: a package reached from exactly one
deployable belongs to that deployable; one reached from several is shared.
For qualifying modules in such a shared package, use `components/<package-slug>.yaml`
and IDs `<package-slug>.<module-slug>` (for example
`services.invoice-extraction`, `api.invoicing-email-intake`). These shared nodes
have no `runs_in`; reach them through calls starting at the deployables'
Entrypoints. For code or prompts outside a declared workspace package, assess
consumers per containing code/prompt directory: exactly one means deployment
ownership; several mean using that directory's basename as the shared domain
(`common/` → `common`, `prompts/x.md` → `prompts.x`). Shared
directory nodes also have no `runs_in`. Do not assign shared code to the first
consumer or duplicate it.
Omit empty domains. Resolve ownership from consumers before allocating IDs.

Apply the exact [naming rules](references/naming.md): the node's own declared name
has precedence; strip deployment interpolation and evidenced environment/prefix
tokens before slugging; use compact semantic names, never flattened full paths.
Different concrete kinds sharing a name use the concrete-kind suffix, e.g.
`data.docuseal-database` and `data.docuseal-bucket`. Keep established IDs after
renames in incremental work.

Apply this granularity:

| Core kind | One node per |
| --- | --- |
| Deployable | Independently deployed service, worker, function bundle or scheduled job |
| Entrypoint | Router/controller module, consumer adapter or executable script; never a route or function |
| Component | Service module that realizes a requirement OR is called directly by an Entrypoint, subject to the exclusions below |
| DataStore | Logical database or bucket; never a separate table, even when a PRD names it |
| Queue | Queue, topic, asynchronous bus or table used as a queue (classify table queues here) |
| External | Third-party system, regardless of number of API operations |
| Prompt | Versioned prompt file |

A Component must satisfy that inclusion rule. Never create Component nodes for
helpers, utilities, repositories, DTOs, mappers, clients, formatters or validators,
even when called directly. Represent a client by the observed relation from its
architectural caller to the target External, not by a client-wrapper Component.
Classify behavior rather than filenames: a qualifying module with its own service
behavior (for example building a receipt) plus an External call is a Component;
a pure forwarding/transport wrapper without that behavior is an excluded client.
Trace through excluded plumbing to retain the meaningful call/read/write relation.
Do not recursively turn every imported or called module into a Component.
Ordinary tables belong to their logical database; mention PRD-named tables in
its description when useful. Only a table used as a queue gets its own node,
with core Queue (`table_queue`), never core DataStore.

Use `version: 1`, `domain`, `nodes`, `relations` in each file. Every node has a
short name, one-sentence description and the narrowest existing repo-relative
`paths` that support its architectural role. Sort each node's `paths` bytewise
(`LC_ALL=C` order) during bootstrap. Connect observed interactions only;
`runs_in` goes from owned Entrypoint/Component to its Deployable; shared-package/directory
nodes have none. Store each relation in
the source node's file; sort by `(from, kind, to)` and deduplicate. Do not repeat
derived `realized_by` or `part_of` relations in component files.

Write data, then external, then shared package/directory domains alphabetically, then
deployment domains alphabetically; sort nodes by
ID. Run `prd-twin check --root <repository-root>` after each file. During this
staged pass, record forward references and empty-realization warnings until their
owning domain is written. Fix schema/path mistakes immediately. Keep a domain
inventory and an ID ledger in the working context so a large monorepo can be
processed in bounded sections without skipping PRDs or duplicating shared nodes.

## 5. Realization

For architectural requirements, fill `realized_by` with directly realizing Entrypoint,
Component, Prompt and External nodes supported by the requirement and code.
Include an Entrypoint only when the requirement describes that trigger or intake;
an entrypoint that merely reaches the implementation is context, not realization.
Also include Queue/DataStore nodes that the requirement names or that its
realizing components write directly (through excluded plumbing only), including
enqueue/claim/ack. Do not follow calls through other Components to attribute
their writes to the requirement. Exclude unmentioned
read-only stores and never include Deployable nodes; deployment boundaries provide
context through `runs_in`. Sort the resulting IDs, including multiple domains
when necessary. Do not assign arbitrary nodes to silence a
coverage warning. Mark missing architecture implementation `scope: gap`, keep
`realized_by: []`, and report the missing evidence. Keep pure `ui` and `superseded`
requirements unlinked rather than creating architecture nodes for them. Recheck
scope against [requirements.md](references/requirements.md) after evidence review;
classification does not prove implementation or excuse unresolved diagnostics.

## 6. Validate and deliver

Run `prd-twin check --root <repository-root> --strict`. Correct evidenced manifest
mistakes and repeat, at most five repair rounds. If warnings/errors remain, stop
and report each unresolved diagnostic, assumption and missing input; strict
failure is an incomplete graph. Do not weaken the gate or fabricate evidence.
After strict success run `prd-twin view --root <repository-root>` and report the
HTML path. Generated `.prd-twin/build/` is ignored, never committed as source.

Deliver: PRDs/domains covered; assigned or disambiguated IDs and source sections;
document-selection mode and confirmed paths; requirement counts by scope and each
gap/superseded decision with evidence;
profile choices and any added concrete kinds; counts per core kind and Component
counts per deployable/shared package or directory; gaps and assumptions with evidence;
changed YAML paths; exact validation result and HTML path. Show the diff for review.
