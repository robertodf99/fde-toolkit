import Foundation
import Testing

@testable import HookMeUpCore

private let now = Date(timeIntervalSince1970: 1_800_000_000)
private let bash = ToolCall(name: "Bash")
private let command: JSONValue = .object(["command": "echo synthetic", "description": "A test"])

private func permission(
    session: String = "s1", tool: ToolCall = bash, input: JSONValue = command,
    kind: EntryKind = .permission, client: HookClient? = nil
) -> RequestEnvelope {
    RequestEnvelope(
        id: UUID(), sessionID: session,
        project: ProjectInfo(name: "test", gitRoot: nil, branch: nil, worktree: nil),
        summary: RequestSummary(kind: kind, title: "Test", description: "Test", tags: [], origin: nil),
        input: input, terminal: TerminalHint(ancestorPIDs: [], tty: nil), client: client, toolCall: tool)
}

@Suite struct ResolvedPermissionTests {
    @Test func matchesOldestEqualInputRegardlessOfObjectKeyOrder() {
        var core = AgentCore()
        let first = permission()
        let second = permission()
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.receive(.request(second), from: 2, now: now)
        let input: JSONValue = .object(["description": "A test", "command": "echo synthetic"])
        #expect(
            core.receive(.resolved(sessionID: "s1", tool: bash, input: input), from: 3, now: now) == [
                .send(1, .response(ResponseEnvelope(id: first.id, outcome: .paused))), .close(1),
            ])
        #expect(core.store.entries.map(\.id) == [second.id])
        #expect(core.connectionClosed(3, now: now).isEmpty)
        #expect(core.connectionClosed(1, now: now).isEmpty)
        #expect(core.resolve(id: first.id, .approve, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [second.id])
    }

    @Test(arguments: [false, true])
    func identicalQueuedCallsMatchBeforeATimedOutSubagentNotice(approveSecond: Bool) {
        var core = AgentCore()
        let tool = ToolCall(name: "Bash", agentID: "worker")
        let first = permission(tool: tool)
        let second = permission(tool: tool)
        let third = permission(tool: tool)
        _ = core.receive(.request(first), from: 1, now: now)
        // The terminal denial emits no completion. Queue identical calls before timeout
        // so their arrival does not replace the first call's timed-out notice.
        _ = core.receive(.request(second), from: 2, now: now)
        if approveSecond { _ = core.receive(.request(third), from: 3, now: now) }
        _ = core.receive(.timedOut(id: first.id), from: 1, now: now)
        _ = core.connectionClosed(1, now: now)

        let completion = WireMessage.resolved(sessionID: "s1", tool: tool, input: command)
        if approveSecond {
            #expect(!core.resolve(id: second.id, .approve, now: now).isEmpty)
            #expect(core.receive(completion, from: 4, now: now).isEmpty)
            #expect(core.store.entries.map(\.id) == [first.id, third.id])
        }
        let target = approveSecond ? third : second
        let connection = approveSecond ? 3 : 2
        #expect(
            core.receive(completion, from: 5, now: now) == [
                .send(connection, .response(ResponseEnvelope(id: target.id, outcome: .paused))), .close(connection),
            ])
        #expect(core.store.entries.map(\.id) == [first.id])
        #expect(core.store.entries.first?.state == .timedOut)
    }

    @Test func sharedIDWinsOverOlderEqualInputAndAllowsChangedInput() {
        var core = AgentCore()
        let older = permission()
        let identified = ToolCall(name: "Bash", toolUseID: "tool-2")
        let second = permission(tool: identified)
        _ = core.receive(.request(older), from: 1, now: now)
        _ = core.receive(.request(second), from: 2, now: now)
        let effects = core.receive(.resolved(sessionID: "s1", tool: identified, input: .object([:])), from: 3, now: now)
        #expect(effects == [.send(2, .response(ResponseEnvelope(id: second.id, outcome: .paused))), .close(2)])
        #expect(core.store.entries.map(\.id) == [older.id])
    }

    @Test(arguments: ["session", "agent", "missing-agent", "name", "input", "id", "codex", "old-hook"])
    func unrelatedCompletionsLeavePendingRequestUntouched(difference: String) {
        var core = AgentCore()
        var request = permission(tool: ToolCall(name: "Bash", agentID: "worker", toolUseID: "tool-1"))
        var tool = request.toolCall!
        var input = command
        var session = "s1"
        switch difference {
        case "session": session = "another-session"
        case "agent": tool.agentID = "another-worker"
        case "missing-agent": tool.agentID = nil
        case "name": tool.name = "Read"
        case "input":
            tool.toolUseID = nil
            input = .object(["command": "echo different"])
        case "id": tool.toolUseID = "another-tool"
        case "codex": request.client = .codex
        default: request.toolCall = nil
        }
        _ = core.receive(.request(request), from: 1, now: now)
        #expect(core.receive(.resolved(sessionID: session, tool: tool, input: input), from: 2, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [request.id])
    }

    @Test(arguments: [UserDecision.approve, .approveForSession])
    func lateCompletionForNotificationAnswerDoesNotReleaseNextIdenticalRequest(decision: UserDecision) {
        var core = AgentCore()
        let first = permission()
        let second = permission()
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.receive(.request(second), from: 2, now: now)
        #expect(!core.resolve(id: first.id, decision, now: now).isEmpty)
        _ = core.connectionClosed(1, now: now)
        let completion = WireMessage.resolved(sessionID: "s1", tool: bash, input: command)
        #expect(core.receive(completion, from: 3, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [second.id])
        #expect(
            core.receive(completion, from: 4, now: now) == [
                .send(2, .response(ResponseEnvelope(id: second.id, outcome: .paused))), .close(2),
            ])
    }

    @Test func notificationDenialDoesNotSwallowTheNextCompletion() {
        var core = AgentCore()
        let first = permission()
        let second = permission()
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.resolve(id: first.id, .deny, now: now)
        _ = core.receive(.request(second), from: 2, now: now)
        #expect(
            core.receive(.resolved(sessionID: "s1", tool: bash, input: command), from: 3, now: now) == [
                .send(2, .response(ResponseEnvelope(id: second.id, outcome: .paused))), .close(2),
            ])
    }

    @Test(arguments: [false, true]) func sessionCleanupDropsCompletedCallHistory(finished: Bool) {
        var core = AgentCore()
        let first = permission()
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.resolve(id: first.id, .approve, now: now)
        if finished {
            _ = core.receive(
                .notify(
                    NotifyEnvelope(
                        sessionID: "s1", project: first.project,
                        kind: .finished, message: "Done", terminal: first.terminal)), from: 2, now: now)
        } else {
            _ = core.receive(.clear(sessionID: "s1"), from: 2, now: now)
        }
        let next = permission()
        _ = core.receive(.request(next), from: 3, now: now)
        #expect(
            core.receive(.resolved(sessionID: "s1", tool: bash, input: command), from: 4, now: now) == [
                .send(3, .response(ResponseEnvelope(id: next.id, outcome: .paused))), .close(3),
            ])
        #expect(!core.store.entries.contains { $0.id == next.id })
    }

    @Test(arguments: [false, true])
    func onlyTimedOutSubagentsRetainTheirMatchAfterDisconnect(subagent: Bool) {
        var core = AgentCore()
        let tool = ToolCall(name: "Bash", agentID: subagent ? "worker" : nil)
        let request = permission(tool: tool)
        _ = core.receive(.request(request), from: 1, now: now)
        _ = core.receive(.timedOut(id: request.id), from: 1, now: now)
        _ = core.connectionClosed(1, now: now)
        let completion = WireMessage.resolved(sessionID: "s1", tool: tool, input: command)
        #expect(core.receive(completion, from: 2, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == (subagent ? [] : [request.id]))
    }

    @Test(arguments: ["replace", "open", "clear", "finished", "paused"])
    func removedTimeoutCannotConsumeNextIdenticalCompletion(removal: String) {
        var core = AgentCore()
        let tool = ToolCall(name: "Bash", agentID: "worker")
        let first = permission(tool: tool)
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.receive(.timedOut(id: first.id), from: 1, now: now)
        _ = core.connectionClosed(1, now: now)
        switch removal {
        case "open": _ = core.resolve(id: first.id, .openInTerminal, now: now)
        case "clear": _ = core.receive(.clear(sessionID: "s1"), from: 2, now: now)
        case "finished", "paused":
            if removal == "paused" { core.pause(until: now + 60) }
            let note = NotifyEnvelope(
                sessionID: "s1", project: first.project, kind: .finished, message: "", terminal: first.terminal)
            _ = core.receive(.notify(note), from: 2, now: now)
            #expect(core.store.entries.map(\.kind) == (removal == "paused" ? [] : [.finished]))
            core.resume()
        default: break
        }
        let next = permission(tool: tool)
        _ = core.receive(.request(next), from: 3, now: now)
        #expect(!core.store.entries.contains { $0.id == first.id })
        let completion = WireMessage.resolved(sessionID: "s1", tool: tool, input: command)
        #expect(
            core.receive(completion, from: 4, now: now) == [
                .send(3, .response(ResponseEnvelope(id: next.id, outcome: .paused))), .close(3),
            ])
    }

    @Test func otherAgentsDoNotReplaceATimedOutSubagentNotice() {
        var core = AgentCore()
        let tool = ToolCall(name: "Bash", agentID: "worker")
        let first = permission(tool: tool)
        _ = core.receive(.request(first), from: 1, now: now)
        _ = core.receive(.timedOut(id: first.id), from: 1, now: now)
        _ = core.connectionClosed(1, now: now)
        let main = permission()
        let other = permission(tool: ToolCall(name: "Bash", agentID: "other"))
        _ = core.receive(.request(main), from: 2, now: now)
        _ = core.receive(.request(other), from: 3, now: now)
        let waiting = NotifyEnvelope(
            sessionID: "s1", project: main.project, kind: .waiting, message: "", terminal: main.terminal)
        _ = core.receive(.notify(waiting), from: 4, now: now)
        #expect(core.store.entries.map(\.state) == [.timedOut, .pending, .pending, .pending])
        _ = core.receive(.clear(sessionID: "s1", keepSubagents: true), from: 5, now: now)
        #expect(core.store.entries.map(\.id) == [first.id, other.id])
        _ = core.receive(.resolved(sessionID: "s1", tool: tool, input: command), from: 6, now: now)
        #expect(core.store.entries.map(\.id) == [other.id])
    }

    @Test func completionsDoNotInterruptQuestionsOrPlans() throws {
        let questions: JSONValue = .object([
            "questions": .array([
                .object(["question": "First?", "options": .array([.object(["label": "Yes"])])]),
                .object(["question": "Second?", "options": .array([.object(["label": "Yes"])])]),
            ])
        ])
        var core = AgentCore()
        let questionTool = ToolCall(name: "AskUserQuestion")
        let question = permission(tool: questionTool, input: questions, kind: .question)
        let planTool = ToolCall(name: "ExitPlanMode")
        let plan = permission(tool: planTool, kind: .plan)
        _ = core.receive(.request(question), from: 1, now: now)
        _ = core.receive(.request(plan), from: 2, now: now)
        #expect(core.answerQuestion(id: question.id, step: 0, labels: ["Yes"], now: now).isEmpty)
        #expect(
            core.receive(.resolved(sessionID: "s1", tool: questionTool, input: questions), from: 3, now: now).isEmpty)
        #expect(core.receive(.resolved(sessionID: "s1", tool: planTool, input: command), from: 4, now: now).isEmpty)
        #expect(core.questionProgress(for: question.id)?.step == 1)
        #expect(core.store.entries.map(\.id) == [question.id, plan.id])
        #expect(!core.answerQuestion(id: question.id, step: 1, labels: ["Yes"], now: now).isEmpty)
        #expect(!core.resolve(id: plan.id, .approvePlan, now: now).isEmpty)
        #expect(core.store.entries.isEmpty)
    }
}
