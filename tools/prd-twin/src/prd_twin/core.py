"""Closed vocabulary and shared presentation across every architecture profile."""

CORE_NODE_KINDS = (
    "Deployable", "Entrypoint", "Component", "DataStore", "Queue", "External",
    "Prompt", "Module", "Requirement",
)
CORE_RELATIONS = (
    "calls", "enqueues", "consumes", "reads", "writes", "runs_in", "triggers",
    "transitions", "realized_by", "part_of",
)
# Colour and shape are keyed only by core kind, never by profile aliases.
STYLES = {
    "Deployable": ("#cbd5e1", "round-rectangle", "[{label}]"),
    "Entrypoint": ("#93c5fd", "diamond", "{{{label}}}"),
    "Component": ("#a5b4fc", "round-rectangle", "({label})"),
    "DataStore": ("#6ee7b7", "barrel", "[({label})]"),
    "Queue": ("#fcd34d", "rectangle", "[{label}]"),
    "External": ("#fda4af", "ellipse", "(({label}))"),
    "Prompt": ("#d8b4fe", "hexagon", "{{{{{label}}}}}"),
    "Module": ("#94a3b8", "round-rectangle", "[{label}]"),
    "Requirement": ("#f9a8d4", "round-rectangle", "[{label}]"),
}
