import Foundation
import HookMeUpCore
import SetupKit

/// `hook-me-up-setup doctor`: checks an installation, from the app to the notification
/// settings, and says how to fix what is off. Reads through `DoctorProbe` only and
/// changes nothing.
public enum Doctor {
    /// The installer's LaunchAgent label.
    public static let installerLabel = "io.github.robertodf99.hook-me-up"
    /// How long the agent has to connect and to answer.
    public static let agentTimeout: TimeInterval = 2
    static let installer =
        "curl -fsSL https://raw.githubusercontent.com/robertodf99/fde-toolkit/main/packages/hook-me-up/install.sh | bash"
    static let notificationSettings = "System Settings > Notifications > Hook Me Up"
    static let notHome = "not checked: --home is not your home folder"

    /// What to check.
    public struct Options: Equatable, Sendable {
        /// The home folder whose LaunchAgents (and default settings) are checked.
        public var home: String
        /// Whether `home` is the user's own home: only then is launchd asked.
        public var isRealHome: Bool
        /// The app bundle to check.
        public var app: String
        /// The Claude Code settings file.
        public var settings: String
        /// Codex user hook file, checked without requiring the Codex CLI.
        public var codexHooks: String
        /// The agent's socket; nil skips the checks that need the running agent.
        public var socket: String?
        /// The user id, for `launchctl` commands in fixes.
        public var uid: UInt32

        /// Creates options.
        public init(
            home: String, isRealHome: Bool, app: String, settings: String, socket: String?, uid: UInt32,
            codexHooks: String? = nil
        ) {
            self.home = home
            self.isRealHome = isRealHome
            self.app = app
            self.settings = settings
            self.codexHooks = codexHooks ?? home + "/.codex/hooks.json"
            self.socket = socket
            self.uid = uid
        }

        /// Options from the command line; what isn't given is derived. The app is the
        /// one this program runs from (`executablePath`, symlinks resolved, so a link to
        /// it counts), else `<home>/Applications/Hook Me Up.app`. The running agent is
        /// checked for the user's own home, or at an explicit `socket`.
        public static func resolve(
            home: String?, app: String?, settings: String?, socket: String?, codexHooks: String? = nil,
            executablePath: String?,
            realHome: String, uid: UInt32, probe: some DoctorProbe
        ) -> Options {
            let home = home ?? realHome
            let isRealHome = probe.canonicalPath(home) == probe.canonicalPath(realHome)
            let app =
                app ?? executablePath.flatMap { AppLocation.appContaining(probe.canonicalPath($0)) }
                ?? home + "/Applications/Hook Me Up.app"
            return Options(
                home: home, isRealHome: isRealHome, app: app, settings: settings ?? home + "/.claude/settings.json",
                socket: socket ?? (isRealHome ? HookMeUpPaths.socketURL(home: URL(fileURLWithPath: home)).path : nil),
                uid: uid, codexHooks: codexHooks)
        }
    }

    /// The app being checked.
    struct Installation {
        let app: String
        let version: String
        let build: String

        init(app: String, probe: some DoctorProbe) {
            self.app = app
            let info =
                probe.contents(of: app + "/Contents/Info.plist").flatMap {
                    try? PropertyListSerialization.propertyList(from: $0, format: nil)
                } as? [String: Any]
            version = info?["CFBundleShortVersionString"] as? String ?? "unknown"
            build = info?["CFBundleVersion"] as? String ?? "unknown"
        }

        var hookPath: String { app + "/Contents/MacOS/hook-me-up" }
        var setupPath: String { app + "/Contents/MacOS/hook-me-up-setup" }
        var agentPath: String { app + "/Contents/MacOS/HookMeUp" }
        /// How to get the agent of this installation running again.
        var restart: String { "Run the installer again (it restarts the agent):\n\(installer)" }
    }

