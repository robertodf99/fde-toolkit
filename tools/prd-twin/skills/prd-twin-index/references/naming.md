# Compact, stable architecture names

Use names from evidence, with this precedence applied to **the node itself**:
its declared deployment/service name → its declared database/table/topic/bucket
name → its declared client/target-system name → its module/file stem. A database
inside a service descriptor uses its own database name, not the service name.
Do not infer a target name just by removing `_client` from a file stem.

Normalize the selected name: lowercase ASCII, replace runs of non-alphanumerics
with `-`, trim `-`. Keep the semantic service/job/module identity. IDs have the
form `<domain>.<slug>`; a Deployable uses its domain slug as its node slug.

## Deployments

Prefer the deployment's logical service/job label over its generated runtime
name. If only a physical name is available, before normalization:

1. Remove whole `${...}` and `{{...}}` interpolation expressions and bare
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
One runtime described in several files remains one Deployable.

## Shared packages and collisions

For a shared package, take the basename of its declared package name, removing
the scope (`@example/services` → `services`); fall back to its package directory
basename. Use the qualifying module's own name as the node slug. Package paths
such as `packages/services/src/invoices/extraction.ts` belong in `paths`, never
flattened into `packages-services-src-invoices-extraction` IDs. Shared ownership
does not override the Component inclusion/exclusion rules. If two owners produce
the same domain filename, report the ownership collision before writing it.

Resolve same-domain node-name collisions in this order:

1. Recheck each node's own declared semantic name and package/domain ownership;
   imports of the same architectural module are one node, not a collision.
2. Only as a last resort for distinct nodes of the **same concrete kind** with
   indistinguishable names, prefix the shortest meaningful parent-directory
   basename that distinguishes them. Use one semantic segment, never a full path.
3. Finally, for nodes of **different concrete kinds** still sharing a name, suffix
   each with `-<concrete-kind-short>`. The short name is the concrete profile key
   with `_` replaced by `-`, without invented abbreviations: `database`, `bucket`,
   `table-queue`, etc. Thus database and bucket both named `docuseal` become
   `data.docuseal-database` and `data.docuseal-bucket`, not path-prefixed IDs.

Reserve `data` and `external` as shared resource domains. Domain collisions or
remaining node collisions are reported, not solved with numeric suffixes or
ever-longer paths. Incremental updates preserve established IDs and report any
necessary ownership move rather than renaming the whole graph to this convention.
