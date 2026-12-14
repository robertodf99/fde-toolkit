import Foundation
import SQLite3
import Testing

@testable import HookMeUp

private let providerID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
private let threadID = "11111111-2222-3333-4444-555555555555"

private final class ThreadDatabase {
    let folder: URL
    let url: URL
    var db: OpaquePointer?

    init(schema: Bool = true) throws {
        folder = FileManager.default.temporaryDirectory.appendingPathComponent("hmu-t3-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
        url = folder.appendingPathComponent("statev2.sqlite")
        try #require(sqlite3_open(url.path, &db) == SQLITE_OK)
        if schema {
            try execute(
                "CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id TEXT PRIMARY KEY, thread_id TEXT)"
            )
            try execute(
                "INSERT INTO orchestration_v2_projection_provider_threads VALUES ('aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee', '11111111-2222-3333-4444-555555555555')"
            )
            try execute(
                "INSERT INTO orchestration_v2_projection_provider_threads VALUES ('ffffffff-ffff-ffff-ffff-ffffffffffff', '22222222-2222-2222-2222-222222222222')"
            )
        }
    }

    func execute(_ sql: String) throws {
        try #require(sqlite3_exec(db, sql, nil, nil, nil) == SQLITE_OK)
    }

    deinit {
        sqlite3_close(db)
        try? FileManager.default.removeItem(at: folder)
    }
}

@Suite struct T3ThreadStoreTests {
    @Test func readsOnlyTheRequestedProviderAndLeavesTheDatabaseUntouched() throws {
        let fixture = try ThreadDatabase()
        let before = try Data(contentsOf: fixture.url)
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == threadID)
        #expect(
            T3ThreadStore.thread(for: "ffffffff-ffff-ffff-ffff-ffffffffffff", databaseURL: fixture.url)
                == "22222222-2222-2222-2222-222222222222")
        #expect(T3ThreadStore.thread(for: "00000000-0000-0000-0000-000000000000", databaseURL: fixture.url) == nil)
        #expect(try Data(contentsOf: fixture.url) == before)
        #expect(try FileManager.default.contentsOfDirectory(atPath: fixture.folder.path) == ["statev2.sqlite"])
    }

    @Test func readsCommittedWALDataWithoutChangingTheDatabaseOrJournal() throws {
        let fixture = try ThreadDatabase()
        try fixture.execute("PRAGMA journal_mode=WAL")
        try fixture.execute(
            "UPDATE orchestration_v2_projection_provider_threads SET thread_id = '33333333-3333-3333-3333-333333333333'"
        )
        let journal = URL(fileURLWithPath: fixture.url.path + "-wal")
        let databaseBefore = try Data(contentsOf: fixture.url)
        let journalBefore = try Data(contentsOf: journal)
        #expect(
            T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == "33333333-3333-3333-3333-333333333333")
        #expect(try Data(contentsOf: fixture.url) == databaseBefore)
        #expect(try Data(contentsOf: journal) == journalBefore)
    }

    @Test func aMissingDatabaseIsNeverCreated() throws {
        let fixture = try ThreadDatabase()
        let missing = fixture.folder.appendingPathComponent("missing.sqlite")
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: missing) == nil)
        #expect(!FileManager.default.fileExists(atPath: missing.path))
    }

    @Test func unavailableSchemaAndCorruptDatabaseFailOpen() throws {
        let fixture = try ThreadDatabase(schema: false)
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == nil)
        let corrupt = fixture.folder.appendingPathComponent("corrupt.sqlite")
        try Data("not a database".utf8).write(to: corrupt)
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: corrupt) == nil)
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.folder) == nil)
    }

    @Test(arguments: ["", "bad/id", "11111111-2222-3333-4444-555555555555\n", String(repeating: "a", count: 1000)])
    func invalidMappedThreadsFailOpen(_ value: String) throws {
        let fixture = try ThreadDatabase()
        try fixture.execute("UPDATE orchestration_v2_projection_provider_threads SET thread_id = '\(value)'")
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == nil)
    }

    @Test func lockedDatabaseHasABoundedWait() throws {
        let fixture = try ThreadDatabase()
        try fixture.execute("BEGIN EXCLUSIVE")
        defer { try? fixture.execute("ROLLBACK") }
        let start = Date()
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == nil)
        #expect(Date().timeIntervalSince(start) < 1)
    }

    @Test func expensiveQueriesAreInterrupted() throws {
        let fixture = try ThreadDatabase(schema: false)
        try fixture.execute(
            """
            CREATE VIEW orchestration_v2_projection_provider_threads AS
            WITH RECURSIVE n(x) AS (VALUES(0) UNION ALL SELECT x+1 FROM n WHERE x < 10000000)
            SELECT CASE WHEN sum(x) > 0 THEN 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee' END AS provider_thread_id,
            '11111111-2222-3333-4444-555555555555' AS thread_id FROM n
            """)
        let start = Date()
        #expect(T3ThreadStore.thread(for: providerID, databaseURL: fixture.url) == nil)
        #expect(Date().timeIntervalSince(start) < 1)
    }
}
