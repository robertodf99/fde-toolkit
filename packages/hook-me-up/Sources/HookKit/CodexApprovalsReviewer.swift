import Darwin
import Foundation
import HookMeUpCore

enum CodexApprovalsReviewer {
    static let maxTailBytes = 2 * 1024 * 1024

    /// Only a known automatic reviewer suppresses the notification. Unknown or
    /// incomplete settings leave the normal permission hook available.
    static func isAutomatic(
        transcriptPath: String?,
        readTail: (String, Int) throws -> (data: Data, isTruncated: Bool) = readTail
    ) -> Bool {
        guard let transcriptPath, !transcriptPath.isEmpty,
            let tail = try? readTail(transcriptPath, maxTailBytes), tail.data.count <= maxTailBytes
        else { return false }
        var lines = tail.data.split(separator: 10, omittingEmptySubsequences: false)
        // A seek into the tail can land inside a JSON record. Never use that fragment.
        if tail.isTruncated { lines.removeFirst() }
        let decoder = JSONDecoder()
        for line in lines.reversed() {
            if line.allSatisfy({ [9, 13, 32].contains($0) }) { continue }
            // A malformed recent record might contain a reviewer change: fail open.
            guard let record = try? decoder.decode(JSONValue.self, from: Data(line)),
                record.objectValue != nil
            else { return false }
            let payload = record["payload"]
            let reviewer: String?
            if record["type"]?.stringValue == "turn_context" {
                reviewer = payload?["approvals_reviewer"]?.stringValue
            } else if record["type"]?.stringValue == "event_msg",
                payload?["type"]?.stringValue == "thread_settings_applied"
            {
                reviewer = payload?["thread_settings"]?["approvals_reviewer"]?.stringValue
            } else {
                continue
            }
            return reviewer == "auto_review" || reviewer == "guardian_subagent"
        }
        return false
    }

    private static func readTail(_ path: String, _ maxBytes: Int) throws -> (data: Data, isTruncated: Bool) {
        // Nonblocking open plus the regular-file check also avoids waiting on a pipe.
        let fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC)
        guard fd >= 0 else { throw CocoaError(.fileReadUnknown) }
        let file = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        defer { try? file.close() }
        var status = stat()
        guard fstat(fd, &status) == 0, status.st_mode & S_IFMT == S_IFREG else {
            throw CocoaError(.fileReadUnknown)
        }
        let end = try file.seekToEnd()
        let count = min(end, UInt64(maxBytes))
        try file.seek(toOffset: end - count)
        let data = try file.read(upToCount: Int(count)) ?? Data()
        guard data.count == Int(count) else { throw CocoaError(.fileReadUnknown) }
        return (data, end > count)
    }
}
