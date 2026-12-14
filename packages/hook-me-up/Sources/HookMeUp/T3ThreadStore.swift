import Foundation
import HookMeUpCore
import SQLite3

/// Read-only fallback for Codex sessions whose hook did not inherit T3's thread id.
/// Call off the main thread. Missing files, schema changes, locks and invalid ids fail open.
enum T3ThreadStore {
    static func thread(for sessionID: String, databaseURL: URL) -> String? {
        guard AppThreadID.valid(sessionID) != nil else { return nil }
        var info = stat()
        guard stat(databaseURL.path, &info) == 0, info.st_mode & S_IFMT == S_IFREG else { return nil }
        var db: OpaquePointer?
        let opened = sqlite3_open_v2(databaseURL.path, &db, SQLITE_OPEN_READONLY | SQLITE_OPEN_NOMUTEX, nil)
        defer { sqlite3_close(db) }
        guard opened == SQLITE_OK, let db else { return nil }
        sqlite3_busy_timeout(db, 50)
        // Bound CPU work as well as lock waits, including an unexpectedly expensive schema.
        var deadline = DispatchTime.now().uptimeNanoseconds + 100_000_000
        return withUnsafeMutablePointer(to: &deadline) { deadline in
            sqlite3_progress_handler(
                db, 1000,
                { context in
                    guard let context else { return 1 }
                    return DispatchTime.now().uptimeNanoseconds >= context.assumingMemoryBound(to: UInt64.self).pointee
                        ? 1 : 0
                }, deadline)
            defer { sqlite3_progress_handler(db, 0, nil, nil) }
            var statement: OpaquePointer?
            defer { sqlite3_finalize(statement) }
            let query =
                "SELECT thread_id FROM orchestration_v2_projection_provider_threads WHERE provider_thread_id = ? LIMIT 1"
            guard sqlite3_prepare_v2(db, query, -1, &statement, nil) == SQLITE_OK else { return nil }
            let transient = unsafeBitCast(-1, to: sqlite3_destructor_type.self)
            guard sqlite3_bind_text(statement, 1, sessionID, -1, transient) == SQLITE_OK,
                sqlite3_step(statement) == SQLITE_ROW,
                sqlite3_column_type(statement, 0) == SQLITE_TEXT,
                sqlite3_column_bytes(statement, 0) == 36,
                let text = sqlite3_column_text(statement, 0)
            else { return nil }
            return AppThreadID.valid(String(cString: text))
        }
    }
}
