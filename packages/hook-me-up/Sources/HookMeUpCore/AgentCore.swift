import Foundation

/// Opaque handle the agent app gives each accepted socket connection.
public typealias ConnectionID = Int

/// The agent's routing rules, free of sockets and UI: messages and the user's answers
/// go in, effects come out (send, close, open the terminal). The app executes them.
///
/// Invariants:
/// - at most one response per request, only on that request's connection, and only
///   for a live (pending) entry;
/// - a request connection closing before a decision removes its entry (the hook was
///   interrupted, or its process is gone), except a timed-out entry, which stays as a
///   heads-up until the session moves on;
/// - session progress releases stale requests with `.paused`. Claude Code leaves the
///   hook waiting after a terminal answer. A new Claude prompt or a Stop with background
///   work only signals progress for the main agent;
/// - fire-and-forget connections (notify, clear, resolved) never remove anything when
///   they close; their messages release requests on session progress or tool completion;
/// - while paused, requests get `.paused` at once and notifications are dropped; so does a
///   question that cannot be asked one at a time (repeated or missing question texts);
public struct AgentCore: Sendable {
    /// Something for the app to do.
    public enum Effect: Equatable, Sendable {
        /// Send a message on a connection.
        case send(ConnectionID, WireMessage)
        /// Close a connection (the hook sees EOF).
        case close(ConnectionID)
        /// Bring a session forward (its terminal or editor window).
        case openSession(SessionPlace)
    }

    /// The entries waiting for the user.
    public private(set) var store = PendingStore()
    /// False while macOS does not allow our notifications: requests then get `.paused` at
    /// once (the hook prints nothing and the terminal dialog appears) and notifications
    /// are dropped. The app re-checks before each request (`setNotificationsAllowed`).
    public private(set) var notificationsAllowed = true
    /// Several AskUserQuestion questions are asked one notification at a time.
    private var questionStep: [UUID: Int] = [:]
    private var questionAnswers: [UUID: [String: [String]]] = [:]
    private var replyHints: [UUID: String] = [:]
    private var requests: [UUID: (connection: ConnectionID, envelope: RequestEnvelope)] = [:]
    private var requestOnConnection: [ConnectionID: UUID] = [:]

    // Retain approved calls until their completion, so a late PostToolUse
    // cannot consume the next identical permission. Discard history only for agents that moved on.
    private struct AwaitingTool: Sendable {
        var id: UUID
        var sessionID: String
        var tool: ToolCall
        var input: JSONValue
    }
    private var awaitingTools: [AwaitingTool] = []

    /// Creates an agent core with no entries.
    public init() {}

    /// The request behind a live entry (tool input for questions and plans, the
    /// session permissions for "Approve for session").
    public func request(for id: UUID) -> RequestEnvelope? {
        requests[id]?.envelope
    }

