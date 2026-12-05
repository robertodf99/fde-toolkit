import AgentKit
import Foundation
import HookMeUpCore
import UserNotifications

/// Local copies for the non-sandboxed app's Library/Sounds lookup; never bundled.
struct NotificationSounds {
    let systemDirectory: URL
    let userDirectory: URL

    init(
        systemDirectory: URL = URL(fileURLWithPath: "/System/Library/Sounds", isDirectory: true),
        userDirectory: URL = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Sounds")
    ) {
        self.systemDirectory = systemDirectory
        self.userDirectory = userDirectory
    }

    /// Runs before notifications start. Existing files are always left alone.
    func prepare() {
        let files = FileManager.default
        do {
            try files.createDirectory(at: userDirectory, withIntermediateDirectories: true)
        } catch {
            AgentLog.info("could not prepare notification sound folder: \(error)")
            return
        }
        for name in ["Glass", "Tink"] {
            let destination = userDirectory.appendingPathComponent("HookMeUp-" + name + ".aiff")
            guard !files.fileExists(atPath: destination.path) else { continue }
            do {
                try files.copyItem(at: systemDirectory.appendingPathComponent(name + ".aiff"), to: destination)
            } catch {
                AgentLog.info("could not prepare notification sound \(name): \(error)")
            }
        }
    }

    /// Missing or unreadable copies select the default notification sound.
    func sound(for selection: NotificationSound) -> UNNotificationSound {
        let name: String
        switch selection {
        case .default: return .default
        case .input: name = "HookMeUp-Glass.aiff"
        case .info: name = "HookMeUp-Tink.aiff"
        }
        let path = userDirectory.appendingPathComponent(name).path
        let files = FileManager.default
        let attributes = try? files.attributesOfItem(atPath: path)
        guard attributes?[.type] as? FileAttributeType == .typeRegular, files.isReadableFile(atPath: path) else {
            return .default
        }
        return UNNotificationSound(named: UNNotificationSoundName(name))
    }
}
