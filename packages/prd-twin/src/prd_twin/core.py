"""Closed vocabulary across every architecture profile."""

CORE_NODE_KINDS = (
    "Deployable", "Entrypoint", "Component", "DataStore", "Queue", "External",
    "Prompt", "Module", "Requirement",
)
CORE_RELATIONS = (
    "calls", "enqueues", "consumes", "reads", "writes", "runs_in", "triggers",
    "transitions", "realized_by", "part_of",
)
