import Foundation

/// Claude tool-call metadata used to correlate a permission with its completion.
/// PermissionRequest currently omits tool_use_id; older hooks omit this metadata.
public struct ToolCall: Codable, Equatable, Sendable {
    /// Claude's tool_name, without display-name normalization.
    public var name: String
    /// Subagent scope; absent for the main agent.
    public var agentID: String?
    /// Optional tool_use_id, preferred over input equality when shared.
    public var toolUseID: String?

    /// Creates correlation metadata from a Claude hook event.
    public init(name: String, agentID: String? = nil, toolUseID: String? = nil) {
        self.name = name
        self.agentID = agentID
        self.toolUseID = toolUseID
    }
}
