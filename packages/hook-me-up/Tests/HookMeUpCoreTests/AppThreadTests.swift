import Foundation
import Testing

@testable import HookMeUpCore

private let session = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
private let thread = "11111111-2222-3333-4444-555555555555"
private let environment = "66666666-7777-8888-9999-000000000000"
private let environmentPath = "/test/.t3/userdata/environment-id"
private let invalidIDs: [String?] = [
    nil, "", "bad/id", "11111111222233334444555555555555", "{11111111-2222-3333-4444-555555555555}",
    "11111111-2222-3333-4444-555555555555\n", "11111111-2222-3333-4444-55555555555g",
    "11111111-2222-3333-4444-55555555555é", "../11111111-2222-3333-4444-555555555555", "$(id)",
]

private struct ThreadFileSystem: FileSystem {
    var data: Data? = Data((environment + "\n").utf8)
    func fileExists(atPath path: String, isDirectory: UnsafeMutablePointer<ObjCBool>?) -> Bool { false }
    func contents(atPath path: String) -> Data? {
        #expect(path == environmentPath)
        return data
    }
}

private func threadPlan(
    owner: String? = "com.t3tools.t3code", sessionID: String? = session, client: HookClient? = nil,
    hint: String? = thread, env: Data? = Data((environment + "\n").utf8),
    lookup: (String) -> String? = { _ in
        Issue.record("Unexpected database lookup")
        return nil
    }
) -> SessionActivation {
    SessionActivation.plan(
        ownerBundleID: owner, tty: nil, folder: nil, home: "/test", fileSystem: ThreadFileSystem(data: env),
        sessionID: sessionID, client: client, t3ThreadID: hint, t3ThreadForSession: lookup,
        sessionAlive: false,
        openWindowCount: {
            Issue.record("Thread apps must not count windows")
            return 0
        })
}

@Suite struct AppThreadTests {
    @Test func wireHintPreservesT3Thread() throws {
        let data = Data(#"{"ancestorPIDs":[12],"t3ThreadID":"11111111-2222-3333-4444-555555555555"}"#.utf8)
        let hint = try JSONDecoder().decode(TerminalHint.self, from: data)
        let encoded = try JSONEncoder().encode(hint)
        let object = try #require(JSONSerialization.jsonObject(with: encoded) as? [String: Any])
        #expect(object["t3ThreadID"] as? String == "11111111-2222-3333-4444-555555555555")
    }

    @Test func olderHintsDecodeAndOmitTheNewField() throws {
        let hint = try JSONDecoder().decode(TerminalHint.self, from: Data(#"{"ancestorPIDs":[12]}"#.utf8))
        #expect(hint.t3ThreadID == nil)
        let object = try #require(JSONSerialization.jsonObject(with: JSONEncoder().encode(hint)) as? [String: Any])
        #expect(object["t3ThreadID"] == nil)
    }

    @Test(arguments: invalidIDs) func rejectsNonUUIDIdentifiers(_ id: String?) {
        #expect(AppThreadID.valid(id) == nil)
    }

    @Test(arguments: ["aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"])
    func codexAppOpensTheProviderSession(_ id: String) {
        #expect(
            threadPlan(owner: "com.openai.codex", sessionID: id, client: .codex)
                == .openURL(URL(string: "codex://threads/" + id)!))
    }

    @Test(arguments: [nil, HookClient.claude] as [HookClient?])
    func claudeSessionsInTheCodexAppOnlyActivate(_ client: HookClient?) {
        #expect(threadPlan(owner: "com.openai.codex", client: client) == .activateApp)
    }

    @Test(arguments: invalidIDs) func codexAppWithoutAUUIDOnlyActivates(_ id: String?) {
        #expect(threadPlan(owner: "com.openai.codex", sessionID: id, client: .codex) == .activateApp)
    }

    @Test(arguments: [HookClient.claude, .codex]) func t3HintOpensTheExactThread(client: HookClient) {
        #expect(
            threadPlan(sessionID: nil, client: client)
                == .openURL(
                    URL(
                        string:
                            "t3code://threads/66666666-7777-8888-9999-000000000000/11111111-2222-3333-4444-555555555555"
                    )!))
    }

    @Test(arguments: [
        nil, Data(), Data("bad".utf8), Data("66666666-7777-8888-9999-00000000000g".utf8), Data([0xff]),
        Data((String(repeating: " ", count: 100) + environment).utf8),
    ])
    func missingOrInvalidEnvironmentOnlyActivates(_ data: Data?) {
        #expect(threadPlan(client: .codex, hint: nil, env: data) == .activateApp)
    }

    @Test(arguments: invalidIDs) func missingOrInvalidT3HintOnlyActivatesWithoutAMapping(_ id: String?) {
        #expect(threadPlan(hint: id) == .activateApp)
    }

    @Test func codexInT3LooksUpAProviderSessionWhenTheHintIsMissingOrInvalid() {
        for hint: String? in [nil, "bad"] {
            var lookups = 0
            let result = threadPlan(client: .codex, hint: hint) { provider in
                lookups += 1
                #expect(provider == session)
                return thread
            }
            #expect(lookups == 1)
            #expect(
                result
                    == .openURL(
                        URL(
                            string:
                                "t3code://threads/66666666-7777-8888-9999-000000000000/11111111-2222-3333-4444-555555555555"
                        )!))
        }
    }