    /// Handles a message from the hook on `connection`.
    public mutating func receive(_ message: WireMessage, from connection: ConnectionID, now: Date) -> [Effect] {
        switch message {
        case .request(let envelope):
            // One request per connection, unique ids.
            guard requestOnConnection[connection] == nil, requests[envelope.id] == nil,
                !store.entries.contains(where: { $0.id == envelope.id })
            else { return [.close(connection)] }
            // A question the agent cannot ask one at a time goes to the terminal at once.
            let unaskable = envelope.summary.kind == .question && QuestionForm(toolInput: envelope.input) == nil
            if store.isPaused(now: now) || !notificationsAllowed || unaskable {
                return [
                    .send(connection, .response(ResponseEnvelope(id: envelope.id, outcome: .paused))),
                    .close(connection),
                ]
            }
            let kind: EntryKind =
                [.permission, .question, .plan].contains(envelope.summary.kind) ? envelope.summary.kind : .permission
            var summary = envelope.summary
            summary.kind = kind
            var entry = PendingStore.Entry(
                id: envelope.id, sessionID: envelope.sessionID, kind: kind, summary: summary, project: envelope.project,
                terminal: envelope.terminal, sessionFolder: envelope.sessionFolder, client: envelope.client)
            let agentID = envelope.toolCall?.agentID ?? envelope.oversizedAgentID
            if envelope.client != .codex, agentID != nil || summary.origin == .subagent {
                entry.agent = .subagent(agentID)
            }
            add(entry)
            requests[envelope.id] = (connection, envelope)
            requestOnConnection[connection] = envelope.id
            if kind == .permission, envelope.client != .codex, let tool = envelope.toolCall {
                awaitingTools.append(
                    AwaitingTool(
                        id: envelope.id, sessionID: envelope.sessionID,
                        tool: tool, input: envelope.input))
            }
            return []

        case .notify(let note):
            // Released even while paused or without notifications: only the heads-up is dropped.
            let backgroundWork = note.kind == .finished && note.client != .codex && note.backgroundWork == true
            let released =
                note.kind == .finished
                ? releaseLiveRequests(of: note.sessionID, keepSubagents: backgroundWork) : []
            guard !store.isPaused(now: now), notificationsAllowed, note.kind == .waiting || note.kind == .finished
            else {
                // A paused agent posts no Finished entry to replace subagent timeouts.
                if note.kind == .finished && !backgroundWork {
                    store.clear(sessionID: note.sessionID) { $0 != .main }
                }
                return released
            }
            if backgroundWork {
                store.clear(sessionID: note.sessionID) { $0 == .main }
                return released
            }
            let title = note.kind == .finished ? "Finished" : "Waiting for your reply"
            let entry = PendingStore.Entry(
                id: UUID(), sessionID: note.sessionID, kind: note.kind,
                summary: RequestSummary(
                    kind: note.kind, title: title, description: note.message, tags: [],
                    origin: nil),
                project: note.project, terminal: note.terminal, sessionFolder: note.sessionFolder, client: note.client)
            add(entry)
            return released

        case .clear(let sessionID, let keepSubagents):
            let released = releaseLiveRequests(of: sessionID, keepSubagents: keepSubagents == true)
            store.clear(sessionID: sessionID) { keepSubagents != true || $0 == .main }
            return released

        case .resolved(let sessionID, let tool, let input):
            // A shared tool_use_id wins even for a timed-out notice. Conflicting ids never match.
            let candidates = awaitingTools.indices.filter {
                let candidate = awaitingTools[$0]
                return candidate.sessionID == sessionID && candidate.tool.agentID == tool.agentID
                    && candidate.tool.name == tool.name
            }
            let exact = tool.toolUseID.flatMap { id in
                candidates.first { awaitingTools[$0].tool.toolUseID == id }
            }
            // Match pending and notification-approved calls in arrival order before timed-out notices.
            func inputMatch() -> Int? {
                let timedOut = Set(store.entries.lazy.filter { $0.state == .timedOut }.map(\.id))
                var oldestTimeout: Int?
                for index in candidates {
                    let candidate = awaitingTools[index]
                    guard tool.toolUseID == nil || candidate.tool.toolUseID == nil, candidate.input == input
                    else { continue }
                    if !timedOut.contains(candidate.id) { return index }
                    if oldestTimeout == nil { oldestTimeout = index }
                }
                return oldestTimeout
            }
            guard let index = exact ?? inputMatch() else { return [] }
            let matched = awaitingTools.remove(at: index)
            guard let entry = store.entries.first(where: { $0.id == matched.id }) else { return [] }
            return release([entry])

        case .timedOut(let id):
            // Only the hook that owns the request can time it out.
            guard requestOnConnection[connection] == id else { return [] }
            store.markTimedOut(id: id)
            return []

        case .response, .statusQuery, .status, .testNotification:
            // Never sent to the core: hooks don't send responses, and the agent answers
            // status queries and test notifications itself. Anything else that arrives
            // here is a confused peer.
            return [.close(connection)]
        }
    }

    /// The peer closed `connection` (hook exited or was killed).
    public mutating func connectionClosed(_ connection: ConnectionID, now: Date) -> [Effect] {
        guard let id = requestOnConnection[connection] else { return [] }
        let entry = store.entries.first { $0.id == id }
        let timedOut = entry?.state == .timedOut
        // A late completion can still retire a subagent's timed-out notice.
        _ = takeRequest(id, awaitingCompletion: timedOut && entry?.agent != .main)
        if !timedOut { store.remove(id: id) }
        return []
    }

    /// The user's decision on an entry. Sent to the hook only for a pending entry
    /// with a live connection, at most once.
    public mutating func resolve(id: UUID, _ decision: UserDecision, now: Date) -> [Effect] {
        guard let entry = store.entries.first(where: { $0.id == id }) else { return [] }
        switch decision {
        case .openInTerminal:
            var effects: [Effect] = []
            // takeRequest clears question progress, so keep the selections before taking it.
            let answers = questionAnswers[id] ?? [:]
            let terminalDecision: UserDecision =
                entry.kind == .question && !answers.isEmpty ? .partialAnswers(answers) : .openInTerminal
            // A terminal handoff can end in denial, which emits no completion.
            // Forget its match so it cannot hide a later identical permission.
            if let request = takeRequest(id) {
                effects = [
                    .send(request.connection, .response(ResponseEnvelope(id: id, outcome: .decided(terminalDecision)))),
                    .close(request.connection),
                ]
            }
            store.remove(id: id)
            // The folder Claude Code was started in, else the project's (git root, else cwd).
            let place = SessionPlace(
                terminal: entry.terminal,
                folder: entry.sessionFolder ?? entry.project.gitRoot ?? entry.project.folder,
                sessionID: entry.sessionID, client: entry.client)
            return effects + [.openSession(place)]

        case .approve, .approveForSession, .deny, .answer, .partialAnswers, .approvePlan, .requestChanges:
            // Only a still-pending entry with a live hook can be decided, once.
            guard entry.state == .pending,
                let request = takeRequest(
                    id, awaitingCompletion: decision == .approve || decision == .approveForSession)
            else { return [] }
            store.remove(id: id)
            return [
                .send(request.connection, .response(ResponseEnvelope(id: id, outcome: .decided(decision)))),
                .close(request.connection),
            ]
        }
    }

