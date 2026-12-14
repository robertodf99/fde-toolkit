/// Where a session runs: its terminal and its project folder, used only to bring that
/// session forward on this Mac.
public struct SessionPlace: Equatable, Sendable {
    /// How to find the terminal or editor that runs the session.
    public var terminal: TerminalHint
    /// The session's project folder (git root, else working folder), if known.
    public var folder: String?

    /// The provider session id, used to find an app thread.
    public var sessionID: String?
    /// The provider protocol; older envelopes omit it for Claude Code.
    public var client: HookClient?

    /// Creates a place.
    public init(terminal: TerminalHint, folder: String?, sessionID: String? = nil, client: HookClient? = nil) {
        self.terminal = terminal
        self.folder = folder
        self.sessionID = sessionID
        self.client = client
    }
}
