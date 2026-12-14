import Foundation
import HookMeUpCore

/// Adds or removes our hooks in a Claude Code settings document, leaving everything
/// else as it was. Our handlers are recognised only by their exact (quoted) hook path.
public enum SettingsMerger {
    /// Timeout (s) for the fire-and-forget hooks: they finish in milliseconds.
    static let fireAndForgetTimeout = 10

    private struct Spec {
        let event: String
        let matcher: String?
        let arguments: String
        let timeout: Int
        var statusMessage: String? = nil
    }

    /// PermissionRequest (all tools), Notification elicitation_dialog (no idle_prompt,
    /// no permission_prompt), tool completion -> resolved, Stop -> finished,
    /// UserPromptSubmit / SessionEnd -> clear.
    private static func specs(permissionTimeout: Int, client: HookClient) -> [Spec] {
        if client == .codex {
            return [
                Spec(
                    event: "PermissionRequest", matcher: "",
                    arguments: "permission --timeout \(permissionTimeout) --client codex", timeout: permissionTimeout,
                    statusMessage: "Answer in the notification, or click it to answer here"),
                Spec(event: "Stop", matcher: nil, arguments: "finished --client codex", timeout: 10),
                Spec(event: "UserPromptSubmit", matcher: nil, arguments: "clear --client codex", timeout: 10),
                Spec(event: "SessionEnd", matcher: nil, arguments: "clear --client codex", timeout: 3),
                Spec(event: "Interrupt", matcher: nil, arguments: "clear --client codex", timeout: 3),
            ]
        }
        return [
            Spec(
                event: "PermissionRequest", matcher: "", arguments: "permission --timeout \(permissionTimeout)",
                timeout: permissionTimeout),
            Spec(event: "PostToolUse", matcher: "", arguments: "resolved", timeout: 3),
            Spec(event: "PostToolUseFailure", matcher: "", arguments: "resolved", timeout: 3),
            Spec(
                event: "Notification", matcher: "elicitation_dialog", arguments: "notify", timeout: fireAndForgetTimeout
            ),
            Spec(event: "Stop", matcher: nil, arguments: "finished", timeout: fireAndForgetTimeout),
            Spec(event: "UserPromptSubmit", matcher: nil, arguments: "clear", timeout: fireAndForgetTimeout),
            Spec(event: "SessionEnd", matcher: nil, arguments: "clear", timeout: fireAndForgetTimeout),
        ]
    }

