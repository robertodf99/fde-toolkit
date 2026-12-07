"""Closed vocabulary and shared presentation across every architecture profile."""

CORE_NODE_KINDS = (
    "Deployable", "Entrypoint", "Component", "DataStore", "Queue", "External",
    "Prompt", "Module", "Requirement",
)
CORE_RELATIONS = (
    "calls", "enqueues", "consumes", "reads", "writes", "runs_in", "triggers",
    "transitions", "realized_by", "part_of",
)
# Colour and Mermaid label template are keyed by core kind, never by profile aliases.
STYLES = {
    "Deployable": ("#cbd5e1", "[{label}]"),
    "Entrypoint": ("#93c5fd", "{{{label}}}"),
    "Component": ("#a5b4fc", "({label})"),
    "DataStore": ("#6ee7b7", "[({label})]"),
    "Queue": ("#fcd34d", "[{label}]"),
    "External": ("#fda4af", "(({label}))"),
    "Prompt": ("#d8b4fe", "{{{{{label}}}}}"),
    "Module": ("#94a3b8", "[{label}]"),
    "Requirement": ("#f9a8d4", "[{label}]"),
}
