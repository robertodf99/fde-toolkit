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
| `worker` | Deployable | Independently running background consumer/process |
| `service` | Deployable | Other independently deployed runtime |
| `function_handler` | Entrypoint | Serverless handler entry module |
| `public_api` | Entrypoint | Exported entry module of a library/SDK |
| `router` | Entrypoint | HTTP/RPC/GraphQL router/controller subdirectory or loose root module; frontend/mobile route/screen group |
| `consumer` | Entrypoint | Message-consumer adapter module |
| `script` | Entrypoint | Executable job or CLI command module |
| `entrypoint` | Entrypoint | Other externally invoked module |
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
| `llm` | External | Third-party language model service |
| `external` | External | Other third-party system |
| `prompt` | Prompt | Versioned prompt file |

Architecture style is a reported inference, not a core kind: e.g. layered HTTP
service, event-driven workers, CQRS, scripts, serverless, or a mixture. A framework
dependency does not establish a style. Describe the evidence that supports it.
New concrete kinds need a reason no catalog kind fits, and must map to one of the
seven architecture core kinds. Keep the closed core and schemas unchanged.

A Component must realize a requirement OR be called directly by an Entrypoint.
Only Component and Entrypoint cores may occur in `realized_by`; an Entrypoint
must describe the required trigger/intake (or the exposure chain of an inferred
capability). DataStore, Queue, External, Prompt and Deployable nodes never realize
requirements; retain their interactions through the realizing component's
`calls`, `reads`, `writes`, `enqueues`, `consumes` and `runs_in` relations.
All Component kinds obey the same trimming rule: never helpers, utilities,
repositories, DTOs, mappers, clients, formatters or validators, even if directly
called. Model a client integration as a relation from the architectural caller
to the External target. Shared-package services are still subject to this rule;
package location alone does not make a module an architecture node.
A module that builds a receipt or otherwise performs its own service behavior
and also calls an External qualifies for inclusion in its area's Component.
A pure forwarding/transport wrapper is a client. Use observed behavior, not a filename suffix or the presence
of a network call alone, to distinguish the two.

## Technology

Set optional `technology` on Deployable, DataStore, Queue and External nodes when
code/config evidence names it: dependency manifests, IaC, docker-compose,
connection settings or SDK clients. Use one canonical product name (PostgreSQL,
not postgres; Azure Service Bus; Redis): the most specific product/framework
identifying the node. Omit it on Entrypoint, Component and Prompt unless their
technology differs from their Deployable's. Never guess; omit unevidenced values.
This field requires PRD Twin 0.7.0 or newer; keep manifest `version: 1`.

## Component service areas

Apply eligibility per package, then always create one Component per service area,
even for small owners. Use the most specific conventional code root that exists:
Java `src/main/java/<group path>` (checked before `src/`), `src/`, `lib/`, `app/`,
Go `internal/`, or the Python package directory; otherwise use the package root.
Descend while the root holds a single subdirectory and no eligible files.
An area is a top-level subdirectory of that root containing at least one eligible
module, including nested modules. Loose eligible root files join the sibling area
whose slug equals the leading filename slug tokens after [naming.md](naming.md)
normalization, including CamelCase splitting; the longest matching area wins
(`user-profile-service.ts` → `user-profile/`). Match the directory slug, not a
kind-suffixed node ID. Unmatched files merge into `core/` only when it qualifies
as an area; otherwise they form one `<domain>.core` node.

Use `<domain>.<area-slug>` IDs, normalizing the directory basename with
[naming.md](naming.md); use its existing kind-suffix rule for a collision with the
Deployable. Name the node after the area (`core` for the root group) and describe
the behavior of its eligible modules. Area `paths` list the area directory plus
any matched loose root files in bytewise order; the checker accepts directories.
A root-only core lists its loose files in bytewise order. Retain observed relations
without promoting excluded plumbing.
Aim for a few Components per package; report owners above roughly 15 Components
without automatically splitting areas. Incremental work follows the
[update stability rules](../../prd-twin-update/SKILL.md#2-map-paths-and-decide-whether-architecture-changed).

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
store, loader → prompt (`reads`), entrypoint/component → deployable. Use
triggers/transitions only when the corresponding architectural interaction is observed, not for incidental code flow.

## Stack guidance

For backend routers/controllers, create one Entrypoint per subdirectory of the
router root (for example `routes/users`); loose root router modules remain one each.
The backend router root is the shallowest directory holding only router/controller
modules; in feature-folder layouts (controllers beside services), keep one
Entrypoint per controller module. Frontend/mobile routes follow the
[route-group rules](#frontendmobile-route-groups).
Serverless uses `function_app` plus `function_handler`. A monorepo frontend is
its own Deployable calling the API router. CLI command modules are scripts;
a library-only repo uses a library boundary plus its exported public_api module.

## Frontend/mobile route groups

Create one `router` Entrypoint per first route segment under the frontend/mobile
routes root, not per route file or UI component. For nested folder routes, use the
top-level subdirectory. For flat file routes, take the first dot-delimited token
of the file stem and normalize it with [naming.md](naming.md):
`routes/suppliers.new.tsx`, `routes/suppliers.$id.tsx` and
`routes/suppliers.renewals.tsx` all belong to `<frontend>.suppliers`.
Before normalization, skip leading dot/segment tokens starting with `_` and use
the next token; files with only pathless tokens join home.
For folder basenames, also take the first dot-delimited token before
[naming.md](naming.md) normalization (`routes/suppliers.$id/route.tsx` → `suppliers`);
folder and flat-file routes with the same segment share one node.
Root-level index, root and layout-only files
(such as `_index.tsx`, `index.tsx`, `root.tsx` and `_layout.tsx`), plus root `$`
splat routes, join a single `<frontend>.home` Entrypoint.
For app-directory routers (Next.js/Expo), skip `(group)` folders, ignore `@slot`
and `_private` folders, descend through a lone dynamic top-level folder, put root
page/layout/catch-all files in home, and apply the backend router rule to `app/api`
handlers.

Use the segment as the node name and `<frontend>.<segment-slug>` as its ID,
applying the existing [collision rules](naming.md#shared-packages-and-collisions).
For `paths`, list the group's route files in bytewise order for flat routes, or
the top-level subdirectory for folder routes; mixed groups list both, bytewise.
The home group lists its root-level route files in bytewise order.
Incremental changes follow the
[update stability rules](../../prd-twin-update/SKILL.md#2-map-paths-and-decide-whether-architecture-changed).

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
