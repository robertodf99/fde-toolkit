import Foundation
import HookMeUpCore
import Testing

@testable import SetupKit

private let hook = "/home/me/Applications/HookMeUp.app/Contents/MacOS/hook-me-up"

private func json(_ text: String) throws -> JSONValue {
    try JSONDecoder().decode(JSONValue.self, from: Data(text.utf8))
}

/// Settings with foreign hooks and keys, shaped like a real ~/.claude/settings.json.
private let foreign = #"""
    {
      "model": "opus",
      "env": {"FOO": "bar"},
      "permissions": {"allow": ["Bash(git status)"], "defaultMode": "auto"},
      "hooks": {
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "/usr/local/bin/audit.sh"}]}],
        "Stop": [{"hooks": [{"type": "command", "command": "say done", "timeout": 5}]}]
      },
      "statusLine": {"type": "command", "command": "~/.claude/status.sh"}
    }
    """#

@Suite struct SettingsMergerTests {
    @Test func installIntoEmptyAddsAllSevenEvents() throws {
        let result = try SettingsMerger.install(into: .object([:]), hookPath: hook, permissionTimeout: 600)
        let q = "'\(hook)'"
        #expect(
            result
                == (try json(
                    #"""
                    {"hooks": {
                      "PermissionRequest": [{"matcher": "", "hooks": [{"type": "command", "command": "\#(q) permission --timeout 600", "timeout": 600}]}],
                      "PostToolUse": [{"matcher": "", "hooks": [{"type": "command", "command": "\#(q) resolved", "timeout": 3}]}],
                      "PostToolUseFailure": [{"matcher": "", "hooks": [{"type": "command", "command": "\#(q) resolved", "timeout": 3}]}],
                      "Notification": [{"matcher": "elicitation_dialog", "hooks": [{"type": "command", "command": "\#(q) notify", "timeout": 10}]}],
                      "Stop": [{"hooks": [{"type": "command", "command": "\#(q) finished", "timeout": 10}]}],
                      "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "\#(q) clear", "timeout": 10}]}],
                      "SessionEnd": [{"hooks": [{"type": "command", "command": "\#(q) clear", "timeout": 10}]}]
                    }}
                    """#)))
        // No idle_prompt, no permission_prompt (would duplicate), no SubagentStop.
        #expect(!result.pretty().contains("idle_prompt"))
        #expect(!result.pretty().contains("permission_prompt"))
        #expect(result["hooks"]?["SubagentStop"] == nil)
    }

    @Test func installPreservesForeignHooksAndKeys() throws {
        let original = try json(foreign)
        let result = try SettingsMerger.install(into: original, hookPath: hook, permissionTimeout: 600)
        for key in ["model", "env", "permissions", "statusLine"] {
            #expect(result[key] == original[key], "\(key)")
        }
        #expect(result["hooks"]?["PreToolUse"] == original["hooks"]?["PreToolUse"])
        let stop = try #require(result["hooks"]?["Stop"]?.arrayValue)
        #expect(stop.count == 2)
        #expect(stop.first == original["hooks"]?["Stop"]?.arrayValue?.first)  // foreign group untouched, first
        #expect(stop.last?["hooks"]?.arrayValue?.first?["command"] == .string("'\(hook)' finished"))
    }

    @Test func installTwiceIsIdempotent() throws {
        let original = try json(foreign)
        let once = try SettingsMerger.install(into: original, hookPath: hook, permissionTimeout: 600)
        let twice = try SettingsMerger.install(into: once, hookPath: hook, permissionTimeout: 600)
        #expect(twice == once)
        // Re-installing with another timeout replaces ours instead of adding a second set.
        let changed = try SettingsMerger.install(into: once, hookPath: hook, permissionTimeout: 300)
        #expect(changed["hooks"]?["PermissionRequest"]?.arrayValue?.count == 1)
    }

    @Test func uninstallRemovesOnlyOurs() throws {
        let original = try json(foreign)
        let installed = try SettingsMerger.install(into: original, hookPath: hook, permissionTimeout: 600)
        #expect(SettingsMerger.uninstall(from: installed, hookPath: hook) == original)  // exact restore
        #expect(
            SettingsMerger.uninstall(
                from: try SettingsMerger.install(into: .object([:]), hookPath: hook, permissionTimeout: 600),
                hookPath: hook) == .object([:]))

        // A group shared with a foreign handler keeps the foreign one.
        let mixed = try json(
            #"""
            {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"},
                                           {"type": "command", "command": "'\#(hook)' finished", "timeout": 10}]}]}}
            """#)
        #expect(
            SettingsMerger.uninstall(from: mixed, hookPath: hook)
                == (try json(
                    #"""
                    {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"}]}]}}
                    """#)))
    }

    @Test func uninstallKeepsAnOriginallyEmptyHooksObject() throws {
        // exact restore of `"hooks": {}` (install records that it existed).
        let original = try json(#"{"model": "opus", "hooks": {}}"#)
        #expect(SettingsMerger.hasHooksObject(original))
        let installed = try SettingsMerger.install(into: original, hookPath: hook, permissionTimeout: 600)
        #expect(SettingsMerger.uninstall(from: installed, hookPath: hook, keepEmptyHooks: true) == original)
        // Without "hooks" originally, the emptied object goes away as before.
        let bare = try json(#"{"model": "opus"}"#)
        #expect(!SettingsMerger.hasHooksObject(bare))
        let installedBare = try SettingsMerger.install(into: bare, hookPath: hook, permissionTimeout: 600)
        #expect(SettingsMerger.uninstall(from: installedBare, hookPath: hook, keepEmptyHooks: false) == bare)
    }

    @Test func uninstallOnCleanIsNoop() throws {
        let original = try json(foreign)
        #expect(SettingsMerger.uninstall(from: original, hookPath: hook) == original)
        let emptyContainers = try json(#"{"hooks": {"Stop": [], "PreToolUse": [{"hooks": []}]}}"#)
        #expect(SettingsMerger.uninstall(from: emptyContainers, hookPath: hook) == emptyContainers)
        // Another copy of the hook at a different path is not ours.
        let other = try json(
            #"{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "'/opt/hook-me-up' finished"}]}]}}"#)
        #expect(SettingsMerger.uninstall(from: other, hookPath: hook) == other)
    }

    @Test func invalidJSONRefused() throws {
        let tree = try TempTree()
        for (name, text) in [("bad.json", "{ not json"), ("array.json", "[1, 2]"), ("empty.json", "")] {
            try tree.file(name, text)
            #expect(throws: (any Error).self) { try SettingsFile.load(URL(fileURLWithPath: tree.path(name))) }
        }
        #expect(throws: SettingsMergerError.self) {
            try SettingsMerger.install(into: try json(#"{"hooks": []}"#), hookPath: hook, permissionTimeout: 600)
        }
        #expect(throws: SettingsMergerError.self) {
            try SettingsMerger.install(
                into: try json(#"{"hooks": {"Stop": {"oops": 1}}}"#), hookPath: hook, permissionTimeout: 600)
        }
        // A missing file is an empty configuration.
        #expect(try SettingsFile.load(URL(fileURLWithPath: tree.path("missing.json"))) == .object([:]))
    }

    @Test func timeoutWrittenFromConfig() throws {
        let result = try SettingsMerger.install(into: .object([:]), hookPath: hook, permissionTimeout: 900)
        let handler = result["hooks"]?["PermissionRequest"]?.arrayValue?.first?["hooks"]?.arrayValue?.first
        #expect(handler?["timeout"] == .number(900))
        #expect(handler?["command"] == .string("'\(hook)' permission --timeout 900"))
    }

    @Test func pathWithSpacesQuoted() throws {
        let spaced = "/home/me/My Apps/Hook Me Up.app/Contents/MacOS/hook-me-up"
        let quoted = "/home/me/it's here/hook-me-up"
        let result = try SettingsMerger.install(into: .object([:]), hookPath: spaced, permissionTimeout: 600)
        #expect(
            result["hooks"]?["Stop"]?.arrayValue?.first?["hooks"]?.arrayValue?.first?["command"]
                == .string("'/home/me/My Apps/Hook Me Up.app/Contents/MacOS/hook-me-up' finished"))
        #expect(SettingsMerger.shellQuote(quoted) == #"'/home/me/it'\''s here/hook-me-up'"#)
        let withQuote = try SettingsMerger.install(into: .object([:]), hookPath: quoted, permissionTimeout: 600)
        #expect(SettingsMerger.uninstall(from: withQuote, hookPath: quoted) == .object([:]))
    }

    @Test func diffShowsAddedEntries() throws {
        let original = try json(foreign)
        let installed = try SettingsMerger.install(into: original, hookPath: hook, permissionTimeout: 600)
        let diff = SettingsMerger.diff(old: original, new: installed)
        let added = diff.split(separator: "\n").filter { $0.hasPrefix("+ ") }
        let removed = diff.split(separator: "\n").filter { $0.hasPrefix("- ") }
        #expect(removed.isEmpty)
        #expect(added.contains { $0.contains(#""PermissionRequest" : ["#) })
        #expect(added.contains { $0.contains("permission --timeout 600") })
        #expect(added.contains { $0.contains(#""elicitation_dialog""#) })
        #expect(!added.contains { $0.contains("audit.sh") })  // unchanged foreign hook is not "added"
        #expect(SettingsMerger.diff(old: original, new: original) == "")
        let back = SettingsMerger.diff(old: installed, new: original)
        #expect(back.split(separator: "\n").contains { $0.hasPrefix("- ") && $0.contains("permission --timeout 600") })
    }
}

@Suite struct ClaudeSettingsCompatibilityTests {
    @Test func existingClaudeHandlersKeepTheirRenderedBytes() throws {
        let original = try json(
            #"{"custom":true,"hooks":{"Stop":[{"hooks":[{"type":"command","command":"say done"}]}]}}"#)
        let installed = try SettingsMerger.install(
            into: original, hookPath: "/example/Hook Me Up.app/Contents/MacOS/hook-me-up", permissionTimeout: 600)
        let before = #"""
            {
              "custom" : true,
              "hooks" : {
                "Notification" : [
                  {
                    "hooks" : [
                      {
                        "command" : "'/example/Hook Me Up.app/Contents/MacOS/hook-me-up' notify",
                        "timeout" : 10,
                        "type" : "command"
                      }
                    ],
                    "matcher" : "elicitation_dialog"
                  }
                ],
                "PermissionRequest" : [
                  {
                    "hooks" : [
                      {
                        "command" : "'/example/Hook Me Up.app/Contents/MacOS/hook-me-up' permission --timeout 600",
                        "timeout" : 600,
                        "type" : "command"
                      }
                    ],
                    "matcher" : ""
                  }
                ],
                "SessionEnd" : [
                  {
                    "hooks" : [
                      {
                        "command" : "'/example/Hook Me Up.app/Contents/MacOS/hook-me-up' clear",
                        "timeout" : 10,
                        "type" : "command"
                      }
                    ]
                  }
                ],
                "Stop" : [
                  {
                    "hooks" : [
                      {
                        "command" : "say done",
                        "type" : "command"
                      }
                    ]
                  },
                  {
                    "hooks" : [
                      {
                        "command" : "'/example/Hook Me Up.app/Contents/MacOS/hook-me-up' finished",
                        "timeout" : 10,
                        "type" : "command"
                      }
                    ]
                  }
                ],
                "UserPromptSubmit" : [
                  {
                    "hooks" : [
                      {
                        "command" : "'/example/Hook Me Up.app/Contents/MacOS/hook-me-up' clear",
                        "timeout" : 10,
                        "type" : "command"
                      }
                    ]
                  }
                ]
              }
            }
            """# + "\n"
        // The two completion hooks are intentional additions; the existing handlers
        // must still render exactly as the historical fixture did.
        var root = try #require(installed.objectValue)
        var hooks = try #require(root["hooks"]?.objectValue)
        hooks["PostToolUse"] = nil
        hooks["PostToolUseFailure"] = nil
        root["hooks"] = .object(hooks)
        #expect(SettingsFile.render(.object(root)) == Data(before.utf8))
    }
}

@Suite struct CodexSettingsTests {
    @Test func installsCodexHandlersAndPreservesForeignSettings() throws {
        let original = try json(foreign)
        let installed = try SettingsMerger.install(
            into: original, hookPath: hook, permissionTimeout: 600, client: .codex)
        let events = ["PermissionRequest", "Stop", "UserPromptSubmit", "SessionEnd", "Interrupt"]
        for (event, mode, timeout) in [
            ("PermissionRequest", "permission --timeout 600", 600), ("Stop", "finished", 10),
            ("UserPromptSubmit", "clear", 10), ("SessionEnd", "clear", 3), ("Interrupt", "clear", 3),
        ] {
            let group = try #require(installed["hooks"]?[event]?.arrayValue?.last)
            let handler = try #require(group["hooks"]?.arrayValue?.first)
            #expect(handler["command"] == .string("'\(hook)' \(mode) --client codex"))
            #expect(handler["timeout"] == .number(Double(timeout)))
            if event == "PermissionRequest" {
                #expect(group["matcher"] == "")
                #expect(handler["statusMessage"] == "Answer in the notification, or click it to answer here")
            } else {
                #expect(handler["statusMessage"] == nil)
            }
        }
        #expect(installed["hooks"]?["Notification"] == nil)
        #expect(Set(installed["hooks"]!.objectValue!.keys) == Set(events + ["PreToolUse"]))
        #expect(
            SettingsFile.render(
                try SettingsMerger.install(into: installed, hookPath: hook, permissionTimeout: 600, client: .codex))
                == SettingsFile.render(installed))
        #expect(SettingsMerger.uninstall(from: installed, hookPath: hook, client: .codex) == original)
    }
}

@Suite struct HookGroupPositionTests {
    @Test(arguments: [HookClient.claude, .codex])
    func reinstallWithForeignGroupsAfterOursPreservesBytes(client: HookClient) throws {
        var root = try SettingsMerger.install(
            into: .object([:]), hookPath: hook, permissionTimeout: 600, client: client
        ).objectValue!
        var hooks = root["hooks"]!.objectValue!
        let foreignGroup: JSONValue = .object([
            "hooks": .array([.object(["type": "command", "command": "say foreign", "timeout": .number(7)])])
        ])
        for event in hooks.keys {
            hooks[event] = .array(hooks[event]!.arrayValue! + [foreignGroup])
        }
        root["hooks"] = .object(hooks)
        let original = JSONValue.object(root)
        let reinstalled = try SettingsMerger.install(
            into: original, hookPath: hook, permissionTimeout: 600, client: client)
        #expect(SettingsFile.render(reinstalled) == SettingsFile.render(original))
        #expect(SettingsMerger.diff(old: original, new: reinstalled).isEmpty)
        #expect(reinstalled["hooks"]?["Stop"]?.arrayValue?[1] == foreignGroup)
    }

    @Test(arguments: [HookClient.claude, .codex])
    func updatingOurGroupKeepsItsPositionBetweenForeignGroups(client: HookClient) throws {
        var root = try SettingsMerger.install(
            into: .object([:]), hookPath: hook, permissionTimeout: 120, client: client
        ).objectValue!
        var hooks = root["hooks"]!.objectValue!
        let before: JSONValue = .object(["hooks": .array([.object(["type": "command", "command": "say before"])])])
        let after: JSONValue = .object(["hooks": .array([.object(["type": "command", "command": "say after"])])])
        hooks["PermissionRequest"] = .array([before, hooks["PermissionRequest"]!.arrayValue![0], after])
        root["hooks"] = .object(hooks)
        let updated = try SettingsMerger.install(
            into: .object(root), hookPath: hook, permissionTimeout: 600, client: client)
        let groups = try #require(updated["hooks"]?["PermissionRequest"]?.arrayValue)
        #expect(groups.count == 3)
        #expect(groups[0] == before)
        #expect(groups[2] == after)
        let handler = groups[1]["hooks"]?.arrayValue?.first
        let suffix = client == .codex ? " --client codex" : ""
        #expect(handler?["command"] == .string("'\(hook)' permission --timeout 600" + suffix))
        #expect(handler?["timeout"] == .number(600))
        #expect(
            SettingsFile.render(
                try SettingsMerger.install(
                    into: updated, hookPath: hook, permissionTimeout: 600, client: client))
                == SettingsFile.render(updated))
    }
}
