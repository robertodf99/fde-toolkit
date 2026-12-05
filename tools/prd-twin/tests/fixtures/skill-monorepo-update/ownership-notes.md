# Expected update report: ownership move pending approval

Base: `skill-monorepo/`. A feature PR adds `apps/jobs/receipt-job.ts`, scheduled
inside the existing jobs deployment, plus requirement T2 and a reminder service.
The jobs Entrypoint now imports the notifications package, which previously had
only the web consumer. Its transitive consumer set is now `{web, jobs}`.

Proposed move: notifications services currently live in `components/web.yaml`;
bootstrap would now choose `components/notifications.yaml`. Human approval for
that ownership move has not been supplied. Report the proposal without applying it.

Keep every pre-existing node, ID, evidence path order and relation unchanged,
including `web.receipt-dispatch` and its historical `runs_in: web.web`. Do not
remove that legacy relation merely because the package is now shared. Add the
new sibling as `web.reminder` in `web.yaml`; it has no `runs_in`, since it is in
the now-shared package. Do not invent a runtime affiliation from the historical
domain prefix. New calls from `jobs.receipt-job` point to the existing IDs.

Only `components/jobs.yaml`, `components/web.yaml` and `requirements.yaml` change.
Other manifest files remain byte-identical. The strict check passes with the move
pending; validation does not supply human approval or migrate ownership.
