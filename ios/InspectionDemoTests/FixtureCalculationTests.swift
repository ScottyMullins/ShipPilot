import XCTest
@testable import InspectionDemo

/// Checks every calculation against the expected results that came with the brief.
final class FixtureCalculationTests: XCTestCase {

    private func bundledFixtures() throws -> Data {
        try Data(contentsOf: XCTUnwrap(Bundle.main.url(forResource: "fixtures", withExtension: "json")))
    }

    func testAllFiveCasesGiveTheExpectedDirectionAndDifference() throws {
        let data = try bundledFixtures()
        let file = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let expected = try XCTUnwrap(file["cases"] as? [[String: Any]])
        let decoded = try FixtureDecoder.decode(data)
        XCTAssertEqual(expected.count, 5)
        XCTAssertEqual(decoded.count, 5)

        for (row, parcel) in zip(expected, decoded) {
            XCTAssertEqual(row["reference"] as? String, parcel.reference)
            let direction: String
            let grams: Int?
            switch parcel.comparison {
            case .missing: (direction, grams) = ("missing", nil)
            case .equal: (direction, grams) = ("equal", 0)
            case .less(let difference): (direction, grams) = ("less", difference)
            case .more(let difference): (direction, grams) = ("more", difference)
            }
            XCTAssertEqual(row["expected"] as? String, direction, parcel.reference)
            XCTAssertEqual(row["difference"] as? Int, grams, parcel.reference)
        }
    }

    func testLessWeightCameBack() {
        XCTAssertEqual(compareWeights(sent: 840, returned: 660), .less(grams: 180))
    }

    func testSameWeightCameBack() {
        XCTAssertEqual(compareWeights(sent: 375, returned: 375), .equal)
    }

    func testReturnedWeightWasNotMeasured() {
        XCTAssertEqual(compareWeights(sent: 710, returned: nil), .missing)
    }

    func testMoreWeightCameBack() {
        XCTAssertEqual(compareWeights(sent: 420, returned: 485), .more(grams: 65))
    }

    func testReturnedWeightIsReallyZero() {
        XCTAssertEqual(compareWeights(sent: 260, returned: 0), .less(grams: 260))
    }

    func testZeroIsNeverTreatedAsMissing() {
        XCTAssertEqual(compareWeights(sent: 0, returned: 0), .equal)
        XCTAssertEqual(compareWeights(sent: 0, returned: 5), .more(grams: 5))
        XCTAssertEqual(compareWeights(sent: 0, returned: nil), .missing)
    }

    func testAMissingSentWeightIsMissingToo() {
        XCTAssertEqual(compareWeights(sent: nil, returned: 485), .missing)
        XCTAssertEqual(compareWeights(sent: nil, returned: nil), .missing)
    }
}
