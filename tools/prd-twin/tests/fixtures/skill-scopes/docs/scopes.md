# Requirement scope examples

## Order behavior and presentation

A1: Accept an order and queue it for enrichment.
A2: Record an audit event in the audit table when an order is accepted.
U1: Show Cancel as the button label.
H1: Enrich orders synchronously. Historical: this rule is replaced by A1.
G1: Escalate delayed orders to an operator.

Acceptance notes: A1 omits scope to exercise the architecture default; A2 makes
it explicit. U1 is pure UI copy. H1 has a documented replacement, rather than
being classified by age. G1 is architectural, but no fixture implementation
provides an escalation path. Keep U1/H1/G1 unlinked and report the gap.
