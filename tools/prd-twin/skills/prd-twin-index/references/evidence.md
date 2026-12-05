# Tracked evidence inventory

From the repository root, collect this inventory before reading domains:

```sh
git ls-files | LC_ALL=C sort
git ls-files -- '*.md' '*.mdx' '*.rst' '*.txt' '*.adoc' '*.pdf' '*.docx' | LC_ALL=C sort
git ls-files -- '*Dockerfile*' '*compose*.yml' '*compose*.yaml' '*.tf' '*.tf.json' '*cron*' '*Procfile*' '*Chart.yaml' '*values*.yaml' '*deployment*.yaml' '*deployment*.yml' '*serverless*' '*vercel.json' '*package.json' '*pyproject.toml' '*Cargo.toml' '*go.mod' '*.csproj' '*pom.xml' | LC_ALL=C sort
git ls-files -- '*.yaml' '*.yml' '*.json' '*.toml' '*.sql' '*.py' '*.ts' '*.tsx' '*.js' '*.go' '*.rs' '*.java' '*.kt' '*.cs' '*.rb' '*.php' '*.sh' '*prompt*' | LC_ALL=C sort
```

Git pathspec `*` spans directories here. The first, complete list is the coverage
check: inspect relevant formats omitted by the narrower lists (for example a
custom deployment extension, Helm templates, nested specs or prompt `.jinja`
files). These are candidate paths, not permission to read every file. Exclude
`.git/`, `.prd-twin/build/`, generated outputs, `vendor/`, `node_modules/`,
`.venv/`, lockfiles, `.env*`, credentials, keys, dumps, logs and real data.
Read applicable repo instructions and ignore rules before opening candidates.
Never execute application code or deployment commands to discover architecture.

Identify candidate PRDs from filenames, titles and content: PRD, product
requirements, specification, use cases, acceptance criteria. Propose paths with
one-line reasons across apps/packages/docs, not just the first PRD. Exclude
drafts, notes, ADRs and READMEs unless they state requirements. Follow the
[selection gate](requirements.md): stop for confirmation unless the caller gave
an explicit list/globs, then extract only from that selection. Do not silently add
linked documents; report external/unreadable candidates without fetching private systems.
Use an available local text extractor for binary docs; if unavailable, report it.

Follow architecture evidence from deployment descriptors to runtime entrypoints,
service calls, queue producers/consumers, schemas/migrations, external clients,
and prompt loading sites. Search those tracked files with `rg` as needed.
Distinguish a database table queue from an ordinary table by enqueue/claim/ack
or equivalent producer/consumer behavior. Record paths and observed interactions;
dependencies in a package manifest alone do not prove a running integration.
Ordinary tables, including PRD-named ones, remain inside their logical database
description. Only a queue table is a separate node, with core Queue.

For monorepos, read tracked workspace/package manifests and trace actual consumers
of qualifying service modules. Trace usage transitively from deployable Entrypoints
and aggregate consumers per package; one consumer means deployment ownership,
several mean a shared-package owner. Outside a declared package, aggregate shared
code/prompts per containing directory and use its basename. Do not duplicate
shared nodes under each consumer. Traverse helpers/repositories/clients
to understand the interaction, but do not promote that plumbing into Components.
Read logical resource labels and tracked prefix/environment definitions before
normalizing deployment names; never expand templates from real environment data.
Two functional/technical documents headed with the same use-case code remain two
document records; distinguish a repeated reference from a distinct requirement
before deciding whether its explicit ID really collides.

Before writing, keep a compact ledger: sorted PRD paths and their modules/IDs,
deploy units and descriptors, node ID → evidence paths → owner domain, and
unresolved cross-domain links. Revisit the full inventory at the end for coverage.
When evidence disagrees, describe the mismatch instead of choosing silently.
