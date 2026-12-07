# Element names and descriptions

## Descriptions

For documents, modules and requirements/capabilities, the title/name is a short
label summarizing what its body describes, never a truncated copy of the description.
Document titles keep the source document's own title.
Module names label what the section covers, without section
numbering (e.g. a `13.` prefix); keep feature codes only when meaningful. Requirement
and capability titles name the behaviour in at most about 8 words (e.g.
"Duplicate unlinked invoices become duplicated"). Architecture node names follow
[Compact, stable names](#compact-stable-names). Keep IDs stable when names change.

Use the source document's language for documents, modules and document requirements;
use the project's language for inferred capabilities and architecture nodes.
This applies to both titles/names and descriptions.

Descriptions use 2–3 short sentences (requirements/capabilities may use 2–4), in prose only:
what it covers or does, the flow/use case it belongs to, and its most important
connections to other elements. Omit IDs, paths and exhaustive relation lists.
Include the relevant context for each type:

- Documents: the product area and main modules.
- Modules: key requirements and the Components or qualifying Entrypoints that realize them.
- Requirements/capabilities: what the requirement asks for, the flow/situation it
  applies to, and the key condition or acceptance criterion; include main realizing
  components only when realized.
- Architecture nodes: what they do, which flow/use case or requirement area needs
  them and why, and their 2–3 most important collaborators, named in prose.

Name realizing components in requirement/capability or module descriptions only
when supported by actual realization links. Write this detail after mapping, or
refresh descriptions once architecture links exist. Never invent links or realizing
components for gap, ui or superseded records.

Ground statements in source content and code evidence. For example, an architecture description:
"Generates invoices for the billing flow. Called by the invoicing service;
stores results in the documents bucket." Refresh affected titles and descriptions
when coverage, roles or key connections change.

## Compact, stable names

Use names from evidence, with this precedence applied to **the node itself**:
its declared deployment/service name → its declared database/table/topic/bucket
name → its declared client/target-system name → its module/file stem. A database
inside a service descriptor uses its own database name, not the service name.
Do not infer a target name just by removing `_client` from a file stem.

For SDK Entrypoints prefer the public export name over its implementation class
(an export `ItemProcessor as ItemApi` uses `item-api`). Before lowercasing,
split CamelCase/PascalCase word boundaries, including acronym-to-word boundaries:
`ItemProcessor` → `item-processor`, `HTTPServer` → `http-server`.
Then lowercase ASCII, replace runs of non-alphanumerics
with `-`, trim `-`. Keep the semantic service/job/module identity. IDs have the
form `<domain>.<slug>`; a Deployable uses its domain slug as its node slug.

## Deployments

Prefer the orchestrator's logical service/job name over its generated runtime
name or Docker build-directory name. If only a physical name is available,
before normalization:

1. Remove whole `${...}` and `{{...}}` template expressions and bare
   `var.<identifier>` / `local.<identifier>` references. Do not evaluate templates
   or read runtime settings to expand them.
2. Remove separate environment/prefix tokens whose role is established by tracked
   configuration (`environment`, `env`, `stage`, `prefix`, `project_prefix`),
   including their literal configured values. Do not strip arbitrary words just
   because they could be a prefix; retain semantic service words.
3. Use the remaining semantic service/job name. If nothing remains, fall back to
   its logical resource label, then the directory basename containing its runtime
   start command. If the identity is still unclear, report it rather than guess.

For example `${var.project_prefix}-${var.environment}-web` becomes `web`;
`demo-preview-{{region}}-jobs` becomes `jobs` when tracked configuration declares
`project_prefix: demo` and `environment: preview`. A name expression combining
`local.project_prefix`, `var.environment` and the literal `web` also yields `web`.
Environment variants of one service, such as `web-staging` and `web-prod`, are
ONE Deployable `web`; confirm the common service identity from entrypoint/build
evidence and keep all relevant descriptor paths. One runtime described in several
files also remains one Deployable. Do not treat different environments as genuine
duplicates merely because their descriptors are separate.

For genuinely independent deployment units whose semantic names still collide,
prefix each domain slug with its normalized repo-relative deployment descriptor
path without extension, as in `deploy-east-web` / `deploy-west-web` for distinct
`web` units described by `deploy/east.yaml` / `deploy/west.yaml`. This descriptor
prefix is the deployment-identity exception to the compact module-ID rule; never
flatten implementation paths into Component IDs. If a collision remains (for
example both independent units share a descriptor), report it rather than guess.

## Shared packages and collisions

Determine the deployable consumers by tracing transitive usage from Entrypoints,
including calls/imports through other packages, and aggregate that set per package.
A private package used by exactly one deployable belongs to that deployment domain,
even under `packages/`; one used by several is shared. Apply the
[published/private package distinction](kinds.md#package-boundaries) first:
a published facade's public_api stays hosted by its library even if its
implementations are shared. Do not move that public boundary into a consumer app.

For a shared package, take the basename of its declared package name, removing
the scope (`@example/services` → `services`); fall back to its package directory
basename. Outside a declared workspace package, aggregate usage per containing
code/prompt directory and use its basename when shared: `common/` → `common`,
`prompts/extract.md` → `prompts.extract`. These shared nodes have no `runs_in`.
Use the [service-area rules](kinds.md#component-service-areas) for Component slugs;
other nodes use their own names. Package paths
such as `packages/services/src/items` belong in `paths`, never flattened into
`packages-services-src-items` IDs. Shared ownership
does not override the [Component rules](kinds.md). If two owners produce
the same domain filename, report the ownership collision before writing it.

Resolve same-domain node-name collisions in this order:

1. Recheck each node's own declared semantic name and package/domain ownership;
   imports of the same architectural module are one node, not a collision.
2. Only as a last resort for distinct nodes of the **same concrete kind** with
   indistinguishable names, prefix the shortest meaningful parent-directory
   basename that distinguishes them. Use one semantic segment, never a full path.
3. Finally, for nodes of **different concrete kinds** still sharing a name, suffix
   each non-Deployable with `-<concrete-kind-short>`. The Deployable is exempt and
   keeps `<domain>.<domain>`; a colliding Component gets the suffix instead.
   The short name is the concrete profile key
   with `_` replaced by `-`, without invented abbreviations: `database`, `bucket`,
   `table-queue`, etc. Thus database and bucket both named `assets` become
   `data.assets-database` and `data.assets-bucket`, not path-prefixed IDs.

Reserve `data` and `external` as shared resource domains. After resolving genuine
deployment duplicates with the descriptor prefix above, other domain collisions
or remaining node collisions are reported, not solved with numeric suffixes or
ever-longer paths. Incremental updates preserve established IDs and report any
necessary ownership move rather than renaming the whole graph to this convention.
Follow the [update ownership rule](../../prd-twin-update/SKILL.md#2-map-paths-and-decide-whether-architecture-changed):
pending human approval, preserve existing nodes and place new siblings in their
existing domain instead of applying an automatic ownership migration. New siblings
in a now-shared package/directory have no `runs_in`, despite that historical
prefix; preserve the existing nodes' legacy `runs_in` until the move is approved.

Reserve `cap` for inferred capability IDs. Derive a stable kebab-case verb-object
or resource title (`cap.manage-items`, `cap.transfer-items`), not a route, function
signature or full path. Merge CRUD operations into one feature area.
Report collisions and keep established slugs on updates; inferred capabilities
have no document/module IDs and never masquerade as PRD requirements.
