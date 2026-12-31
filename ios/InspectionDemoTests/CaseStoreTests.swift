import XCTest
@testable import InspectionDemo

final class CaseStoreTests: XCTestCase {

    private let store = InMemoryCaseStore()
    private let all = ["DEMO-A", "DEMO-B", "DEMO-C", "DEMO-D", "DEMO-E"]
    private let part = Portion(left: 0, top: 0, right: 1, bottom: 1)

    private func references(_ query: String) throws -> [String] {
        try store.listCases().matching(query).map(\.id)
    }

    func testListsTheBundledCasesInOrder() throws {
        XCTAssertEqual(try references(""), all)
    }

    func testFindsCasesByReference() throws {
        XCTAssertEqual(try references("DEMO-C"), ["DEMO-C"])
        XCTAssertEqual(try references("demo c"), ["DEMO-C"])
        XCTAssertEqual(try references("  c "), ["DEMO-C"])
        XCTAssertEqual(try references("DEMO-X"), [])
        XCTAssertEqual(try references("demo"), all)
        XCTAssertEqual(try references("   "), all)
    }

    func testKeepsNotesAndPartsWithTheirCaseAndKeepsTheOrder() throws {
        _ = try store.listCases()
        try store.saveNote("Tape is loose", for: "DEMO-B")
        try store.savePortion(part, for: "DEMO-B")

        XCTAssertEqual(try store.openCase("DEMO-B").note, "Tape is loose")
        XCTAssertEqual(try store.openCase("DEMO-B").portion, part)
        XCTAssertEqual(try store.openCase("DEMO-A").note, "")
        XCTAssertNil(try store.openCase("DEMO-A").portion)
        XCTAssertEqual(try references(""), all)
    }

    func testResetForgetsNotesAndParts() throws {
        _ = try store.listCases()
        try store.saveNote("Note", for: "DEMO-A")
        try store.savePortion(part, for: "DEMO-A")
        store.reset()

        XCTAssertEqual(try store.openCase("DEMO-A").note, "")
        XCTAssertNil(try store.openCase("DEMO-A").portion)
        XCTAssertEqual(try references(""), all)
    }

    func testANewStoreStartsFromTheBundledCases() throws {
        _ = try store.listCases()
        try store.saveNote("Note", for: "DEMO-A")
        XCTAssertEqual(try InMemoryCaseStore().openCase("DEMO-A").note, "")
    }

    func testAnUnknownCaseIsAnErrorAndNothingIsInvented() throws {
        _ = try store.listCases()
        XCTAssertThrowsError(try store.openCase("DEMO-X")) { XCTAssertTrue($0 is LocalReadError) }
        XCTAssertThrowsError(try store.saveNote("Note", for: "DEMO-X")) { XCTAssertTrue($0 is LocalSaveError) }
        XCTAssertEqual(try references(""), all)
    }

    func testAFileThatCannotBeReadIsALocalReadFailure() {
        let broken = InMemoryCaseStore { throw CocoaError(.fileReadNoSuchFile) }
        XCTAssertThrowsError(try broken.listCases()) { XCTAssertTrue($0 is LocalReadError) }
    }

    func testARehearsedReadFailureHappensOnce() throws {
        let failures = RehearsedFailures()
        failures.nextRead = true
        let rehearsed = RehearsedCaseStore(store, failures: failures)
        XCTAssertThrowsError(try rehearsed.listCases()) { XCTAssertTrue($0 is LocalReadError) }
        XCTAssertFalse(failures.nextRead)
        XCTAssertEqual(try rehearsed.listCases().count, 5)
    }

    func testARehearsedSaveFailureHappensOnceAndKeepsTheOldNote() throws {
        let failures = RehearsedFailures()
        let rehearsed = RehearsedCaseStore(store, failures: failures)
        _ = try rehearsed.listCases()
        try rehearsed.saveNote("First", for: "DEMO-A")
        failures.nextSave = true

        XCTAssertThrowsError(try rehearsed.saveNote("Second", for: "DEMO-A")) { XCTAssertTrue($0 is LocalSaveError) }
        XCTAssertEqual(try rehearsed.openCase("DEMO-A").note, "First")
        try rehearsed.saveNote("Second", for: "DEMO-A")
        XCTAssertEqual(try rehearsed.openCase("DEMO-A").note, "Second")
    }
}
