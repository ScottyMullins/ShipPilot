import XCTest
@testable import InspectionDemo

final class FixtureDecoderTests: XCTestCase {

    private func file(
        schema: String = "1",
        synthetic: String = "true",
        unit: String = "\"g\"",
        cases: String = #"{"reference": "X", "sent": 1, "returned": 2}"#
    ) -> String {
        #"{"schema": \#(schema), "synthetic": \#(synthetic), "weightUnit": \#(unit), "cases": [\#(cases)]}"#
    }

    private func decode(_ text: String) throws -> [ParcelCase] {
        try FixtureDecoder.decode(Data(text.utf8))
    }

    private func assertRefuses(_ text: String, line: UInt = #line) {
        XCTAssertThrowsError(try decode(text), text, line: line) { XCTAssertTrue($0 is LocalReadError, line: line) }
    }

    func testReadsACase() throws {
        XCTAssertEqual(try decode(file()), [ParcelCase(reference: "X", sentGrams: 1, returnedGrams: 2)])
    }

    func testKeepsNullAndZeroApart() throws {
        let cases = #"{"reference": "N", "sent": 1, "returned": null}, {"reference": "Z", "sent": 1, "returned": 0}"#
        XCTAssertEqual(try decode(file(cases: cases)), [
            ParcelCase(reference: "N", sentGrams: 1, returnedGrams: nil),
            ParcelCase(reference: "Z", sentGrams: 1, returnedGrams: 0),
        ])
    }

    func testRefusesABrokenFile() {
        assertRefuses("")
        assertRefuses("not json")
        assertRefuses("{}")
        assertRefuses(file(cases: ""))
    }

    func testRefusesAnotherSchemaUnitOrRealData() {
        assertRefuses(file(schema: "2"))
        assertRefuses(file(unit: "\"kg\""))
        assertRefuses(file(synthetic: "false"))
    }

    func testRefusesWeightsThatAreNotWholeGrams() {
        assertRefuses(file(cases: #"{"reference": "X", "sent": -1, "returned": 2}"#))
        assertRefuses(file(cases: #"{"reference": "X", "sent": 1.5, "returned": 2}"#))
        assertRefuses(file(cases: #"{"reference": "X", "sent": "1", "returned": 2}"#))
    }

    func testRefusesACaseWithAMissingFieldInsteadOfGuessing() {
        assertRefuses(file(cases: #"{"reference": "X", "sent": 1}"#))
        assertRefuses(file(cases: #"{"sent": 1, "returned": 2}"#))
        assertRefuses(file(cases: #"{"reference": " ", "sent": 1, "returned": 2}"#))
    }

    func testRefusesTheSameReferenceTwice() {
        let same = #"{"reference": "X", "sent": 1, "returned": 2}"#
        assertRefuses(file(cases: "\(same), \(same)"))
    }
}
