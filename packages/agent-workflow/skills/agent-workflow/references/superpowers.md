# Superpowers selection

[Coordinator triage](../SKILL.md#coordinator-triage) governs selection.
Use equivalent repo practices first.

- Every level uses verification-before-completion. Read results before claiming
  success. [Delivery rules](delivery.md#minimum-evidence) override any demand
  to repeat a full check, including during TDD.
- N2/N3 bugs and unexpected failures use systematic-debugging. Reproduce the
  symptom, collect evidence and test the suspected cause before fixing it.
- N2/N3 features and bugs use test-driven-development. Observe a behaviour
  test fail for the expected reason, implement the minimum and retest.
- Only the N3 coordinator uses brainstorming for open design and writing-plans
  for multiple dependent tasks. Compare constraints and alternatives, define
  criteria and document dependencies, scope and validation. Respect approved
  designs and return directly to the [workflow](../SKILL.md#default-assignment).

Never invoke executing-plans. With Herdr skip subagent-driven-development
and requesting-code-review. Use [self-contained briefs](briefs.md) and
the assigned [reviewer](roles.md#contracts) instead. Finishing-a-development-branch
grants no permission to publish, merge or close work.
