import Foundation

/// The entries the agent shows (one native notification each) and the rules around
/// them: order, replacement per agent and session, timing out and pause. A value type with
/// explicit times, so it is fully testable.
public struct PendingStore: Sendable {
    /// One request or heads-up shown to the user.
    public struct Entry: Identifiable, Equatable, Sendable {
        /// Whether a hook is still waiting for the entry.
        public enum State: String, Equatable, Sendable {
            /// The hook waits for a decision.
            case pending
            /// The hook gave up ("Timed out — answer in the terminal"); never decidable.
            case timedOut
        }

        // Older oversized requests identify a subagent only by its origin tag.
        package enum Agent: Hashable, Sendable {
            case main
            case subagent(String?)
        }

        package var agent: Agent = .main
        /// The request id (or a fresh id for waiting/finished heads-ups).
        public var id: UUID
        /// The Claude Code session the entry belongs to.
        public var sessionID: String
        /// What the entry asks for.
        public var kind: EntryKind
        /// Plain-language text for the notification.
        public var summary: RequestSummary
        /// The project the session runs in.
        public var project: ProjectInfo
        /// Where the session's terminal is ("Open session").
        public var terminal: TerminalHint
        /// Whether a hook is still waiting for it.
        public var state: State
        /// The folder Claude Code was started in, when the hook sent it.
        public var sessionFolder: String?
        /// Optional CLI label.
        public var client: HookClient?

        /// Creates an entry.
        init(
            id: UUID, sessionID: String, kind: EntryKind, summary: RequestSummary, project: ProjectInfo,
            terminal: TerminalHint, state: State = .pending, sessionFolder: String? = nil, client: HookClient? = nil
        ) {
            self.id = id
            self.sessionID = sessionID
            self.kind = kind
            self.summary = summary
            self.project = project
            self.terminal = terminal
            self.state = state
            self.sessionFolder = sessionFolder
            self.client = client
        }

        /// Blocking entries have a hook waiting on a connection; they end with a decision,
        /// with that connection closing, or when the agent releases them (the session moved
        /// on, notifications turned off).
        var isBlocking: Bool { kind == .permission || kind == .question || kind == .plan }
        /// Only a live hook can accept a decision. A timed-out entry is a heads-up
        /// that can outlast the main agent's turn when it belongs to a subagent.
        package var isLive: Bool { isBlocking && state != .timedOut }
    }

    /// All entries in arrival order.
    public private(set) var entries: [Entry] = []
    private var pausedUntil: Date?

    /// Creates an empty store.
    public init() {}

    /// Replace this agent's heads-ups, or the whole session's for Finished.
    /// Return displaced ids so the core can discard their completion matches.
    @discardableResult
    mutating func add(_ entry: Entry) -> Set<UUID> {
        var replaced: Set<UUID> = []
        entries.removeAll { old in
            guard old.id != entry.id, old.sessionID == entry.sessionID, !old.isLive,
                entry.kind == .finished || old.agent == entry.agent
            else { return false }
            replaced.insert(old.id)
            return true
        }
        if let index = entries.firstIndex(where: { $0.id == entry.id }) {
            entries[index] = entry
        } else {
            entries.append(entry)
        }
        return replaced
    }

    /// Removes the entry with `id`, if any.
    mutating func remove(id: UUID) {
        entries.removeAll { $0.id == id }
    }

    /// Drop heads-ups for the selected agents in this session. `AgentCore` first
    /// releases the corresponding live hooks with `.paused` and removes their entries.
    mutating func clear(sessionID: String, matching matches: (Entry.Agent) -> Bool = { _ in true }) {
        entries.removeAll { $0.sessionID == sessionID && !$0.isLive && matches($0.agent) }
    }

    /// The hook gave up: the entry stays as a heads-up but can no longer be decided.
    mutating func markTimedOut(id: UUID) {
        guard let index = entries.firstIndex(where: { $0.id == id }), entries[index].state == .pending else { return }
        entries[index].state = .timedOut
    }

    /// Pauses until `until`: requests go to the terminal meanwhile.
    mutating func pause(until: Date) {
        pausedUntil = until
    }

    /// Ends a pause early.
    mutating func resume() {
        pausedUntil = nil
    }

    /// Whether a pause is in effect at `now`.
    public func isPaused(now: Date) -> Bool {
        guard let pausedUntil else { return false }
        return now < pausedUntil
    }
}
