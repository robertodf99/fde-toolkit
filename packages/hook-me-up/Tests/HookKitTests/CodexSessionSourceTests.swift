import Darwin
import Foundation
import HookMeUpCore
import Testing

@testable import HookKit

private let guardianMeta =
    #"{"type":"session_meta","payload":{"source":{"subagent":{"other":"guardian"}},"thread_source":"guardian_review"}}"#
private let spawnedMeta =
    #"{"type":"session_meta","payload":{"source":{"subagent":{"thread_spawn":{"parent_thread_id":"test-parent"}}}}}"#
private let execMeta = #"{"type":"session_meta","payload":{"source":"exec"}}"#
private let backgroundMetadata = [
    guardianMeta, spawnedMeta, execMeta,
    #"{"type":"session_meta","payload":{"source":{"subagent":{}}}}"#,
    #"{"type":"session_meta","payload":{"source":{"subagent":{"future_source":"test"}}}}"#,
]
private let foregroundOrUncertainMetadata = [
    #"{"type":"session_meta","payload":{"source":"cli","thread_source":"guardian_review"}}"#,
    #"{"type":"session_meta","payload":{"source":"vscode"}}"#,
    #"{"type":"session_meta","payload":{}}"#,
    #"{"type":"session_meta","payload":{"source":null}}"#,
    #"{"type":"session_meta","payload":{"source":"future_source"}}"#,
    #"{"type":"session_meta","payload":{"source":"subagent"}}"#,
    #"{"type":"session_meta","payload":{"source":{"other":"guardian"}}}"#,
    #"{"type":"session_meta","payload":{"source":{"subagent":"guardian"}}}"#,
    #"{"type":"response_item","payload":{"source":{"subagent":{"other":"guardian"}}}}"#,
    "", "not json", #"{"type":"session_meta","payload":{"source":"exec"}"#,
    "not json\n" + guardianMeta, "\n" + execMeta,
    #"{"type":"session_meta","payload":{"source":"cli"}}"# + "\n" + guardianMeta,
]