    /// Single-quoted for the shell: a path with spaces or quotes stays one word.
    static func shellQuote(_ text: String) -> String {
        "'" + text.replacingOccurrences(of: "'", with: #"'\''"#) + "'"
    }

    /// Settings with our hooks (re-installing replaces ours, so it is idempotent). Ours
    /// are the handlers that run `hookPath`, however the command spells it: compared
    /// through `canonicalPath` (e.g. resolving symlinks, so a link to the app and the app
    /// itself are the same hook).
    public static func install(
        into settings: JSONValue, hookPath: String, permissionTimeout: Int, client: HookClient = .claude,
        canonicalPath: (String) -> String = { $0 }
    ) throws -> JSONValue {
        guard
            var root = uninstall(from: settings, hookPath: hookPath, client: client, canonicalPath: canonicalPath)
                .objectValue
        else {
            throw SettingsMergerError.notAnObject
        }
        var hooks: [String: JSONValue] = [:]
        if let existing = root["hooks"] {
            guard let object = existing.objectValue else { throw SettingsMergerError.unexpectedShape("hooks") }
            hooks = object
        }
        let canonicalHookPath = canonicalPath(hookPath)
        for spec in specs(permissionTimeout: permissionTimeout, client: client) {
            var groups: [JSONValue] = []
            if let existing = hooks[spec.event] {
                guard let array = existing.arrayValue else {
                    throw SettingsMergerError.unexpectedShape("hooks.\(spec.event)")
                }
                groups = array
            }
            var handler: [String: JSONValue] = [
                "type": "command",
                "command": .string(shellQuote(hookPath) + " " + spec.arguments),
                "timeout": .number(Double(spec.timeout)),
            ]
            if let message = spec.statusMessage { handler["statusMessage"] = .string(message) }
            var group: [String: JSONValue] = ["hooks": .array([.object(handler)])]
            if let matcher = spec.matcher { group["matcher"] = .string(matcher) }
            let originalGroups = settings["hooks"]?[spec.event]?.arrayValue ?? []
            let previousIndex = originalGroups.firstIndex { original in
                guard let handlers = original["hooks"]?.arrayValue, !handlers.isEmpty else { return false }
                return handlers.allSatisfy {
                    isOurHandler(
                        $0, hookPath: hookPath, canonicalHookPath: canonicalHookPath, canonicalPath: canonicalPath)
                }
            }
            if let previousIndex {
                // uninstall keeps every group before the first group containing only
                // our handlers. Replacing it here preserves other groups' trust indices.
                groups.insert(.object(group), at: previousIndex)
            } else {
                groups.append(.object(group))
            }
            hooks[spec.event] = .array(groups)
        }
        root["hooks"] = .object(hooks)
        return .object(root)
    }

    /// True when the settings have a `hooks` object (install records this, so uninstall
    /// can restore an originally empty `"hooks": {}` exactly).
    public static func hasHooksObject(_ settings: JSONValue) -> Bool {
        settings["hooks"]?.objectValue != nil
    }

    /// Settings without our hooks: the handlers whose command runs `hookPath`, quoted in
    /// any way the shell reads, compared through `canonicalPath`. Only containers that our
    /// removal emptied are dropped; anything with an unexpected shape is left exactly as
    /// it is. An emptied `hooks` object is kept when `keepEmptyHooks` (it existed before
    /// install).
    public static func uninstall(
        from settings: JSONValue, hookPath: String, keepEmptyHooks: Bool = false, client: HookClient = .claude,
        canonicalPath: (String) -> String = { $0 }
    ) -> JSONValue {
        guard var root = settings.objectValue, let hooks = root["hooks"]?.objectValue else { return settings }
        let ours = canonicalPath(hookPath)
        func isOurs(_ handler: JSONValue) -> Bool {
            isOurHandler(handler, hookPath: hookPath, canonicalHookPath: ours, canonicalPath: canonicalPath)
        }

        var newHooks = hooks
        var changedAny = false
        for (event, value) in hooks {
            guard let groups = value.arrayValue else { continue }
            var newGroups: [JSONValue] = []
            var changed = false
            for group in groups {
                guard var object = group.objectValue, let handlers = object["hooks"]?.arrayValue else {
                    newGroups.append(group)
                    continue
                }
                let kept = handlers.filter { !isOurs($0) }
                if kept.count == handlers.count {
                    newGroups.append(group)
                    continue
                }
                changed = true
                if !kept.isEmpty {
                    object["hooks"] = .array(kept)
                    newGroups.append(.object(object))
                }
            }
            guard changed else { continue }
            changedAny = true
            if newGroups.isEmpty { newHooks[event] = nil } else { newHooks[event] = .array(newGroups) }
        }
        guard changedAny else { return settings }
        root["hooks"] = newHooks.isEmpty && !keepEmptyHooks ? nil : .object(newHooks)
        return .object(root)
    }

    private static func isOurHandler(
        _ handler: JSONValue, hookPath: String, canonicalHookPath: String, canonicalPath: (String) -> String
    ) -> Bool {
        guard let command = handler["command"]?.stringValue, let parsed = splitCommand(command) else { return false }
        // Relative programs depend on the CLI's working folder and are never ours.
        guard parsed.program.hasPrefix("/") else { return false }
        return parsed.program == hookPath || canonicalPath(parsed.program) == canonicalHookPath
    }

    /// The suffix of every copy of the hook executable, wherever the app is.
    static let hookExecutableSuffix = "/Contents/MacOS/hook-me-up"

    /// Which of our hooks `settings` has. A handler is a hook-me-up handler when its
    /// command's program (first shell word) ends in `/Contents/MacOS/hook-me-up`; it is
    /// ours when that path, through `canonicalPath` (e.g. resolving symlinks), equals
    /// `hookPath`'s, and an event counts as installed only with the arguments `install`
    /// writes (any permission timeout). Reads nothing but `settings`.
    public static func inspect(
        settings: JSONValue, hookPath: String, client: HookClient = .claude, canonicalPath: (String) -> String = { $0 }
    ) -> HookInspection {
        let ours = canonicalPath(hookPath)
        let expected = specs(permissionTimeout: 0, client: client)
        var installed = Set<String>()
        var exact = Set<String>()
        var differences: [String: HookInspection.Difference] = [:]
        var duplicated: [String] = []
        var otherPaths = Set<String>()
        let hooks = settings["hooks"]?.objectValue ?? [:]
        for event in hooks.keys.sorted() {
            var handlers = 0
            for group in hooks[event]?.arrayValue ?? [] {
                for handler in group["hooks"]?.arrayValue ?? [] {
                    guard let command = handler["command"]?.stringValue, let parsed = splitCommand(command),
                        parsed.program.hasSuffix(hookExecutableSuffix)
                    else { continue }
                    handlers += 1
                    // A program that isn't an absolute path is never ours (see uninstall).
                    if !parsed.program.hasPrefix("/") || canonicalPath(parsed.program) != ours {
                        otherPaths.insert(parsed.program)
                    } else if let spec = expected.first(where: { $0.event == event }),
                        matches(parsed.arguments, spec.arguments)
                    {
                        installed.insert(event)
                        if let difference = difference(group: group, handler: handler, spec: spec) {
                            differences[event] = differences[event] ?? difference
                        } else {
                            exact.insert(event)
                        }
                    }
                }
            }
            if handlers > 1 { duplicated.append(event) }
        }
        let events = expected.map(\.event)
        return HookInspection(
            installed: events.filter { installed.contains($0) }, missing: events.filter { !installed.contains($0) },
            duplicated: duplicated, otherPaths: otherPaths.sorted(),
            allHooksDisabled: settings["disableAllHooks"]?.boolValue == true,
            differences: events.filter { !exact.contains($0) }.compactMap { differences[$0] })
    }

    /// How a handler of ours, or its group, differs from what `install` writes: a type
    /// other than `command` (Claude Code then doesn't run the command), or another
    /// matcher (Notification must be `elicitation_dialog`; the others match everything).
    private static func difference(group: JSONValue, handler: JSONValue, spec: Spec) -> HookInspection.Difference? {
        let type = handler["type"]?.stringValue
        guard type == "command" else {
            return .init(event: spec.event, detail: "type \(type.map { "\"\($0)\"" } ?? "missing"), not \"command\"")
        }
        let matcher = group["matcher"]?.stringValue
        let matchesAll = matcher == nil || matcher == "" || matcher == "*"
        let ok = spec.matcher.map { $0.isEmpty ? matchesAll : matcher == $0 } ?? matchesAll
        guard ok else {
            let found = matcher.map { "\"\($0)\"" } ?? "none"
            let wanted = spec.matcher.map { $0.isEmpty ? "\"\" (every tool)" : "\"\($0)\"" } ?? "none"
            return .init(event: spec.event, detail: "matcher \(found), not \(wanted)")
        }
        return nil
    }

    /// Whether a handler's arguments are the ones `install` writes; the permission
    /// timeout may be any number of seconds.
    private static func matches(_ arguments: String, _ expected: String) -> Bool {
        let words = arguments.split(separator: " ")
        if expected.hasPrefix("permission --timeout ") {
            let codex = expected.hasSuffix(" --client codex")
            return words.count == (codex ? 5 : 3) && words[0] == "permission" && words[1] == "--timeout"
                && Int(words[2]) != nil && (!codex || (words[3] == "--client" && words[4] == "codex"))
        }
        return words.joined(separator: " ") == expected
    }

    /// A hook command's program, unquoted as bash reads it, and the rest of the command;
    /// nil when it can't be read. Single quotes keep everything; inside double quotes a
    /// backslash is removed only before `$`, `` ` ``, `"`, `\` or a newline; outside quotes
    /// it is removed before any character; a backslash-newline is a line continuation in
    /// both. An unquoted blank or one of `;&|<>()` ends the word. `$` and `` ` `` are
    /// taken literally (nothing is expanded), so such a program is never ours.
    static func splitCommand(_ command: String) -> (program: String, arguments: String)? {
        var rest = Substring(command)
        var program = ""
        var started = false
        while let char = rest.first {
            let next = rest.dropFirst().first
            if char == "\\", next == "\n" {  // line continuation, removed wherever it is
                rest.removeFirst(2)
                continue
            }
            if char == " " || char == "\t" || char == "\n" {
                if started { break }
                rest.removeFirst()
                continue
            }
            if started, ";&|<>()".contains(char) { break }
            if !started, char == "#" || ";&|<>()".contains(char) { return nil }  // a comment, or no word
            started = true
            rest.removeFirst()
            switch char {
            case "'":
                guard let end = rest.firstIndex(of: "'") else { return nil }
                program += rest[..<end]
                rest = rest[rest.index(after: end)...]
            case "\"":
                var closed = false
                while let inner = rest.first {
                    rest.removeFirst()
                    if inner == "\"" {
                        closed = true
                        break
                    }
                    if inner == "\\", let escaped = rest.first, "$`\"\\\n".contains(escaped) {
                        rest.removeFirst()
                        if escaped != "\n" { program.append(escaped) }
                    } else {
                        program.append(inner)
                    }
                }
                guard closed else { return nil }
            case "\\":
                // Before any character, removed; at the very end, bash drops it too.
                if let escaped = rest.first {
                    rest.removeFirst()
                    program.append(escaped)
                }
            default:
                program.append(char)
            }
        }
        guard !program.isEmpty else { return nil }
        // The arguments as written, without line continuations (ours are plain words).
        return (
            program, rest.replacingOccurrences(of: "\\\n", with: "").trimmingCharacters(in: .whitespacesAndNewlines)
        )
    }

    /// Line diff of the two documents as they would be written ("+ " added, "- "
    /// removed, "  " context, two lines around each change). A comma that only appears
    /// because a sibling was added is not shown as a change.
    public static func diff(old: JSONValue, new: JSONValue, context: Int = 2) -> String {
        diff(oldText: old.pretty(), newText: new.pretty(), context: context)
    }

    /// Line diff of two texts as they are (e.g. the settings file on disk and what would
    /// be written), same format as `diff(old:new:)`.
    public static func diff(oldText: String, newText: String, context: Int = 2) -> String {
        func lines(_ text: String) -> [String] {
            var result = text.components(separatedBy: "\n")
            if result.last == "" { result.removeLast() }  // final newline
            return result
        }
        let a = lines(oldText)
        let b = lines(newText)
        func key(_ line: String) -> String { line.hasSuffix(",") ? String(line.dropLast()) : line }
        let ka = a.map(key)
        let kb = b.map(key)

        // Longest common subsequence table.
        var table = Array(repeating: Array(repeating: 0, count: kb.count + 1), count: ka.count + 1)
        for i in stride(from: ka.count - 1, through: 0, by: -1) {
            for j in stride(from: kb.count - 1, through: 0, by: -1) {
                table[i][j] = ka[i] == kb[j] ? table[i + 1][j + 1] + 1 : max(table[i + 1][j], table[i][j + 1])
            }
        }
        enum Op {
            case same(String)
            case add(String)
            case remove(String)
        }
        var ops: [Op] = []
        var i = 0
        var j = 0
        while i < ka.count || j < kb.count {
            if i < ka.count, j < kb.count, ka[i] == kb[j] {
                ops.append(.same(b[j]))
                i += 1
                j += 1
            } else if j < kb.count, i == ka.count || table[i][j + 1] >= table[i + 1][j] {
                ops.append(.add(b[j]))
                j += 1
            } else {
                ops.append(.remove(a[i]))
                i += 1
            }
        }

        let changed = ops.indices.filter { if case .same = ops[$0] { return false } else { return true } }
        guard !changed.isEmpty else { return "" }
        var show = Set<Int>()
        for index in changed {
            for k in max(0, index - context)...min(ops.count - 1, index + context) { show.insert(k) }
        }
        var lines: [String] = []
        var previous: Int?
        for index in show.sorted() {
            if let previous, index != previous + 1 { lines.append("…") }
            switch ops[index] {
            case .same(let line): lines.append("  " + line)
            case .add(let line): lines.append("+ " + line)
            case .remove(let line): lines.append("- " + line)
            }
            previous = index
        }
        return lines.joined(separator: "\n")
    }
}
