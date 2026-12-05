# Concrete kind catalog

Use the first applicable specific kind below; the generic kind is the fallback
within each core group. Keep these names unchanged across repositories.

| Concrete kind | Core | Evidence / selection |
| --- | --- | --- |
| `scheduled_job` | Deployable | Deployment scheduled by cron or equivalent |
| `function_app` | Deployable | Independently deployed serverless function bundle |
| `frontend` | Deployable | Independently built/deployed web frontend |
| `mobile_app` | Deployable | Built mobile application boundary |
| `cli` | Deployable | Distributed executable/command-line application |
| `library` | Deployable | Published package or SDK, including a library-only repository |
| `contract` | Deployable | Deployed contract system, deployed on-chain link library, or factory-created contract type; never individual runtime instances |
| `worker` | Deployable | Independently running background consumer/process |
| `service` | Deployable | Other independently deployed runtime |
| `function_handler` | Entrypoint | Serverless handler entry module |
| `public_api` | Entrypoint | Exported entry module of a library/SDK |
| `router` | Entrypoint | HTTP/RPC/GraphQL router/controller or frontend/mobile route/screen group |
| `consumer` | Entrypoint | Message-consumer adapter module |
| `script` | Entrypoint | Executable job or CLI command module |
| `entrypoint` | Entrypoint | Other externally invoked module |
| `facet` | Component | Implementation behind a proxy or a contract module with its own behavior; runs_in its contract |
| `command_handler` | Component | CQRS command service realizing a requirement or directly called by an Entrypoint |
| `query_handler` | Component | CQRS query service realizing a requirement or directly called by an Entrypoint |
| `component` | Component | Other service realizing a requirement or directly called by an Entrypoint |
| `bucket` | DataStore | Object storage bucket |
| `cache` | DataStore | Logical cache instance |
| `database` | DataStore | Other logical database/storage instance |
| `table_queue` | Queue | Database table used for enqueue/claim/ack |
| `topic` | Queue | Publish/subscribe topic |
| `command_bus` | Queue | Command bus with asynchronous delivery and producer/consumer evidence |
| `queue` | Queue | Other queue or bus |
| `blockchain` | External | Network, RPC provider or indexer |
| `llm` | External | Third-party language model service |
| `external` | External | Other third-party system |
| `prompt` | Prompt | Versioned prompt file |

Architecture style is a reported inference, not a core kind: e.g. layered HTTP
service, event-driven workers, CQRS, scripts, serverless, or a mixture. A framework
dependency does not establish a style. Describe the evidence that supports it.
New concrete kinds need a reason no catalog kind fits, and must map to one of the
seven architecture core kinds. Keep the closed core and schemas unchanged.

