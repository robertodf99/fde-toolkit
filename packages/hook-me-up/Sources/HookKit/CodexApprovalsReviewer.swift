import Darwin
import Foundation
import HookMeUpCore

enum CodexApprovalsReviewer {
    static let maxScanBytes = 64 * 1024 * 1024
    static let chunkBytes = 1024 * 1024
    private static let reviewerKey = Data("approvals_reviewer".utf8)
    private static let newline = Data([10])

    /// Only a known automatic reviewer suppresses the notification. Unknown or
    /// incomplete settings leave the normal permission hook available.
    static func isAutomatic(
        transcriptPath: String?,
        openFile: (String) throws -> FileHandle = openFile
    ) -> Bool {
        guard let transcriptPath, !transcriptPath.isEmpty,
            let file = try? openFile(transcriptPath)
        else { return false }
        defer { try? file.close() }
        guard let size = try? file.seekToEnd() else { return false }
        return isAutomatic(fileSize: size) { offset, count in
            try file.seek(toOffset: offset)
            return try file.read(upToCount: count) ?? Data()
        }
    }

    static func isAutomatic(fileSize: UInt64, readChunk: (UInt64, Int) throws -> Data) -> Bool {
        let start = fileSize > UInt64(maxScanBytes) ? fileSize - UInt64(maxScanBytes) : 0
        var offset = fileSize
        // Keep fragments in reverse order, assembling a spanning record only once.
        var fragments: [Data] = []
        while offset > start {
            let count = Int(min(UInt64(chunkBytes), offset - start))
            offset -= UInt64(count)
            guard let chunk = try? readChunk(offset, count), chunk.count == count else { return false }
            var end = chunk.endIndex
            while let separator = chunk.range(of: newline, options: .backwards, in: chunk.startIndex..<end) {
                var line = chunk[separator.upperBound..<end]
                for fragment in fragments.reversed() { line.append(fragment) }
                fragments.removeAll(keepingCapacity: true)
                if let automatic = reviewer(in: line) { return automatic }
                end = separator.lowerBound
            }
            fragments.append(chunk[chunk.startIndex..<end])
        }
        // Only BOF establishes that the oldest pending record is complete. At the
        // scan cap it may be a partial line, so leave the permission hook available.
        guard start == 0 else { return false }
        var firstLine = Data()
        for fragment in fragments.reversed() { firstLine.append(fragment) }
        return reviewer(in: firstLine) ?? false
    }

    private static func reviewer(in line: Data) -> Bool? {
        // Tool output can be huge or incomplete. Decode only potential settings.
        guard line.range(of: reviewerKey) != nil else { return nil }
        guard let record = try? JSONDecoder().decode(JSONValue.self, from: line), record.objectValue != nil else {
            return false
        }
        let payload = record["payload"]
        let reviewer: String?
        if record["type"]?.stringValue == "turn_context" {
            reviewer = payload?["approvals_reviewer"]?.stringValue
        } else if record["type"]?.stringValue == "event_msg",
            payload?["type"]?.stringValue == "thread_settings_applied"
        {
            reviewer = payload?["thread_settings"]?["approvals_reviewer"]?.stringValue
        } else {
            return nil
        }
        return reviewer == "auto_review" || reviewer == "guardian_subagent"
    }

    private static func openFile(_ path: String) throws -> FileHandle {
        // Nonblocking open plus the regular-file check also avoids waiting on a pipe.
        let fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC)
        guard fd >= 0 else { throw CocoaError(.fileReadUnknown) }
        let file = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        var status = stat()
        guard fstat(fd, &status) == 0, status.st_mode & S_IFMT == S_IFREG else {
            try? file.close()
            throw CocoaError(.fileReadUnknown)
        }
        return file
    }
}
