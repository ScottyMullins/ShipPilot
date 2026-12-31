import XCTest
@testable import InspectionDemo

final class PortionTests: XCTestCase {

    func testFindsTheCellUnderAPoint() {
        XCTAssertEqual(Cell.at(x: 0, y: 0), Cell(column: 0, row: 0))
        XCTAssertEqual(Cell.at(x: 0.3, y: 0.5), Cell(column: 1, row: 1))
        XCTAssertEqual(Cell.at(x: 0.99, y: 0.99), Cell(column: 3, row: 2))
    }

    func testAPointOutsideCountsAsTheNearestCell() {
        XCTAssertEqual(Cell.at(x: -0.4, y: -2), Cell(column: 0, row: 0))
        XCTAssertEqual(Cell.at(x: 1, y: 1), Cell(column: 3, row: 2))
        XCTAssertEqual(Cell.at(x: 7, y: -1), Cell(column: 3, row: 0))
        XCTAssertEqual(Cell.at(x: .nan, y: .infinity), Cell(column: 0, row: 2))
    }

    func testDraggingInAnyDirectionGivesTheSamePart() {
        let expected = Portion(left: 1, top: 0, right: 3, bottom: 2)
        XCTAssertEqual(Portion.between(Cell(column: 1, row: 0), Cell(column: 3, row: 2)), expected)
        XCTAssertEqual(Portion.between(Cell(column: 3, row: 2), Cell(column: 1, row: 0)), expected)
        XCTAssertEqual(Portion.between(Cell(column: 3, row: 0), Cell(column: 1, row: 2)), expected)
        XCTAssertEqual(expected.columns, 3)
        XCTAssertEqual(expected.rows, 3)
    }

    func testKnowsWhichCellsBelongToIt() {
        let part = Portion(left: 1, top: 0, right: 2, bottom: 1)
        XCTAssertTrue(part.contains(Cell(column: 1, row: 0)))
        XCTAssertTrue(part.contains(Cell(column: 2, row: 1)))
        XCTAssertFalse(part.contains(Cell(column: 0, row: 0)))
        XCTAssertFalse(part.contains(Cell(column: 2, row: 2)))
    }
}