    /// Records whether notifications are allowed. Turning them off releases every waiting
    /// request with `.paused` (nobody could answer its notification any more) and drops
    /// all entries; the effects say which hooks to answer and close.
    public mutating func setNotificationsAllowed(_ allowed: Bool) -> [Effect] {
        let wasAllowed = notificationsAllowed
        notificationsAllowed = allowed
        guard wasAllowed, !allowed else { return [] }
        let effects = release(store.entries)
        awaitingTools.removeAll()
        return effects
    }

    /// The session moved on, so its requests still waiting were answered in the terminal
    /// (or are no longer asked): each hook gets `.paused` and prints nothing, and the
    /// entries go. Timed-out entries are left to the store (their hook already gave up).
    private mutating func releaseLiveRequests(of sessionID: String, keepSubagents: Bool) -> [Effect] {
        let effects = release(
            store.entries.filter {
                $0.sessionID == sessionID && $0.isLive && (!keepSubagents || $0.agent == .main)
            })
        awaitingTools.removeAll { $0.sessionID == sessionID && (!keepSubagents || $0.tool.agentID == nil) }
        return effects
    }

    /// Answers each of `entries`' hooks still waiting with `.paused`, closes it and
    /// removes the entry, in arrival order.
    private mutating func release(_ entries: [PendingStore.Entry]) -> [Effect] {
        var effects: [Effect] = []
        for entry in entries {
            if let request = takeRequest(entry.id) {
                effects += [
                    .send(request.connection, .response(ResponseEnvelope(id: entry.id, outcome: .paused))),
                    .close(request.connection),
                ]
            }
            store.remove(id: entry.id)
        }
        return effects
    }

    /// Sends requests to the terminal until `date`.
    public mutating func pause(until date: Date) {
        store.pause(until: date)
    }

    /// Ends a pause early.
    public mutating func resume() {
        store.resume()
    }

    private mutating func add(_ entry: PendingStore.Entry) {
        let replaced = store.add(entry)
        if !replaced.isEmpty { awaitingTools.removeAll { replaced.contains($0.id) } }
    }

    private mutating func takeRequest(_ id: UUID, awaitingCompletion: Bool = false) -> (
        connection: ConnectionID, envelope: RequestEnvelope
    )? {
        // Opening a timed-out notice must forget the match even after disconnect.
        if !awaitingCompletion { awaitingTools.removeAll { $0.id == id } }
        guard let request = requests.removeValue(forKey: id) else { return nil }
        requestOnConnection[request.connection] = nil
        forgetQuestions(id)
        return request
    }

    // MARK: Questions, one notification at a time

    /// The question being asked now for a live question entry; nil otherwise.
    public func questionProgress(for id: UUID) -> QuestionProgress? {
        guard let request = requests[id]?.envelope, request.summary.kind == .question,
            let form = QuestionForm(toolInput: request.input)
        else { return nil }
        let step = questionStep[id] ?? 0
        guard form.questions.indices.contains(step) else { return nil }
        return QuestionProgress(
            step: step, total: form.questions.count, question: form.questions[step],
            hint: replyHints[id])
    }

    /// Records the answer to the question shown now. After the last question the hook
    /// gets one decision (all answers); an answer for any other step is ignored.
    public mutating func answerQuestion(id: UUID, step: Int, labels: [String], now: Date) -> [Effect] {
        guard let progress = questionProgress(for: id), progress.step == step, !labels.isEmpty,
            let entry = store.entries.first(where: { $0.id == id }), entry.state == .pending
        else { return [] }
        questionAnswers[id, default: [:]][progress.question.text] = labels
        replyHints[id] = nil
        if step + 1 < progress.total {
            questionStep[id] = step + 1
            return []
        }
        let answers = questionAnswers[id] ?? [:]
        return resolve(id: id, .answer(selections: answers), now: now)
    }

    /// Shows a hint with the current question after a reply that was not understood.
    public mutating func setReplyHint(id: UUID, step: Int, hint: String) {
        guard questionProgress(for: id)?.step == step else { return }
        replyHints[id] = hint
    }

    private mutating func forgetQuestions(_ id: UUID) {
        questionStep[id] = nil
        questionAnswers[id] = nil
        replyHints[id] = nil
    }
}