    /// Runs every check.
    public static func run(_ options: Options, probe: some DoctorProbe) -> DoctorReport {
        let install = Installation(app: options.app, probe: probe)
        var checks = [appCheck(install, probe)]
        let launchAgent = launchAgentCheck(install, options, probe)
        checks.append(launchAgent.check)
        checks.append(processCheck(launchAgent.plist, install, options, probe))
        let reply = options.socket.map { probe.queryAgent(socketPath: $0, timeout: agentTimeout) }
        checks.append(agentCheck(reply, options, install))
        var status: AgentStatus?
        if case .status(let answer)? = reply { status = answer }
        let noStatus = options.socket == nil ? notHome : "not checked: the agent didn't answer"
        checks.append(versionCheck(status, install, skipped: noStatus))
        checks += hookChecks(install, options, probe)
        checks += codexHookChecks(install, options, probe)
        checks += notificationChecks(status, install, skipped: noStatus)
        checks.append(pauseCheck(status, skipped: noStatus))
        checks.append(editorExtensionCheck(install, options, probe))
        return DoctorReport(checks: checks)
    }

    // MARK: Checks

    static func appCheck(_ install: Installation, _ probe: some DoctorProbe) -> DoctorCheck {
        let missing = ["HookMeUp", "hook-me-up", "hook-me-up-setup"].filter {
            !probe.isExecutable(install.app + "/Contents/MacOS/" + $0)
        }
        guard missing.isEmpty else {
            let detail =
                probe.exists(install.app)
                ? "\(install.app) is incomplete (no \(missing.joined(separator: ", ")))"
                : "no app at \(install.app)"
            let fix = "Install it again:\n\(installer)\nor check another copy with --app <path>."
            return DoctorCheck("App", .fail, detail, fix: fix)
        }
        return DoctorCheck("App", .pass, "Hook Me Up \(install.version) (\(install.build)) at \(install.app)")
    }

    struct LaunchAgentResult {
        var check: DoctorCheck
        /// The LaunchAgent that starts this app: (label, plist path).
        var plist: (label: String, path: String)?
    }

    /// The installer's LaunchAgent, and whether it starts this app.
    static func launchAgentCheck(
        _ install: Installation, _ options: Options, _ probe: some DoctorProbe
    ) -> LaunchAgentResult {
        let folder = options.home + "/Library/LaunchAgents"
        let path = "\(folder)/\(installerLabel).plist"
        let fix = "Run the installer again:\n\(installer)"
        guard let data = probe.contents(of: path) else {
            return LaunchAgentResult(
                check: DoctorCheck(
                    "LaunchAgent", .fail, "none in \(folder): the agent doesn't start at login", fix: fix),
                plist: nil)
        }
        let program = programPath(in: data)
        guard program.map(probe.canonicalPath) == probe.canonicalPath(install.agentPath) else {
            return LaunchAgentResult(
                check: DoctorCheck(
                    "LaunchAgent", .fail, "\(installerLabel) starts \(program ?? "nothing it can read"), not this app",
                    fix: fix),
                plist: nil)
        }
        return LaunchAgentResult(
            check: DoctorCheck("LaunchAgent", .pass, "\(installerLabel) starts this app"),
            plist: (installerLabel, path))
    }

    /// The program a LaunchAgent property list starts (`ProgramArguments[0]`, else `Program`).
    static func programPath(in plist: Data) -> String? {
        guard let object = try? PropertyListSerialization.propertyList(from: plist, format: nil) as? [String: Any]
        else { return nil }
        if let arguments = object["ProgramArguments"] as? [String], let first = arguments.first { return first }
        return object["Program"] as? String
    }

    static func processCheck(
        _ plist: (label: String, path: String)?, _ install: Installation, _ options: Options,
        _ probe: some DoctorProbe
    ) -> DoctorCheck {
        guard options.isRealHome else { return DoctorCheck("Agent process", .skipped, notHome) }
        guard let plist else { return DoctorCheck("Agent process", .skipped, "no LaunchAgent starts this app") }
        let service = "gui/\(options.uid)/\(plist.label)"
        switch probe.launchAgentState(label: plist.label) {
        case .running(let pid):
            return DoctorCheck("Agent process", .pass, "running (pid \(pid))")
        case .notRunning:
            return DoctorCheck(
                "Agent process", .fail, "loaded but not running (quit from the menu, or it keeps stopping)",
                fix: "launchctl kickstart \(service)")
        case .notLoaded:
            return DoctorCheck(
                "Agent process", .fail, "\(plist.label) is not loaded, so the agent isn't running",
                fix: "launchctl bootstrap gui/\(options.uid) \(quoted(plist.path))")
        case .unknown(let reason):
            return DoctorCheck("Agent process", .warn, "launchctl couldn't tell: \(reason)")
        }
    }

