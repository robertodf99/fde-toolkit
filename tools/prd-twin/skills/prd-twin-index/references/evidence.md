# Tracked evidence inventory

From the repository root, collect this inventory before reading domains:

```sh
git ls-files | LC_ALL=C sort
git ls-files -- '*.md' '*.mdx' '*.rst' '*.txt' '*.adoc' '*.pdf' '*.docx' | LC_ALL=C sort
git ls-files -- '*Dockerfile*' '*compose*.yml' '*compose*.yaml' '*.tf' '*.tf.json' '*cron*' '*Procfile*' '*Chart.yaml' '*values*.yaml' '*deployment*.yaml' '*deployment*.yml' '*serverless*' '*vercel.json' '*package.json' '*pyproject.toml' '*Cargo.toml' '*go.mod' '*.csproj' '*pom.xml' 'hardhat.config.*' '*foundry.toml' '*serverless.yml' '*template.yaml' '*cdk.json' '*app.json' '*AndroidManifest.xml' '*Info.plist' '*pubspec.yaml' | LC_ALL=C sort
git ls-files -- '*.yaml' '*.yml' '*.json' '*.toml' '*.sql' '*.py' '*.ts' '*.tsx' '*.js' '*.go' '*.rs' '*.java' '*.kt' '*.cs' '*.rb' '*.php' '*.sh' '*.sol' '*.vy' '*.move' '*.swift' '*.dart' '*.kt' '*prompt*' | LC_ALL=C sort
```

Git pathspec `*` spans directories here. The first, complete list is the coverage
check: inspect relevant formats omitted by the narrower lists (for example a
custom deployment extension, Helm templates, nested specs or prompt `.jinja`
files). These are candidate paths, not permission to read every file. Exclude
`.git/`, `.prd-twin/build/`, generated outputs, `vendor/`, `node_modules/`,
`.venv/`, lockfiles, `.env*`, credentials, keys, dumps, logs and real data.
Read applicable repo instructions and ignore rules before opening candidates.
Never execute application code or deployment commands to discover architecture.

Identify candidate PRDs from content that specifies requirement items/feature
sections, not filenames alone. Current-feature/marketing guides and platform
prerequisites (even headed "Technical requirements") are not PRDs and do not
trigger confirmation. Propose qualifying paths with
one-line reasons across apps/packages/docs, not just the first PRD. With no
candidates, continue code-only and report it; a feature-list README is capability
evidence, not automatically a PRD. Exclude
drafts, notes, ADRs and READMEs unless they state requirements. Follow the
[selection gate](requirements.md): stop for confirmation unless the caller gave
an explicit list/globs, then extract only from that selection. Do not silently add
linked documents. External discovery is only for a caller-named folder; fetch
selected external PRDs through available MCP connectors under the
[external-document rules](requirements.md#external-prds), never outside the
connector (no curl or ad-hoc HTTP).
Use an available local text extractor for binary docs; if unavailable, report it.

Follow architecture evidence from deployment descriptors to runtime entrypoints,
service calls, queue producers/consumers, schemas/migrations, external clients,
and prompt loading sites. Search those tracked files with `rg` as needed.
Distinguish a database table queue from an ordinary table by enqueue/claim/ack
or equivalent producer/consumer behavior. Record paths and observed interactions;
dependencies in a package manifest alone do not prove a running integration.
Omit declared infrastructure with no code consumer and report it, following
[kinds.md](kinds.md). When prose and code disagree, map the code and report the
mismatch. If pinned dependencies differ from in-repo source, map that source
and report the version mismatch. When generated artifacts are absent in a fresh
clone, use tracked source definitions; never infer targets from stale comments.
Apply the [store granularity rules](kinds.md) to database evidence.

For monorepos, read tracked workspace/package manifests and trace actual consumers
of qualifying service modules. Distinguish publication evidence from private
workspace packages using [package boundaries](kinds.md#package-boundaries).
Trace private-package usage transitively from deployable Entrypoints
and aggregate consumers per package; one consumer means deployment ownership,
several mean a shared-package owner. Outside a declared package, aggregate shared
code/prompts per containing directory and use its basename. Do not duplicate
shared nodes under each consumer. Traverse helpers/repositories/clients
to understand the interaction, but do not promote that plumbing into Components.
Read logical resource labels and tracked prefix/environment definitions before
normalizing deployment names; never expand templates from real environment data.
Two functional/technical documents sharing a feature code remain two
document records; distinguish a repeated reference from a distinct requirement
before deciding whether its explicit ID really collides.

Before writing, keep a compact ledger: repo PRD paths then external URIs and their modules/IDs,
deploy units and descriptors, node ID → evidence paths → owner domain, and
unresolved cross-domain links. Revisit the full inventory at the end for coverage.
Record inaccessible documents separately from readable PRDs whose sections were
omitted; name the omitted sections and report either as a coverage limitation.
Never invent content for either case. When evidence disagrees, code wins for the
architecture; retain the PRD's source meaning and report the mismatch.

For code-only capabilities, consult non-PRD README/docs feature lists first, then
Entrypoint groups, contract facets/public interfaces and SDK/library exports.
Frontend/mobile routes are architectural entry modules, not every UI component.
Trace serverless deployment descriptors to function handlers. For contract systems,
read deployment scripts, proxy/diamond/facet wiring and factory-created types,
following [contract boundaries](kinds.md#contract-boundaries); omit runtime
instances. Off-chain code calls in-repository facets directly; use a blockchain
External for out-of-repository contracts, raw RPC/indexing and event reads.
Published package exports and CLI command modules provide boundaries even without
a long-running server. Do not execute builds, deployment scripts or chain calls.
