import Darwin
import Foundation
import HookMeUpCore
import Testing

@testable import HookKit

private let allowOutput = Data(
    #"{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}"#.utf8)
private let autoTurn = #"{"type":"turn_context","payload":{"approvals_reviewer":"auto_review"}}"#
private let guardianTurn = #"{"type":"turn_context","payload":{"approvals_reviewer":"guardian_subagent"}}"#
private let userTurn = #"{"type":"turn_context","payload":{"approvals_reviewer":"user"}}"#
private let autoSettings =
    #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{"approvals_reviewer":"auto_review"}}}"#
private let guardianSettings =
    #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{"approvals_reviewer":"guardian_subagent"}}}"#
private let userSettings =
    #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{"approvals_reviewer":"user"}}}"#
private let uncertainTranscripts: [String] = [
    userTurn, autoTurn + "\n" + userSettings, autoSettings + "\n" + userTurn,
    "", "not json", autoTurn + "\n{broken", autoTurn + "\n" + #"{"type":"turn_context","payload":{}}"#,
    autoTurn + "\n" + #"{"type":"turn_context","payload":{"approvals_reviewer":null}}"#,
    autoTurn + "\n" + #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{}}}"#,
    #"{"type":"turn_context","payload":{"approvals_reviewer":"future_reviewer"}}"#,
    #"{"type":"event_msg","payload":{"type":"raw_response_completed","guardian":{"model":"codex-auto-review"}}}"#,
]

@Suite(.serialized) struct CodexApprovalsReviewerTests {
    @Test(arguments: [
        autoTurn, guardianTurn, guardianSettings, userTurn + "\n" + autoSettings, userSettings + "\n" + autoTurn,
        "not json\n" + autoTurn,
        autoTurn + "\n"
            + #"{"type":"event_msg","payload":{"type":"raw_response_completed","guardian":{"model":"codex-auto-review"}}}"#,
    ])
    func automaticReviewerReturnsWithoutContactingAgent(transcript: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data(transcript.utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        let start = Date()
        #expect(try invoke(temp, transcript: path.path) == nil)
        #expect(Date().timeIntervalSince(start) < 1)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
        #expect(agent.closedByClient.value == 0)
    }

    @Test(arguments: uncertainTranscripts)
    func userOrUncertainReviewerStillRequestsDecision(transcript: String) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data((transcript + "\n").utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == allowOutput)
        #expect(agent.requests.count == 1)
        #expect(agent.requests.first?.client == .codex)
    }

    @Test func missingOrUnreadableTranscriptStillRequestsDecision() throws {
        let temp = try ShortTempDir()
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        for path in [nil, "", temp.url.appendingPathComponent("missing.jsonl").path, temp.url.path] {
            #expect(try invoke(temp, transcript: path) == allowOutput)
        }
        #expect(agent.requests.count == 4)
    }

    @Test func claudeIgnoresCodexReviewer() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        try Data(autoTurn.utf8).write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path, client: .claude) == allowOutput)
        #expect(agent.requests.count == 1)
        #expect(agent.requests.first?.client == nil)
    }

    @Test func largeTranscriptUsesRecentSettingAndIgnoresPartialFirstLine() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        // The bounded tail starts in this oversized line. It must not be parsed.
        var data = Data(repeating: 120, count: 3 * 1024 * 1024)
        data.append(Data(("\n" + autoTurn + "\n").utf8))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == nil)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
    }

    @Test func settingOutsideBoundedTailFailsOpen() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = Data((autoTurn + "\n").utf8)
        data.append(Data(repeating: 32, count: 3 * 1024 * 1024))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == allowOutput)
        #expect(agent.requests.count == 1)
    }

    @Test func readerHasABoundedBudgetAndFailsOpenOnReadErrors() {
        let automatic = CodexApprovalsReviewer.isAutomatic(transcriptPath: "rollout.jsonl") { path, maxBytes in
            #expect(path == "rollout.jsonl")
            #expect(maxBytes > 0 && maxBytes <= 4 * 1024 * 1024)
            return (Data(autoTurn.utf8), false)
        }
        #expect(automatic)
        #expect(
            !CodexApprovalsReviewer.isAutomatic(transcriptPath: "rollout.jsonl") { _, _ in
                throw CocoaError(.fileReadNoPermission)
            })
    }

    @Test func truncatedRecordCannotSuppressNotification() {
        #expect(
            !CodexApprovalsReviewer.isAutomatic(transcriptPath: "rollout.jsonl") { _, _ in
                (Data((autoTurn + "\n{}").utf8), true)
            })
    }

    @Test func nonRegularTranscriptFailsOpenWithoutWaitingForAWriter() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("pipe")
        try #require(mkfifo(path.path, 0o600) == 0)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        let start = Date()
        #expect(try invoke(temp, transcript: path.path) == allowOutput)
        #expect(Date().timeIntervalSince(start) < 1)
        #expect(agent.requests.count == 1)
    }

    private func invoke(_ temp: ShortTempDir, transcript: String?, client: HookClient = .codex) throws -> Data? {
        var input: [String: Any] = [
            "session_id": "reviewer-test", "cwd": temp.url.path, "hook_event_name": "PermissionRequest",
            "tool_name": "Bash", "tool_input": ["command": "echo test"],
        ]
        if let transcript { input["transcript_path"] = transcript }
        return runHook(
            mode: .permission(timeout: 600), stdin: try JSONSerialization.data(withJSONObject: input),
            socketPath: temp.socket, client: client, environment: [:], watchProcess: nil)
    }
}
