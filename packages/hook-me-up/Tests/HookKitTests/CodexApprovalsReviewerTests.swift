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
    "", "not json", #"{"type":"turn_context","payload":{}}"#,
    autoTurn + "\n" + #"{"approvals_reviewer":"user",broken"#,
    autoTurn + "\n" + #"{"type":"turn_context","payload":{"approvals_reviewer":null}}"#,
    #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{}}}"#,
    autoTurn + "\n" + #"{"type":"turn_context","payload":{"approvals_reviewer":"future_reviewer"}}"#,
    #"{"type":"event_msg","payload":{"type":"raw_response_completed","guardian":{"model":"codex-auto-review"}}}"#,
    userTurn + "\n"
        + #"{"type":"response_item","payload":{"type":"function_call_output","output":"{\"type\":\"turn_context\",\"payload\":{\"approvals_reviewer\":\"auto_review\"}}"}}"#,
]

private let automaticTranscripts: [String] = [
    autoTurn, guardianTurn, guardianSettings, userTurn + "\n" + autoSettings, userSettings + "\n" + autoTurn,
    "not json\n" + autoTurn, autoTurn + "\n{broken",
    autoTurn + "\n" + #"{"type":"turn_context","payload":{}}"#,
    autoTurn + "\n" + #"{"type":"event_msg","payload":{"type":"thread_settings_applied","thread_settings":{}}}"#,
    autoTurn + "\n"
        + #"{"type":"event_msg","payload":{"type":"raw_response_completed","guardian":{"model":"codex-auto-review"}}}"#,
    autoTurn + "\n"
        + #"{"type":"response_item","payload":{"type":"function_call_output","output":"{\"type\":\"turn_context\",\"payload\":{\"approvals_reviewer\":\"user\"}}"}}"#,
]

@Suite(.serialized) struct CodexApprovalsReviewerTests {
    @Test(arguments: automaticTranscripts)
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

    @Test func largeTranscriptUsesRecentSettingAndIgnoresPartialChunkLine() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        // The first chunk starts in this oversized line. It must not be parsed.
        var data = Data(repeating: 120, count: 3 * 1024 * 1024)
        data.append(Data(("\n" + autoTurn + "\n").utf8))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == nil)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
    }

    @Test(arguments: [false, true])
    func settingOutsideScanCapFailsOpen(partialCandidateAtCap: Bool) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = Data((autoTurn + "\n").utf8)
        data.append(Data(repeating: 32, count: 65 * 1024 * 1024))
        if partialCandidateAtCap {
            // A valid-looking JSON fragment at the cap is still part of an older,
            // incomplete line. It must not be used to suppress the notification.
            let start = data.count - 64 * 1024 * 1024
            let candidate = Data((autoTurn + "\n").utf8)
            data.replaceSubrange(start..<start + candidate.count, with: candidate)
        }
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == allowOutput)
        #expect(agent.requests.count == 1)
    }

    @Test func settingBeforeTenMiBOfUnrelatedOutputIsFoundQuickly() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = Data((userTurn + "\n" + autoSettings + "\n").utf8)
        data.append(Data(repeating: 120, count: 10 * 1024 * 1024))
        data.append(Data("\n{broken unrelated output\n".utf8))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        let start = Date()
        #expect(try invoke(temp, transcript: path.path) == nil)
        #expect(Date().timeIntervalSince(start) < 1)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
        #expect(agent.closedByClient.value == 0)
    }

    @Test(arguments: [false, true])
    func reviewerKeySplitAcrossChunkBoundaryIsFound(userIsLatest: Bool) throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = Data(((userIsLatest ? autoTurn : userTurn) + "\n").utf8)
        let setting = Data((userIsLatest ? userSettings : autoSettings).utf8)
        let key = try #require(setting.range(of: Data("approvals_reviewer".utf8)))
        let boundary = data.count + key.lowerBound + 8
        data.append(setting)
        data.append(10)
        // Reading backwards from EOF in 1 MiB chunks splits the reviewer's key.
        data.append(Data(repeating: 120, count: boundary + 1024 * 1024 - data.count))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == (userIsLatest ? allowOutput : nil))
        usleep(150_000)
        #expect(agent.requests.count == (userIsLatest ? 1 : 0))
    }

    @Test func settingRecordSpanningSeveralChunksIsFound() throws {
        let temp = try ShortTempDir()
        let path = temp.url.appendingPathComponent("rollout.jsonl")
        var data = Data(#"{"type":"turn_context","payload":{"approvals_reviewer":"auto_review","padding":""#.utf8)
        data.append(Data(repeating: 120, count: 3 * 1024 * 1024))
        data.append(Data(#""}}"#.utf8))
        try data.write(to: path)
        let agent = try FakeAgent(path: temp.socket, reply: respond(.decided(.approve)))
        #expect(try invoke(temp, transcript: path.path) == nil)
        usleep(150_000)
        #expect(agent.received.value.isEmpty)
    }

    @Test func readerHasABoundedBudgetAndFailsOpenOnReadErrors() {
        var bytesRead = 0
        var end: UInt64 = 80 * 1024 * 1024
        let automatic = CodexApprovalsReviewer.isAutomatic(fileSize: end) { offset, count in
            #expect(count > 0 && count <= 1024 * 1024)
            #expect(offset + UInt64(count) == end)
            end = offset
            bytesRead += count
            return Data(repeating: 120, count: count)
        }
        #expect(!automatic)
        #expect(bytesRead == 64 * 1024 * 1024)
        #expect(
            !CodexApprovalsReviewer.isAutomatic(fileSize: 1) { _, _ in
                throw CocoaError(.fileReadNoPermission)
            })
        #expect(
            !CodexApprovalsReviewer.isAutomatic(fileSize: 10) { _, _ in
                Data("{}".utf8)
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
