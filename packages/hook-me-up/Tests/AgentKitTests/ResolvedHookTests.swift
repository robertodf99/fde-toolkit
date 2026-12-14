import Foundation
import HookKit
import HookMeUpCore
import HookMeUpIPC
import Testing

@testable import AgentKit

private final class HookResult: @unchecked Sendable {
    private let lock = NSLock()
    private var result: Data?
    private var finished = false
    func finish(_ data: Data?) {
        lock.withLock {
            result = data
            finished = true
        }
    }
    var isFinished: Bool { lock.withLock { finished } }
    var output: Data? { lock.withLock { result } }
}

@MainActor
@Suite struct ResolvedHookTests {
    private func waitFor(_ condition: () -> Bool) async throws {
        let deadline = Date().addingTimeInterval(2)
        while !condition(), Date() < deadline { try await Task.sleep(for: .milliseconds(5)) }
        #expect(condition())
    }

    @Test(arguments: ["PostToolUse", "PostToolUseFailure"], [false, true])
    func externalCompletionReleasesHookAndPromotesNextNotification(event: String, afterTerminalDenial: Bool)
        async throws
    {
        let folder = URL(fileURLWithPath: "/tmp/hmu-" + UUID().uuidString.prefix(8))
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let socket = folder.appendingPathComponent("agent.sock")
        let presenter = FakePresenter()
        let controller = AgentController(presenter: presenter, terminal: FakeTerminal(), log: { _ in })
        try controller.start(socketPath: socket)
        defer { controller.stop() }

        func input(_ event: String, _ command: String) -> Data {
            let toolID = event == "PermissionRequest" ? "" : #","tool_use_id":"\#(command)""#
            return Data(
                #"{"session_id":"synthetic-session","cwd":"/tmp","hook_event_name":"\#(event)","tool_name":"Bash","tool_input":{"command":"\#(command)"}\#(toolID)}"#
                    .utf8)
        }
        let firstResult = HookResult()
        let firstInput = input("PermissionRequest", "first")
        let first = Task.detached {
            firstResult.finish(
                runHook(
                    mode: .permission(timeout: 30), stdin: firstInput,
                    socketPath: socket, environment: [:], watchProcess: nil))
        }
        try await waitFor { controller.store.entries.count == 1 }
        let firstID = try #require(controller.store.entries.first?.id)
        if afterTerminalDenial {
            let category = try #require(presenter.visible[firstID.uuidString]?.categoryIdentifier)
            controller.handle(.defaultClick, identifier: firstID.uuidString, categoryIdentifier: category)
            await controller.settle()
            try await waitFor { firstResult.isFinished }
            #expect(firstResult.output == nil)
            #expect(controller.store.entries.isEmpty)
            // A is denied in the terminal: no tool-completion event follows it.
        }
        let secondResult = HookResult()
        let secondInput = input("PermissionRequest", afterTerminalDenial ? "first" : "second")
        let second = Task.detached {
            secondResult.finish(
                runHook(
                    mode: .permission(timeout: 30), stdin: secondInput,
                    socketPath: socket, environment: [:], watchProcess: nil))
        }
        try await waitFor { controller.store.entries.count == (afterTerminalDenial ? 1 : 2) }
        let secondID = try #require(controller.store.entries.last?.id)
        #expect(
            presenter.posted.map(\.identifier)
                == (afterTerminalDenial
                    ? [firstID.uuidString, secondID.uuidString] : [firstID.uuidString]))

        let completion = input(event, "first")
        let invocation = try #require(HookInvocation.parse(["resolved"]))
        let output = await Task.detached {
            runHook(
                mode: invocation.mode, stdin: completion, socketPath: socket,
                environment: ["CLAUDE_CODE_ENTRYPOINT": "sdk-ts", "HOOK_ME_UP_QUIET": "1"], watchProcess: nil)
        }.value
        #expect(output == nil)
        let retired = afterTerminalDenial ? secondResult : firstResult
        try await waitFor { retired.isFinished }
        #expect(retired.output == nil)
        #expect(controller.store.entries.map(\.id) == (afterTerminalDenial ? [] : [secondID]))
        #expect(presenter.removed.contains(firstID.uuidString))
        #expect(Set(presenter.visible.keys) == (afterTerminalDenial ? [] : [secondID.uuidString]))
        #expect(presenter.posted.map(\.identifier) == [firstID.uuidString, secondID.uuidString])
        controller.stop()
        await first.value
        await second.value
        #expect(secondResult.output == nil)
    }

    @Test func unmatchedCompletionIsFastAndDoesNotCheckAuthorization() async throws {
        let folder = URL(fileURLWithPath: "/tmp/hmu-" + UUID().uuidString.prefix(8))
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let socket = folder.appendingPathComponent("agent.sock")
        let presenter = FakePresenter()
        let recorder = LogRecorder()
        let controller = AgentController(presenter: presenter, terminal: FakeTerminal(), log: { recorder.record($0) })
        try controller.start(socketPath: socket)
        defer { controller.stop() }
        let invocation = try #require(HookInvocation.parse(["resolved"]))
        let input = Data(
            #"{"session_id":"unmatched","cwd":"/tmp","hook_event_name":"PostToolUse","tool_name":"Read","tool_input":{"file_path":"/tmp/synthetic"},"tool_use_id":"unmatched"}"#
                .utf8)
        let start = Date()
        let output = await Task.detached {
            runHook(mode: invocation.mode, stdin: input, socketPath: socket, environment: [:], watchProcess: nil)
        }.value
        #expect(Date().timeIntervalSince(start) < 0.25)
        #expect(output == nil)
        // A status round trip lets the real socket/controller finish processing.
        let status = try await Task.detached {
            let connection = try SocketClient.connect(path: socket, timeout: 1)
            defer { connection.close() }
            try connection.send(.statusQuery)
            return try connection.receive(timeout: 2)
        }.value
        guard case .status? = status else {
            Issue.record("Missing agent status")
            return
        }
        await controller.settle()
        #expect(!recorder.lines.contains { $0.contains(": resolved") })
        #expect(controller.store.entries.isEmpty)
        #expect(presenter.posted.isEmpty)
        // Status queries check authorization once; unmatched completions do not.
        #expect(presenter.authorizationChecks == 1)
    }
}
