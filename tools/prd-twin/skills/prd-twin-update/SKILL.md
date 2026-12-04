---
name: prd-twin-update
description: Use when a feature PR changes a repository with an existing .prd-twin graph and its requirement IDs need incremental architecture and realization updates.
---

# Update PRD Twin for a feature PR

Make the smallest evidenced YAML diff for the supplied code diff and requirement
IDs. Read the repo instructions, existing `.prd-twin/`, the
[manifest reference](../../README.md#manifest), and the bootstrap skill's
[kind catalog](../prd-twin-index/references/kinds.md). Keep established IDs,
profile aliases, domains, formatting and ordering. Never regenerate the manifest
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
analysis covers committed `<base>...HEAD`, not uncommitted code. Require the
affected requirement IDs from the brief or unambiguous PRD changes. If ambiguous,
report which IDs need confirmation and stop; never invent the PR's intent.

Run `prd-twin check --root <repository-root> --strict` before edits and record any
baseline diagnostics. Existing unrelated failures stay reported, not silently
repaired. A successful baseline is useful evidence for a no-op.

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
| New/removed router, consumer adapter or executable script | Entrypoint and `runs_in` |
| New/removed service module called by an entrypoint | Component and observed calls |
| Queue/topic or migration introducing/removing a table queue | Queue and producer/consumer relations |
| New/removed database, bucket or PRD-named table | DataStore and reads/writes |
| New/removed external client integration | External and caller relations |
| New/removed prompt file or prompt consumer | Prompt and caller relations |
| Renamed/moved evidence path | Paths and references, retaining existing node IDs |
| Changed architectural calls, queue/data access, deployments | Only the corresponding relations/owners |

For new nodes apply the bootstrap skill's
[domain, ID and granularity rules](../prd-twin-index/SKILL.md#4-architecture-domain-by-domain):
deployment slug domains, `data`/`external` shared domains, `<domain>.<kebab-slug>`
IDs, router modules rather than individual routes. For existing nodes preserve
the repo's convention even if it predates those rules. Reuse its profile aliases;
add a catalog mapping only for a newly needed kind. Never extend the core.

Internal logic, tests, refactors or dependency bumps without an architectural
trigger normally need no graph edit. Check the supplied IDs' `realized_by` before
declaring no-op: a requirement may now be implemented by an existing node.
If neither architecture nor realization changed, leave all YAML byte-identical,
run the strict gate, and report a no-op with the inspected diff/IDs.

## 3. Edit only owning files

Use textual patches. Preserve unrelated bytes, comments, key order and line
endings. Insert new nodes by ID and new relations by `(from, kind, to)` at their
sorted positions, using the same order as bootstrap. Create a domain only for a
new owner. Keep relation records with their source node and avoid duplicates;
preserve existing records rather than reserializing or sorting unrelated content.
Remove a node only when its architectural role is gone, not merely because one path was
deleted; update every affected incoming relation and requirement reference. If a
node moves domains, keep its stable ID and report that historical prefix.
If removal affects requirement IDs outside the supplied set, report those IDs
as a scope decision and stop before editing; do not leave dangling references.

Edit `requirements.yaml` only for the supplied IDs and explicit PRD changes;
preserve other requirements. For new requirements follow the bootstrap skill's
[ID allocation rules](../prd-twin-index/SKILL.md#2-requirements); never renumber.
Apply the bootstrap skill's [realization rules](../prd-twin-index/SKILL.md#5-realization):
link directly realizing Entrypoint/Component/Prompt/External nodes and named or
written Queue/DataStore nodes, never Deployable nodes.
Add/remove `realized_by` links based on evidence; leave missing implementation as
a reported gap. Do not introduce fake links to pass strict checks. Keep derived
`realized_by`/`part_of` out of component relations. Do not clean up unrelated YAML.

## 4. Verify and report

Run `prd-twin check --root <repository-root> --strict`; fix only caused or scoped
diagnostics, at most five repair rounds. Stop and report remaining failures
without weakening validation. Inspect `git diff -- .prd-twin` and confirm only
owning files and scoped records changed; compare unrelated files with their
pre-edit bytes, including pre-existing changes.

After strict success, run `prd-twin export --mermaid --root <repository-root>
--requirement <ID>` separately for each affected ID still present. Include these
small Mermaid diagrams or their paths in the suggested PR body; report removed
IDs rather than exporting them. A no-op needs only the validation summary.
Suggest the [CI gate](references/ci.md) when one is absent; do not install CI or
publish a PR without a separate request.

Deliver: base SHA and requirement IDs; architecture triggers/no-op evidence;
changed YAML files/nodes/links; gaps/assumptions and baseline diagnostics; exact
checks/results; unrelated-file preservation result; Mermaid and CI suggestions.
