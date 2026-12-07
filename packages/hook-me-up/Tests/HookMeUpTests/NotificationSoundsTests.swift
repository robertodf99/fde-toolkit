import Foundation
import HookMeUpCore
import Testing
import UserNotifications

@testable import HookMeUp

@Suite struct NotificationSoundsTests {
    private func withFolders(_ test: (URL, URL) throws -> Void) throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("hmu-sound-test-" + UUID().uuidString)
        let system = root.appendingPathComponent("system")
        try FileManager.default.createDirectory(at: system, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        try test(system, root.appendingPathComponent("Library/Sounds"))
    }

    @Test func copiesMissingSoundsIntoANewFolderWithAppSpecificNames() throws {
        try withFolders { system, user in
            try Data("glass".utf8).write(to: system.appendingPathComponent("Glass.aiff"))
            try Data("tink".utf8).write(to: system.appendingPathComponent("Tink.aiff"))
            let sounds = NotificationSounds(systemDirectory: system, userDirectory: user)
            sounds.prepare()
            #expect(
                FileManager.default.contents(atPath: user.appendingPathComponent("HookMeUp-Glass.aiff").path)
                    == Data("glass".utf8))
            #expect(
                FileManager.default.contents(atPath: user.appendingPathComponent("HookMeUp-Tink.aiff").path)
                    == Data("tink".utf8))
            #expect(
                sounds.sound(for: .input) == UNNotificationSound(named: UNNotificationSoundName("HookMeUp-Glass.aiff")))
            #expect(
                sounds.sound(for: .info) == UNNotificationSound(named: UNNotificationSoundName("HookMeUp-Tink.aiff")))
        }
    }

    @Test func existingFilesAreNeverOverwrittenEvenWhenTheirSizeDiffers() throws {
        try withFolders { system, user in
            try FileManager.default.createDirectory(at: user, withIntermediateDirectories: true)
            for name in ["Glass", "Tink"] {
                try Data("source".utf8).write(to: system.appendingPathComponent(name + ".aiff"))
                try Data("keep existing".utf8).write(to: user.appendingPathComponent("HookMeUp-" + name + ".aiff"))
                try Data("user sound".utf8).write(to: user.appendingPathComponent(name + ".aiff"))
            }
            let sounds = NotificationSounds(systemDirectory: system, userDirectory: user)
            sounds.prepare()
            sounds.prepare()
            for name in ["Glass", "Tink"] {
                #expect(
                    try Data(contentsOf: user.appendingPathComponent("HookMeUp-" + name + ".aiff"))
                        == Data("keep existing".utf8))
                #expect(try Data(contentsOf: user.appendingPathComponent(name + ".aiff")) == Data("user sound".utf8))
            }
        }
    }

    @Test func aMissingSourceFallsBackWithoutPreventingTheOtherSound() throws {
        try withFolders { system, user in
            try Data("glass".utf8).write(to: system.appendingPathComponent("Glass.aiff"))
            let sounds = NotificationSounds(systemDirectory: system, userDirectory: user)
            sounds.prepare()
            #expect(
                sounds.sound(for: .input) == UNNotificationSound(named: UNNotificationSoundName("HookMeUp-Glass.aiff")))
            #expect(sounds.sound(for: .info) == .default)
            #expect(sounds.sound(for: .default) == .default)
            try? FileManager.default.removeItem(at: user.appendingPathComponent("HookMeUp-Glass.aiff"))
            #expect(sounds.sound(for: .input) == .default)
        }
    }

    @Test func aCopyFailureFallsBackWithoutThrowing() throws {
        try withFolders { system, user in
            try Data("glass".utf8).write(to: system.appendingPathComponent("Glass.aiff"))
            try FileManager.default.createDirectory(
                at: user.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Data("blocked".utf8).write(to: user)
            let sounds = NotificationSounds(systemDirectory: system, userDirectory: user)
            sounds.prepare()
            #expect(sounds.sound(for: .input) == .default)
            #expect(sounds.sound(for: .info) == .default)
        }
    }
}