A Component must realize a requirement OR be called directly by an Entrypoint.
All Component kinds obey the same trimming rule: never helpers, utilities,
repositories, DTOs, mappers, clients, formatters or validators, even if directly
called. Model a client integration as a relation from the architectural caller
to the External target. Shared-package services are still subject to this rule;
package location alone does not make a module an architecture node.
Apply eligibility per package before grouping. Group when one deployable/package/
directory owner has more than **40 eligible Components**: one Component per service
directory, with their evidence paths and observed relations. At 40 or fewer, keep
eligible modules separate. When one directory alone holds more than 40 eligible
modules, use filename-prefix grouping below, even when the owner has other
directories. Smaller service directories may still be grouped normally.
Report original/grouped counts and membership. Do not group unrelated behavior or
promote excluded plumbing to meet a count. Facets follow the exception below;
incremental work follows the [existing-sibling rule](../../prd-twin-update/SKILL.md#2-map-paths-and-decide-whether-architecture-changed).
A qualifying module that builds a receipt or otherwise performs its own service
behavior and also calls an External is a Component. A pure forwarding/transport
wrapper is a client. Use observed behavior, not a filename suffix or the presence
of a network call alone, to distinguish the two.

### Large flat directories

Use the stdlib-only [grouping helper](grouping.py) with the already-eligible,
repo-relative module paths from one directory. It groups supplied filenames;
eligibility and factual descriptions still require code evidence.

1. Remove the extension and trailing test/spec markers from the base name. Split
   on `-`, `_`, `.`, and camelCase/acronym boundaries; lowercase the tokens.
2. Skip consecutive generic leading tokens: `index`, `main`, `utils`, `util`,
   `helpers`, `common`, `types`, `get`, `set`, `create`, `update`, `delete`, `list`,
   `handle`, `use`. Start each module at its next meaningful token.
3. Bucket by the first token. At least 3 modules form a group; a bucket with more
   than 40 splits by the next token, recursively using prefixes of 2, 3, ... tokens.
   Buckets below 3 or modules with no further qualifying prefix stay individual.
4. Group name is `<directory>-<prefix-tokens-joined-by-hyphens>`, normalized by
   [naming.md](naming.md); ID is `<domain>.<group-name>`. Paths are the sorted member
   paths; derive the description from their behavior and retain observed relations.
   Report every group's count/member paths and the individual leftovers.

The same file list gives the same groups regardless of input order. For example,
25 `alpha-*` and 25 mixed `beta-report-*`/`beta-sync-*` modules form alpha and beta
groups; two gamma modules stay individual. A 45-module delta family splits again.

Run with the locked toolkit Python, resolving the skill's physical source first:

```sh
uv run --project <physical-skill-directory>/../.. --locked python \
  <physical-skill-directory>/references/grouping.py < eligible-paths.json
```

Stdin is a JSON object with `paths` (eligible path strings); optional `directory`
supplies the name for repo-root files. Output has `groups` and `individuals`.
Group `prefix`/`count` fields are report metadata, not manifest fields. Author only
normal Component fields. Naming collisions/unknown directory names are reported,
not guessed. Update can pass `path` plus existing report `groups` instead: the
helper returns a matching group name or null and leaves every group unchanged.
Recover prefixes from existing group names/member tokens if the report is absent;
report ambiguity. Preserve established IDs and use the update rules below.

DataStore nodes represent logical databases, buckets or caches only. Ordinary tables are
never nodes even when a PRD names them; mention them in the database description
when useful. A database table used as a queue is a `table_queue` mapped to Queue.
Do not add a concrete table-to-DataStore alias to evade this granularity rule.
Declared infrastructure with no evidenced code consumer (for example an unused
IaC bucket) is reported as unused infrastructure, not added as a node.

A command bus maps to Queue only when evidence shows asynchronous delivery
(for example a broker, buffer or persisted pending commands). An in-process
mediator that synchronously dispatches to handlers is modeled as `calls` between
the caller and handler; it does not create a Queue node just because it is named
Bus or Mediator.

Relations use their core names one-to-one: `calls`, `enqueues`, `consumes`,
`reads`, `writes`, `runs_in`, `triggers`, `transitions`, `realized_by`, `part_of`.
The last two are derived from requirements; do not author them in components.
Direction: caller → callee, producer → queue, consumer → queue, reader/writer →
store, entrypoint/component → deployable. Use triggers/transitions only when the
corresponding architectural interaction is observed, not for incidental code flow.

## Stack guidance

Serverless uses `function_app` plus `function_handler`. Frontend/mobile route
modules are Entrypoints, not one node per UI component. A monorepo frontend is
its own Deployable calling the API router. CLI command modules are scripts;
a library-only repo uses a library boundary plus its exported public_api module.

## Package boundaries

Distinguish a published SDK/library from private
workspace packages. A published package has a `library` Deployable and hosted
`public_api` Entrypoints even when its implementations live in shared code.
A private workspace package reached transitively from one app belongs to that
app; one reached from several apps has a shared domain and no `runs_in`.
`private: true` establishes a private workspace package, not a published library.
Publication needs `publishConfig`, release or registry evidence; `exports` alone
and workspace location are insufficient. Exports define the public interface
after publication has been established.
A Solidity link library deployed to its own address is `contract`, not `library`.

## Contract boundaries

For smart contracts, create one contract boundary for each system deployed by
repo scripts (proxy/diamond with facets, or standalone contract), plus one per
factory-created contract **type**, never per runtime instance. A factory itself
is a separate deployed system when deployment evidence establishes it.
Use `calls` from the factory boundary to the created-type boundary.
Qualifying facets run in their contract. Large facet sets are allowed as a
reported exception to the Component target; group facets only when they are
variants of the same behavior, never just to reduce their count.
Off-chain code calls in-repository facets directly; it calls a blockchain External
only for out-of-repository contracts or raw RPC/indexing. Event listeners read
the blockchain External. Neither the network nor every ABI method is a Deployable.
All mappings use the unchanged closed core; never add a core kind for a stack.