private func paddedGuardianMetadata(bytes: Int) -> Data {
    let prefix = Data(
        #"{"type":"session_meta","payload":{"source":{"subagent":{"other":"guardian"}},"base_instructions":""#.utf8)
    let suffix = Data(#""}}"#.utf8)
    var data = prefix
    data.append(Data(repeating: 120, count: bytes - prefix.count - suffix.count))
    data.append(suffix)
    return data
}

@Suite(.serialized) struct CodexSessionSourceTests {
    @Test(arguments: backgroundMetadata)
    func backgroundStopsSendNoSocketTraffic(_ metadata: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        // Several completed turns do not turn a background session into a user task.
        try Data(
            (metadata + "\n"
                + String(repeating: "{\"type\":\"event_msg\",\"payload\":{\"type\":\"task_complete\"}}\n", count: 6))
                .utf8
        ).write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        for _ in 0..<6 { #expect(try invoke(temp, transcript: path.path) == nil) }
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
        #expect(agent.closedByClient.value == 0)
    }

    @Test(arguments: foregroundOrUncertainMetadata)
    func foregroundOrUncertainStopsStillNotify(_ metadata: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data(metadata.utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        #expect(try invoke(temp, transcript: path.path) == nil)
        expectFinished(agent, client: .codex)
    }

    @Test func missingOrNonRegularTranscriptsStillNotifyWithoutBlocking() throws {
        let temp = try ShortTempDir()
        let pipe = temp.url.appendingPathComponent("pipe")
        try #require(mkfifo(pipe.path, 0o600) == 0)
        let agent = try FakeAgent(path: temp.socket)
        for path in [
            nil, "", temp.url.appendingPathComponent("missing.jsonl").path, temp.url.path, pipe.path, "/dev/null",
        ] {
            let start = Date()
            #expect(try invoke(temp, transcript: path) == nil)
            #expect(Date().timeIntervalSince(start) < 1)
        }
        #expect(waitUntil { agent.received.value.count == 6 })
    }

    @Test(arguments: [30 * 1024, 1024 * 1024])
    func completeLargeMetadataWithinTheLimitStillSuppresses(_ bytes: Int) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try paddedGuardianMetadata(bytes: bytes).write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        #expect(try invoke(temp, transcript: path.path) == nil)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
        #expect(agent.closedByClient.value == 0)
    }

    @Test(arguments: [false, true])
    func oversizedFirstLineNotifiesEvenWhenThePrefixIsValidJSON(_ paddedAfterJSON: Bool) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data: Data
        if paddedAfterJSON {
            data = Data(guardianMeta.utf8)
            data.append(Data(repeating: 32, count: 1024 * 1024 + 1 - data.count))
        } else {
            data = paddedGuardianMetadata(bytes: 1024 * 1024 + 1)
        }
        data.append(Data(("\n" + guardianMeta + "\n").utf8))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        #expect(try invoke(temp, transcript: path.path) == nil)
        expectFinished(agent, client: .codex)
    }

    @Test(arguments: backgroundMetadata)
    func claudeStopsIgnoreCodexSourceMetadata(_ metadata: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data((metadata + "\n").utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        #expect(try invoke(temp, transcript: path.path, client: .claude) == nil)
        expectFinished(agent, client: nil)
    }

    @Test(arguments: backgroundMetadata)
    func backgroundSourceDoesNotSuppressPermissionRequests(_ metadata: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data((metadata + "\n").utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        let output = try invoke(temp, transcript: path.path, mode: .permission(timeout: 600))
        #expect(
            output
                == Data(
                    #"{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}"#
                        .utf8))
        #expect(agent.requests.count == 1)
        #expect(agent.requests.first?.client == .codex)
    }

    @Test func firstLineReaderNeverExceedsOneMiBAndFailsOpenOnReadProblems() {
        var bytesRead = 0
        let line = CodexTranscript.firstLine(fileSize: 5 * 1024 * 1024) { count in
            #expect(count > 0 && count <= 1024 * 1024)
            bytesRead += count
            return Data(repeating: 120, count: count)
        }
        #expect(line == nil)
        #expect(bytesRead == 1024 * 1024)
        #expect(CodexTranscript.firstLine(fileSize: 10) { _ in throw CocoaError(.fileReadUnknown) } == nil)
        #expect(CodexTranscript.firstLine(fileSize: 10) { _ in Data() } == nil)
        #expect(
            !CodexTranscript.suppressesFinished(transcriptPath: "/synthetic") { _ in
                throw CocoaError(.fileReadNoPermission)
            })
    }

    @Test func readsOnlyTheFirstLineOfALargeTranscript() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = paddedGuardianMetadata(bytes: 30 * 1024)
        data.append(10)
        data.append(Data(repeating: 120, count: 2 * 1024 * 1024))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket)
        #expect(try invoke(temp, transcript: path.path) == nil)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
        #expect(agent.closedByClient.value == 0)
    }

    private func expectFinished(_ agent: FakeAgent, client: HookClient?) {
        #expect(waitUntil { agent.received.value.count == 1 })
        guard case .notify(let note)? = agent.received.value.first else {
            Issue.record("Expected a Finished notification")
            return
        }
        #expect(note.kind == .finished)
        #expect(note.client == client)
        #expect(note.sessionID == "source-test")
    }

    private func invoke(
        _ temp: ShortTempDir, transcript: String?, client: HookClient = .codex, mode: HookMode = .finished
    ) throws -> Data? {
        var input: [String: Any] = [
            "session_id": "source-test", "cwd": temp.url.path,
            "hook_event_name": mode == .finished ? "Stop" : "PermissionRequest",
            "tool_name": "Bash", "tool_input": ["command": "echo test"],
        ]
        if let transcript { input["transcript_path"] = transcript }
        return runHook(
            mode: mode, stdin: try JSONSerialization.data(withJSONObject: input), socketPath: temp.socket,
            client: client, environment: [:], watchProcess: nil)
    }
}