    @Test(arguments: invalidIDs) func missingInvalidOrUnreadableMappingOnlyActivates(_ mapped: String?) {
        #expect(threadPlan(client: .codex, hint: nil, lookup: { _ in mapped }) == .activateApp)
    }

    @Test(arguments: invalidIDs) func missingOrInvalidProviderSessionSkipsTheLookup(_ id: String?) {
        #expect(threadPlan(sessionID: id, client: .codex, hint: nil) == .activateApp)
    }

    @Test func threadHintsDoNotChangeOtherOwners() {
        #expect(threadPlan(owner: nil) == .none)
        #expect(threadPlan(owner: "org.example.app") == .activateApp)
        #expect(threadPlan(owner: "com.apple.Terminal") == .activateApp)
    }

    @Test(arguments: ["com.t3tools.t3code", "com.openai.codex"])
    func knownThreadAppsWinOverAnUnknownAncestorApp(_ bundleID: String) {
        let owner = TerminalMapping.owner(
            ancestors: [(30, "/test/Helper.app/Contents/MacOS/helper"), (20, "/test/Owner.app/Contents/MacOS/owner")],
            bundleID: { $0 == "/test/Owner.app" ? bundleID : "org.example.helper" })
        #expect(owner?.bundleID == bundleID)
    }

    @Test(arguments: [HookClient.claude, .codex])
    func clickingRequestsAndHeadsUpsPreservesProviderSessionAndClient(_ client: HookClient) throws {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let hint = TerminalHint(ancestorPIDs: [], tty: nil, t3ThreadID: thread)
        let project = ProjectInfo(name: "test", gitRoot: nil, branch: nil, worktree: nil)
        let request = RequestEnvelope(
            id: UUID(), sessionID: session, project: project,
            summary: RequestSummary(kind: .permission, title: "Run", description: "Test", tags: [], origin: nil),
            input: .null, terminal: hint, client: client)
        let note = NotifyEnvelope(
            sessionID: session, project: project, kind: .finished, message: "Done", terminal: hint, client: client)
        for message in [WireMessage.request(request), .notify(note)] {
            var core = AgentCore()
            _ = core.receive(message, from: 1, now: now)
            let id = try #require(core.store.entries.first?.id)
            let effects = core.resolve(id: id, .openInTerminal, now: now)
            guard case .openSession(let place)? = effects.last else {
                Issue.record("Missing open effect")
                continue
            }
            #expect(place.sessionID == session)
            #expect(place.client == client)
            #expect(place.terminal.t3ThreadID == thread)
        }
    }
}
