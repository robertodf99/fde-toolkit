# Concrete kind catalog

Use the first applicable specific kind below; the generic kind is the fallback
within each core group. Keep these names unchanged across repositories.

| Concrete kind | Core | Evidence / selection |
| --- | --- | --- |
| `scheduled_job` | Deployable | Deployment scheduled by cron or equivalent |
| `function_app` | Deployable | Independently deployed serverless function bundle |
| `worker` | Deployable | Independently running background consumer/process |
| `service` | Deployable | Other independently deployed runtime |
| `router` | Entrypoint | HTTP/RPC router or controller module |
| `consumer` | Entrypoint | Message-consumer adapter module |
| `script` | Entrypoint | Executable command/job script |
| `entrypoint` | Entrypoint | Other externally invoked module |
| `command_handler` | Component | CQRS command service realizing a requirement or directly called by an Entrypoint |
| `query_handler` | Component | CQRS query service realizing a requirement or directly called by an Entrypoint |
| `component` | Component | Other service realizing a requirement or directly called by an Entrypoint |
| `bucket` | DataStore | Object storage bucket |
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
All Component kinds obey the same trimming rule: never helpers, utilities,
repositories, DTOs, mappers, clients, formatters or validators, even if directly
called. Model a client integration as a relation from the architectural caller
to the External target. Shared-package services are still subject to this rule;
package location alone does not make a module an architecture node.
A qualifying module that builds a receipt or otherwise performs its own service
behavior and also calls an External is a Component. A pure forwarding/transport
wrapper is a client. Use observed behavior, not a filename suffix or the presence
of a network call alone, to distinguish the two.

DataStore nodes represent logical databases or buckets only. Ordinary tables are
never nodes even when a PRD names them; mention them in the database description
when useful. A database table used as a queue is a `table_queue` mapped to Queue.
Do not add a concrete table-to-DataStore alias to evade this granularity rule.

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