    static func agentCheck(_ reply: AgentReply?, _ options: Options, _ install: Installation) -> DoctorCheck {
        guard let reply, let socket = options.socket else {
            return DoctorCheck("Agent", .skipped, notHome + " (--socket <path> checks an agent)")
        }
        switch reply {
        case .status(let status):
            let waiting = status.pendingCount == 1 ? "1 request waiting" : "\(status.pendingCount) requests waiting"
            return DoctorCheck("Agent", .pass, "answers on its socket (\(waiting))")
        case .noSocket:
            return DoctorCheck("Agent", .fail, "not running: no socket at \(socket)", fix: install.restart)
        case .notListening:
            return DoctorCheck(
                "Agent", .fail, "not running: nothing listens on \(socket)", fix: install.restart)
        case .closedWithoutAnswer:
            return DoctorCheck(
                "Agent", .warn, "the agent that runs is too old to answer status questions",
                fix: "Restart it with the installed version. " + install.restart)
        case .timedOut:
            return DoctorCheck(
                "Agent", .fail, "didn't answer within \(Int(agentTimeout)) s", fix: install.restart)
        case .failed(let reason):
            return DoctorCheck("Agent", .fail, "couldn't ask it: \(reason)", fix: install.restart)
        }
    }

    static func versionCheck(_ status: AgentStatus?, _ install: Installation, skipped: String) -> DoctorCheck {
        guard let status else { return DoctorCheck("Agent version", .skipped, skipped) }
        guard status.version == install.version, status.build == install.build else {
            return DoctorCheck(
                "Agent version", .warn,
                "the agent that runs is \(status.version) (\(status.build)); the app is \(install.version) (\(install.build))",
                fix: install.restart)
        }
        return DoctorCheck("Agent version", .pass, "\(status.version) (\(status.build)), the same as the app")
    }

    static func hookChecks(_ install: Installation, _ options: Options, _ probe: some DoctorProbe) -> [DoctorCheck] {
        let settings = options.settings
        let fix = "Add them (shows the changes and asks first):\n" + installCommand(install, options)
        guard let data = probe.contents(of: settings) else {
            let detail =
                probe.exists(settings)
                ? "\(settings) can't be read" : "\(settings) doesn't exist, so there are no hooks"
            return [DoctorCheck("Hooks", .fail, detail, fix: fix)]
        }
        guard let value = try? JSONDecoder().decode(JSONValue.self, from: data), value.objectValue != nil else {
            return [
                DoctorCheck(
                    "Hooks", .fail, "\(settings) is not a valid JSON object",
                    fix: "Correct it by hand (Claude Code can't read it either), then run:\n"
                        + installCommand(install, options))
            ]
        }
        let found = SettingsMerger.inspect(
            settings: value, hookPath: install.hookPath, canonicalPath: probe.canonicalPath)
        var checks: [DoctorCheck] = []
        if found.installed.isEmpty {
            checks.append(DoctorCheck("Hooks", .fail, "\(settings) has none of Hook Me Up's hooks", fix: fix))
        } else if !found.missing.isEmpty {
            checks.append(
                DoctorCheck(
                    "Hooks", .fail, "missing for \(found.missing.joined(separator: ", ")) in \(settings)", fix: fix))
        } else {
            checks.append(DoctorCheck("Hooks", .pass, "all seven events run \(install.hookPath)"))
        }
        if !found.differences.isEmpty {
            let details = found.differences.map { "\($0.event): \($0.detail)" }
            checks.append(
                DoctorCheck(
                    "Hooks set up differently", .warn,
                    details.joined(separator: "; ") + " (requests may be missed or notified twice)",
                    fix: "Install them again; that rewrites them as the installer writes them:\n"
                        + installCommand(install, options)))
        }
        if found.allHooksDisabled {
            checks.append(
                DoctorCheck(
                    "Hooks disabled", .fail, "\(settings) sets \"disableAllHooks\": true, so Claude Code runs no hooks",
                    fix: "Remove \"disableAllHooks\": true from \(settings)."))
        }
        if !found.duplicated.isEmpty {
            checks.append(
                DoctorCheck(
                    "Duplicate hooks", .warn,
                    "hook-me-up runs more than once for \(found.duplicated.joined(separator: ", ")), so their notifications show twice",
                    fix: "Keep one hook-me-up entry per event in \(settings)."))
        }
        if !found.otherPaths.isEmpty {
            let removals = otherHookRemovals(found.otherPaths, setup: install.setupPath, settings: settings)
            var fix: [String] = []
            if !removals.commands.isEmpty {
                fix.append("If that copy is gone or unused, remove its hooks (shows the changes and asks first):")
                fix += removals.commands
            }
            if !removals.byHand.isEmpty {
                fix.append(
                    removals.commands.isEmpty
                        ? "If that copy is gone or unused, remove by hand from \(settings):"
                        : "Remove by hand from \(settings):")
                fix += removals.byHand
            }
            checks.append(
                DoctorCheck(
                    "Other installation", .warn,
                    "\(settings) also runs hook-me-up from \(found.otherPaths.joined(separator: ", "))",
                    fix: fix.joined(separator: "\n")))
        }
        return checks
    }

