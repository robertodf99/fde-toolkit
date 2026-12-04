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

Identify PRDs from filenames, document titles and links: PRD, product requirements,
specification, use cases, acceptance criteria. Read all matching documents across
apps/packages/docs, not just a README or the first PRD. Trace tracked spec links
and report external/unreadable documents as gaps; do not fetch private systems.
Use an available local text extractor for binary docs; if unavailable, report it.

Follow architecture evidence from deployment descriptors to runtime entrypoints,
service calls, queue producers/consumers, schemas/migrations, external clients,
and prompt loading sites. Search those tracked files with `rg` as needed.
Distinguish a database table queue from an ordinary table by enqueue/claim/ack
or equivalent producer/consumer behavior. Record paths and observed interactions;
dependencies in a package manifest alone do not prove a running integration.

Before writing, keep a compact ledger: sorted PRD paths and their modules/IDs,
deploy units and descriptors, node ID → evidence paths → owner domain, and
unresolved cross-domain links. Revisit the full inventory at the end for coverage.
When evidence disagrees, describe the mismatch instead of choosing silently.
