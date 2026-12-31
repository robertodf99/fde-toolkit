import Foundation
import HookMeUpCore
import Testing

@testable import HookKit

private let backgroundStop = #"""
    {"session_id":"s","cwd":"/tmp","hook_event_name":"Stop","background_tasks":[{"type":"shell","status":"running"}]}
    """#
private let prompt = #"""
    {"session_id":"s","cwd":"/tmp","hook_event_name":"UserPromptSubmit","prompt":"<task-notification>done</task-notification>"}
    """#

@Suite struct BackgroundWorkTests {
    /// Capture the hook's actual wire message, then drive the core with it.
    private func message(
        _ mode: HookMode, _ json: String, client: HookClient = .claude, environment: [String: String] = [:]
    ) throws -> WireMessage {
        let temp = try ShortTempDir()
        let agent = try FakeAgent(path: temp.socket, reply: respond(.paused))
        let output = runHook(
            mode: mode, stdin: Data(json.utf8), socketPath: temp.socket, client: client, environment: environment,
            watchProcess: nil)
        #expect(output == nil)
        try #require(waitUntil { agent.received.value.count == 1 })
        return try #require(agent.received.value.first)
    }

    private func permission(
        agent: String? = nil, client: HookClient = .claude, environment: [String: String] = [:]
    ) throws -> RequestEnvelope {
        let id = agent.map { #","agent_id":"\#($0)""# } ?? ""
        let json = #"""
            {"session_id":"s","cwd":"/tmp","hook_event_name":"PermissionRequest","tool_name":"Bash",
             "tool_input":{"command":"echo test"}\#(id)}
            """#
        let request = try message(.permission(timeout: 30), json, client: client, environment: environment)
        guard case .request(let envelope) = request else { throw TestError.missingRequest }
        return envelope
    }

    private enum TestError: Error { case missingRequest }

    @Test(arguments: [HookMode.finished, .clear], [false, true])
    func mainProgressOnlyReleasesMainRequests(mode: HookMode, paused: Bool) throws {
        var core = AgentCore()
        let now = Date()
        let worker = try permission(agent: "worker")
        let main = try permission()
        let codex = try permission(agent: "other", client: .codex)
        _ = core.receive(.request(worker), from: 1, now: now)
        _ = core.receive(.request(main), from: 2, now: now)
        _ = core.receive(.request(codex), from: 3, now: now)
        if paused { core.pause(until: now + 60) }
        let progress = try message(mode, mode == .finished ? backgroundStop : prompt)
        #expect(
            core.receive(progress, from: 4, now: now) == [
                .send(2, .response(ResponseEnvelope(id: main.id, outcome: .paused))), .close(2),
                .send(3, .response(ResponseEnvelope(id: codex.id, outcome: .paused))), .close(3),
            ])
        #expect(core.store.entries.map(\.id) == [worker.id])
        #expect(
            core.resolve(id: worker.id, .approve, now: now) == [
                .send(1, .response(ResponseEnvelope(id: worker.id, outcome: .decided(.approve)))), .close(1),
            ])
    }

    @Test(arguments: ["", #","background_tasks":[]"#, #","background_tasks":{}"#, #","background_tasks":null"#])
    func noBackgroundWorkFinishesEvenWithCrons(tasks: String) throws {
        let json = #"{"session_id":"s","cwd":"/tmp","hook_event_name":"Stop","session_crons":[{}]\#(tasks)}"#
        var core = AgentCore()
        let worker = try permission(agent: "worker")
        _ = core.receive(.request(worker), from: 1, now: Date())
        let stop = try message(.finished, json)
        #expect(
            core.receive(stop, from: 2, now: Date()) == [
                .send(1, .response(ResponseEnvelope(id: worker.id, outcome: .paused))), .close(1),
            ])
        #expect(core.store.entries.map(\.kind) == [.finished])
    }

    @Test(arguments: [HookMode.finished, .clear])
    func progressPreservesOnlySubagentCompletionHistory(mode: HookMode) throws {
        var core = AgentCore()
        let now = Date()
        let worker = try permission(agent: "worker")
        let main = try permission()
        for (index, request) in [worker, main].enumerated() {
            _ = core.receive(.request(request), from: index, now: now)
            _ = core.resolve(id: request.id, .approve, now: now)
        }
        let nextWorker = try permission(agent: "worker")
        _ = core.receive(.request(nextWorker), from: 2, now: now)
        let progress = try message(mode, mode == .finished ? backgroundStop : prompt)
        _ = core.receive(progress, from: 3, now: now)
        let nextMain = try permission()
        _ = core.receive(.request(nextMain), from: 4, now: now)
        let completion = try message(
            .resolved,
            #"""
            {"session_id":"s","cwd":"/tmp","hook_event_name":"PostToolUse","agent_id":"worker",
             "tool_name":"Bash","tool_input":{"command":"echo test"}}
            """#)
        #expect(core.receive(completion, from: 5, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [nextWorker.id, nextMain.id])
        #expect(
            core.receive(completion, from: 6, now: now) == [
                .send(2, .response(ResponseEnvelope(id: nextWorker.id, outcome: .paused))), .close(2),
            ])
        let tool = try #require(main.toolCall)
        let resolved = WireMessage.resolved(sessionID: "s", tool: tool, input: main.input)
        #expect(
            core.receive(resolved, from: 7, now: now) == [
                .send(4, .response(ResponseEnvelope(id: nextMain.id, outcome: .paused))), .close(4),
            ])
    }

    @Test func oversizedPermissionSurvivesAStopWithoutMatchingMissingInput() throws {
        let content = String(repeating: "x", count: 1 << 20)
        let json = #"""
            {"session_id":"s","cwd":"/tmp","hook_event_name":"PermissionRequest","agent_id":"worker",
             "tool_name":"Write","tool_input":{"file_path":"/tmp/example","content":"\#(content)"}}
            """#
        let request = try message(.permission(timeout: 30), json)
        var core = AgentCore()
        _ = core.receive(request, from: 1, now: Date())
        let id = try #require(core.store.entries.first?.id)
        #expect(core.request(for: id)?.oversizedAgentID == "worker")
        #expect(core.request(for: id)?.toolCall == nil)
        #expect(core.request(for: id)?.input == .null)
        let stop = try message(.finished, backgroundStop)
        #expect(core.receive(stop, from: 2, now: Date()).isEmpty)
        #expect(core.store.entries.map(\.id) == [id])
    }

    @Test func promptKeepsTimedOutSubagentUntilSessionEnd() throws {
        var core = AgentCore()
        let now = Date()
        let worker = try permission(agent: "worker")
        let live = try permission(agent: "other")
        let main = try permission()
        for (index, request) in [worker, live, main].enumerated() {
            _ = core.receive(.request(request), from: index, now: now)
        }
        for (connection, request) in [(0, worker), (2, main)] {
            _ = core.receive(.timedOut(id: request.id), from: connection, now: now)
            _ = core.connectionClosed(connection, now: now)
        }
        let clear = try message(.clear, prompt)
        #expect(core.receive(clear, from: 3, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [worker.id, live.id])
        #expect(core.store.entries.first?.state == .timedOut)
        let end = try message(.clear, #"{"session_id":"s","cwd":"/tmp","hook_event_name":"SessionEnd"}"#)
        #expect(
            core.receive(end, from: 4, now: now) == [
                .send(1, .response(ResponseEnvelope(id: live.id, outcome: .paused))), .close(1),
            ])
        #expect(core.store.entries.isEmpty)
    }

    @Test func subagentOnlyStopClearsStaleHeadsUpsWithoutPostingFinished() throws {
        let json = #"""
            {"session_id":"s","cwd":"/tmp","hook_event_name":"Stop","background_tasks":[{"type":"subagent"}]}
            """#
        var core = AgentCore()
        let previous = try message(.finished, #"{"session_id":"s","cwd":"/tmp","hook_event_name":"Stop"}"#)
        _ = core.receive(previous, from: 1, now: Date())
        #expect(core.store.entries.map(\.kind) == [.finished])
        let stop = try message(.finished, json)
        _ = core.receive(stop, from: 2, now: Date())
        #expect(core.store.entries.isEmpty)
    }

    @Test func codexIgnoresBackgroundWorkAndClearsTheWholeSession() throws {
        var core = AgentCore()
        let stop = try message(.finished, backgroundStop, client: .codex)
        _ = core.receive(stop, from: 1, now: Date())
        #expect(core.store.entries.map(\.kind) == [.finished])
        let worker = try permission(agent: "worker")
        _ = core.receive(.request(worker), from: 2, now: Date())
        let clear = try message(.clear, prompt, client: .codex)
        #expect(core.receive(clear, from: 3, now: Date()).count == 2)
        #expect(core.store.entries.isEmpty)
    }

    @Test(arguments: [["HOOK_ME_UP_QUIET": "1"], ["CLAUDE_CODE_ENTRYPOINT": "sdk-cli"]], [false, true])
    func silentStopClearsExternallyDeniedSubagent(environment: [String: String], timedOut: Bool) throws {
        var core = AgentCore()
        let now = Date()
        let worker = try permission(agent: "worker", environment: environment)
        _ = core.receive(.request(worker), from: 1, now: now)
        // Denying in the terminal produces no completion event.
        let clear = try message(.clear, prompt, environment: environment)
        #expect(core.receive(clear, from: 2, now: now).isEmpty)
        #expect(core.store.entries.map(\.id) == [worker.id])
        if timedOut {
            _ = core.receive(.timedOut(id: worker.id), from: 1, now: now + 590)
            _ = core.connectionClosed(1, now: now + 590)
            #expect(core.store.entries.map(\.state) == [.timedOut])
        }
        let json = #"{"session_id":"s","cwd":"/tmp","hook_event_name":"Stop","background_tasks":[]}"#
        let stop = try message(.finished, json, environment: environment)
        #expect(stop == .clear(sessionID: "s"))
        let effects = core.receive(stop, from: 3, now: now + 591)
        #expect(
            effects
                == (timedOut
                    ? []
                    : [
                        .send(1, .response(ResponseEnvelope(id: worker.id, outcome: .paused))), .close(1),
                    ]))
        #expect(core.store.entries.isEmpty)
    }

    @Test(arguments: [["HOOK_ME_UP_QUIET": "1"], ["CLAUDE_CODE_ENTRYPOINT": "sdk-cli"]])
    func quietAndHeadlessSkipBackgroundStops(environment: [String: String]) throws {
        let temp = try ShortTempDir()
        let agent = try FakeAgent(path: temp.socket)
        #expect(
            runHook(
                mode: .finished, stdin: Data(backgroundStop.utf8), socketPath: temp.socket, environment: environment
            ) == nil)
        #expect(!waitUntil(timeout: 0.15) { !agent.received.value.isEmpty || agent.closedByClient.value > 0 })
    }
}