    static func codexHookChecks(_ install: Installation, _ options: Options, _ probe: some DoctorProbe) -> [DoctorCheck]
    {
        let path = options.codexHooks
        let command =
            "\(quoted(install.setupPath)) install --client codex --settings \(quoted(path)) --hook \(quoted(install.hookPath))"
            + " --state "
            + quoted(
                HookMeUpPaths.supportFolder(home: URL(fileURLWithPath: options.home)).appendingPathComponent(
                    "setup-state.json"
                ).path)
        let fix = "Add them (shows the changes and asks first):\n" + command
        guard let data = probe.contents(of: path) else {
            return [
                probe.exists(path)
                    ? DoctorCheck(
                        "Codex hooks", .warn,
                        "\(path) can't be read; unable to tell whether Hook Me Up is set up")
                    : DoctorCheck("Codex", .info, "not set up")
            ]
        }
        guard let value = try? JSONDecoder().decode(JSONValue.self, from: data), value.objectValue != nil,
            value["hooks"] == nil || value["hooks"]?.objectValue != nil
        else {
            let namesOurHook = String(decoding: data, as: UTF8.self).contains(install.hookPath)
            return [
                DoctorCheck(
                    "Codex hooks", namesOurHook ? .fail : .warn,
                    "\(path) is not a valid hooks JSON object; "
                        + (namesOurHook
                            ? "it contains this installation's hook path"
                            : "unable to tell whether Hook Me Up is set up"),
                    fix: namesOurHook ? "Correct the JSON in \(path) before running Codex." : nil)
            ]
        }
        let found = SettingsMerger.inspect(
            settings: value, hookPath: install.hookPath, client: .codex, canonicalPath: probe.canonicalPath)
        let hasOurHandlers =
            SettingsMerger.uninstall(
                from: value, hookPath: install.hookPath, client: .codex, canonicalPath: probe.canonicalPath) != value
        guard hasOurHandlers || !found.otherPaths.isEmpty else { return [DoctorCheck("Codex", .info, "not set up")] }
        var checks = [
            DoctorCheck(
                "Codex hooks", found.missing.isEmpty ? .pass : .fail,
                found.missing.isEmpty
                    ? "all five events run \(install.hookPath)"
                    : "missing for \(found.missing.joined(separator: ", ")) in \(path)",
                fix: found.missing.isEmpty ? nil : fix)
        ]
        if !found.differences.isEmpty {
            checks.append(
                DoctorCheck(
                    "Codex hooks set up differently", .warn,
                    found.differences.map { "\($0.event): \($0.detail)" }.joined(separator: "; "), fix: fix))
        }
        if !found.duplicated.isEmpty {
            checks.append(
                DoctorCheck(
                    "Codex duplicate hooks", .warn,
                    "hook-me-up runs more than once for \(found.duplicated.joined(separator: ", "))",
                    fix: "Keep one hook-me-up handler per event in \(path)."))
        }
        if !found.otherPaths.isEmpty {
            checks.append(
                DoctorCheck(
                    "Codex other installation", .warn,
                    "\(path) also runs hook-me-up from \(found.otherPaths.joined(separator: ", "))",
                    fix:
                        "Keep the hooks for the app you use; remove the others with uninstall --client codex and an explicit --settings and --hook."
                ))
        }
        let config = URL(fileURLWithPath: path).deletingLastPathComponent().appendingPathComponent("config.toml").path
        if let data = probe.contents(of: config), let text = String(data: data, encoding: .utf8) {
            // Deliberately a text check of standard TOML tables, not a trust lookup.
            // [hooks.state.*] belongs to Codex and is never treated as inline hooks.
            var section = ""
            var disabled = false
            var inline = false
            for raw in text.components(separatedBy: .newlines) {
                let line = raw.split(separator: "#", maxSplits: 1, omittingEmptySubsequences: false)[0]
                    .trimmingCharacters(in: .whitespaces)
                if line.hasPrefix("[") {
                    section = line.replacingOccurrences(of: " ", with: "").replacingOccurrences(of: "\t", with: "")
                    let table = section.trimmingCharacters(in: CharacterSet(charactersIn: "[]"))
                    if table == "hooks" || table.hasPrefix("hooks."), !table.hasPrefix("hooks.state") {
                        inline = true
                    }
                } else if (section == "[features]"
                    && line.range(of: #"^hooks\s*=\s*false\s*$"#, options: .regularExpression) != nil)
                    || (section.isEmpty
                        && line.range(of: #"^features\s*\.\s*hooks\s*=\s*false\s*$"#, options: .regularExpression)
                            != nil)
                {
                    disabled = true
                }
            }
            if disabled {
                checks.append(
                    DoctorCheck(
                        "Codex hooks disabled", .fail, "\(config) sets features.hooks = false",
                        fix: "Enable hooks in Codex's config.toml."))
            }
            if inline {
                checks.append(
                    DoctorCheck(
                        "Codex inline hooks", .warn,
                        "\(config) also defines hooks in TOML; Codex warns when the same layer uses both formats",
                        fix:
                            "Keep hook definitions in one format; review config.toml and hooks.json yourself. Do not remove [hooks.state.*]."
                    ))
            }
        }
        checks.append(
            DoctorCheck("Codex trust", .info, "review /hooks in Codex to trust these hooks; trust is not queried here"))
        return checks
    }

    /// How to remove hooks that run hook-me-up from `otherPaths` (another installation):
    /// `uninstall` takes only an absolute path, so each absolute one gets the command that
    /// removes its hooks from `settings` (run with `setup`); the others (relative, `~/…`,
    /// `$HOME/…`: the settings file doesn't name the file itself) can only be removed by
    /// hand.
    public static func otherHookRemovals(
        _ otherPaths: [String], setup: String, settings: String
    ) -> (commands: [String], byHand: [String]) {
        let commands = otherPaths.filter { $0.hasPrefix("/") }.map {
            "\(quoted(setup)) uninstall --settings \(quoted(settings)) --hook \(quoted($0))"
        }
        let byHand = otherPaths.filter { !$0.hasPrefix("/") }.map {
            "the entries that run \($0), which is not an absolute path"
        }
        return (commands, byHand)
    }

    static func notificationChecks(_ status: AgentStatus?, _ install: Installation, skipped: String) -> [DoctorCheck] {
        let openIt = "\nTo open it: \(quoted(install.setupPath)) notifications --open-settings"
        guard let authorization = status?.notifications else {
            return [
                DoctorCheck("Notifications", .skipped, skipped), DoctorCheck("Notification style", .skipped, skipped),
            ]
        }
        let allow: DoctorCheck =
            switch authorization.status {
            case .authorized: DoctorCheck("Notifications", .pass, "allowed")
            case .provisional: DoctorCheck("Notifications", .pass, "allowed quietly (provisional)")
            case .denied:
                DoctorCheck(
                    "Notifications", .fail, "turned off for Hook Me Up, so every request goes to the terminal",
                    fix: "Turn on Allow notifications in \(notificationSettings)." + openIt)
            case .notDetermined:
                DoctorCheck(
                    "Notifications", .warn, "macOS hasn't asked yet, or the question still waits for your answer",
                    fix: "Click Allow when macOS asks about Hook Me Up, or turn them on in \(notificationSettings)."
                        + openIt)
            case .unknown:
                DoctorCheck(
                    "Notifications", .warn, "the agent reports a state this version of the doctor doesn't know",
                    fix: "Check \(notificationSettings), and update Hook Me Up.")
            }
        guard authorization.allowsNotifications else {
            return [allow, DoctorCheck("Notification style", .skipped, "notifications are not allowed")]
        }
        let toAlerts = "Set the style to Alerts in \(notificationSettings)." + openIt
        let style =
            switch authorization.alertStyle {
            case .alert: DoctorCheck("Notification style", .pass, "Alerts: requests stay on screen until you answer")
            case .banner:
                DoctorCheck(
                    "Notification style", .warn, "Banners: requests leave the screen after a few seconds",
                    fix: toAlerts)
            case .none:
                DoctorCheck(
                    "Notification style", .fail, "None: requests never show on screen, only in Notification Center",
                    fix: toAlerts)
            case .unknown:
                DoctorCheck(
                    "Notification style", .warn, "a style this version of the doctor doesn't know", fix: toAlerts)
            }
        return [allow, style]
    }

    static func pauseCheck(_ status: AgentStatus?, skipped: String) -> DoctorCheck {
        guard let status else { return DoctorCheck("Pause", .skipped, skipped) }
        guard status.paused else { return DoctorCheck("Pause", .pass, "not paused") }
        return DoctorCheck(
            "Pause", .info, "paused: requests go to the terminal until the pause ends",
            fix: "To end it now, choose Resume in the Hook Me Up menu-bar item.")
    }

    /// Which VS Code-family editors have Hook Me Up's extension (`EditorExtension`), which
    /// shows the session's terminal on a click. Information only: it never fails. An editor
    /// counts when its extensions folder is in the checked home; a registry that can't be
    /// read, isn't valid or is too large counts as without the extension. For the editors
    /// without it, the note gives the command that adds it from this app.
    static func editorExtensionCheck(
        _ install: Installation, _ options: Options, _ probe: some DoctorProbe
    ) -> DoctorCheck {
        let name = "Editor extension"
        var with: [EditorExtension.Editor] = []
        var without: [EditorExtension.Editor] = []
        for editor in EditorExtension.editors {
            guard let folder = EditorExtension.extensionsFolder(of: editor, home: options.home), probe.exists(folder)
            else { continue }
            let registry = probe.contents(of: folder + "/extensions.json")
            if let registry, registry.count <= EditorExtension.maxRegistryBytes,
                EditorExtension.isInstalled(registry: registry)
            {
                with.append(editor)
            } else {
                without.append(editor)
            }
        }
        guard !with.isEmpty || !without.isEmpty else {
            return DoctorCheck(
                name, .info, "none of VS Code, VS Code Insiders, Cursor or Windsurf has an extensions folder")
        }
        let names = { (editors: [EditorExtension.Editor]) in editors.map(\.name).joined(separator: ", ") }
        let installed = with.isEmpty ? [] : ["installed in \(names(with))"]
        guard !without.isEmpty else { return DoctorCheck(name, .info, installed.joined()) }
        let detail = (installed + ["not in \(names(without))"]).joined(separator: "; ")
        let vsix = install.app + "/Contents/Resources/" + EditorExtension.packageName
        guard probe.exists(vsix) else {
            return DoctorCheck(
                name, .info, detail,
                fix: "This app has no editor extension to add (\(vsix) is missing); update Hook Me Up.")
        }
        let commands = without.map { "\($0.commandLineTool) --install-extension \(quoted(vsix))" }
        let fix =
            ["Without it, a click focuses the editor's window but not the session's terminal. To add it:"] + commands
            + ["then reload the editor's open windows."]
        return DoctorCheck(name, .info, detail, fix: fix.joined(separator: "\n"))
    }

    // MARK: Commands in fixes

    /// The command that adds the hooks of `install` to the checked settings.
    static func installCommand(_ install: Installation, _ options: Options) -> String {
        var words = [quoted(install.setupPath), "install", "--settings", quoted(options.settings)]
        words += ["--hook", quoted(install.hookPath)]
        if !options.isRealHome {
            // Keep the installer's bookkeeping out of the real home too.
            let support = HookMeUpPaths.socketURL(home: URL(fileURLWithPath: options.home)).deletingLastPathComponent()
            words += ["--state", quoted(support.appendingPathComponent("setup-state.json").path)]
        }
        return words.joined(separator: " ")
    }

    /// `text` as one shell word: as is when it has no special characters, else single-quoted.
    public static func quoted(_ text: String) -> String {
        let plain = Set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/._-+:@%=,")
        if !text.isEmpty, text.allSatisfy(plain.contains) { return text }
        return "'" + text.replacingOccurrences(of: "'", with: #"'\''"#) + "'"
    }
}
