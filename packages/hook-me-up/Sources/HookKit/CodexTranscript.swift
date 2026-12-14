import Darwin
import Foundation
import HookMeUpCore

/// Bounded access to Codex transcripts shared by permission and Finished checks.
enum CodexTranscript {
    static let maxFirstLineBytes = 1024 * 1024

    /// Only known background sources suppress Finished; uncertainty keeps notifications.
    static func suppressesFinished(
        transcriptPath: String?, openFile: (String) throws -> FileHandle = openFile
    ) -> Bool {
        guard let transcriptPath, !transcriptPath.isEmpty, let file = try? openFile(transcriptPath) else {
            return false
        }
        defer { try? file.close() }
        guard let size = try? file.seekToEnd(), (try? file.seek(toOffset: 0)) != nil,
            let line = firstLine(fileSize: size, readChunk: { try file.read(upToCount: $0) ?? Data() }),
            let record = try? JSONDecoder().decode(JSONValue.self, from: line),
            record["type"]?.stringValue == "session_meta"
        else { return false }
        let source = record["payload"]?["source"]
        return source?.stringValue == "exec" || source?["subagent"]?.objectValue != nil
    }

    /// Stops at the first newline. A capped fragment is never treated as a complete record.
    static func firstLine(fileSize: UInt64, readChunk: (Int) throws -> Data) -> Data? {
        let limit = Int(min(fileSize, UInt64(maxFirstLineBytes)))
        var line = Data()
        while line.count < limit {
            let count = min(16 * 1024, limit - line.count)
            guard let chunk = try? readChunk(count), chunk.count == count else { return nil }
            if let newline = chunk.firstIndex(of: 10) {
                line.append(chunk.prefix(upTo: newline))
                return line
            }
            line.append(chunk)
        }
        return fileSize <= UInt64(maxFirstLineBytes) ? line : nil
    }

    static func openFile(_ path: String) throws -> FileHandle {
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
