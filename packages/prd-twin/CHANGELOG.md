# Changelog

Curated PRD Twin changes. GitHub releases also include generated repository notes.

## 0.10.0

- Add `prd-twin --version` and keep package metadata in sync.
- Install the CLI and agent skills from `prd-twin-vX.Y.Z` tags without a clone.
  Preview by default; owned copies use SHA-256 markers for upgrades and removal.
- Publish package releases with generated notes, without changing GitHub Latest.
  Existing YAML and SQLite formats are unchanged.

## 0.9.0

Ship the prebuilt React view and local read-only flow chat. Existing YAML and
SQLite formats are unchanged.

## 0.8.0

Add optional requirement `flow` steps and a requirement Flow tab. Pin a reviewed
0.8.0-or-newer toolkit commit when using `flow`; older CLIs reject it.
Rebuild existing SQLite indexes with 0.8.0 for schema 4 and its flow tables.

## 0.7.0

Add optional node `technology`. Pin a reviewed 0.7.0-or-newer toolkit commit
when using this field; older CLIs reject it.

## 0.6.0

Remove the `export` command and its flags. Use `prd-twin view` for the interactive
HTML graph, the only diagram output; update scripts that ran `export`.

## 0.5.0

Warn for each `realized_by` target whose core is not Component or Entrypoint,
including inferred capabilities. Existing twins should link the realizing logic
and retain resource interactions in component relations; `check --strict` fails
until invalid links are corrected.

## 0.4.0

Add optional document/module descriptions and warn when missing. Pin a reviewed
0.4.0-or-newer toolkit commit when using these fields; older CLIs reject them.
For existing twins, bump the pinned toolkit to 0.4.0 and backfill document/module
descriptions in the same change; until backfilled, `check` warns and `--strict` fails.

## 0.3.0

Add optional product areas for HTML clouds. Pin a reviewed 0.3.0-or-newer toolkit
commit when using `areas`/`area`; older CLIs reject them.

## 0.2.0

Add requirement source/evidence and optional membership. Pin a reviewed
0.2.0-or-newer toolkit commit in CI when using these fields; older CLIs reject them.
