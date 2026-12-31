import XCTest
@testable import InspectionDemo

/// Walks through the brief without a screen.
@MainActor
final class DemoModelTests: XCTestCase {

    private let failures = RehearsedFailures()
    private lazy var model = DemoModel(store: InMemoryCaseStore(), failures: failures)
    private var state: DemoState { model.state }
    private let middle = Portion(left: 1, top: 1, right: 2, bottom: 2)

    private func open(as role: DemoRole, _ reference: String = "DEMO-A") {
        model.choose(role)
        model.openCase(reference)
        XCTAssertEqual(state.screen, .oneCase)
    }

    private func markAndConfirm() {
        model.startMark(Cell(column: 1, row: 1))
        model.extendMark(Cell(column: 2, row: 2))
        model.confirmMark()
    }

    private func toStart() {
        while state.screen != .start { model.back() }
    }

    func testStartsWithoutARole() {
        XCTAssertEqual(state, DemoState())
        XCTAssertNil(state.role)
    }

    func testChoosingARoleShowsAllCases() {
        for role in DemoRole.allCases {
            model.choose(role)
            XCTAssertEqual(state.role, role)
            XCTAssertEqual(state.screen, .cases)
            XCTAssertEqual(state.visibleCases.count, 5)
            model.back()
            XCTAssertEqual(state.screen, .start)
            XCTAssertNil(state.role)
        }
    }

    func testSearchingFindsNothingUntilItIsCleared() {
        model.choose(.inspector)
        model.search("DEMO-D")
        XCTAssertEqual(state.visibleCases.map(\.id), ["DEMO-D"])
        model.search("nothing like this")
        XCTAssertTrue(state.visibleCases.isEmpty)
        model.clearSearch()
        XCTAssertEqual(state.visibleCases.count, 5)
    }

    func testTheSearchIsStillThereAfterLookingAtACase() {
        model.choose(.inspector)
        model.search("D")
        model.openCase("DEMO-D")
        model.back()
        XCTAssertEqual(state.query, "D")
    }

    func testCancellingAMarkLeavesNothingBehind() {
        open(as: .inspector)
        model.startMark(Cell(column: 0, row: 0))
        model.extendMark(Cell(column: 1, row: 2))
        XCTAssertEqual(state.open?.mark?.portion, Portion(left: 0, top: 0, right: 1, bottom: 2))
        model.cancelMark()
        XCTAssertNil(state.open?.mark)
        XCTAssertNil(state.open?.record.portion)
    }

    func testCancellingANewMarkKeepsTheConfirmedPreview() {
        open(as: .inspector)
        markAndConfirm()
        model.startMark(Cell(column: 3, row: 0))
        model.cancelMark()
        XCTAssertEqual(state.open?.record.portion, middle)
    }

    func testAConfirmedPreviewIsThereAfterReopeningAndCanBeReset() {
        open(as: .inspector)
        markAndConfirm()
        XCTAssertNil(state.open?.mark)
        model.back()
        model.openCase("DEMO-A")
        XCTAssertEqual(state.open?.record.portion, middle)

        model.resetMark()
        XCTAssertNil(state.open?.record.portion)
        model.back()
        model.openCase("DEMO-A")
        XCTAssertNil(state.open?.record.portion)
    }

    func testTheReviewerSeesThePreviewButCannotChangeIt() {
        open(as: .inspector)
        markAndConfirm()
        toStart()
        open(as: .reviewer)
        let before = state

        model.startMark(Cell(column: 0, row: 0))
        model.extendMark(Cell(column: 3, row: 2))
        model.confirmMark()
        model.resetMark()
        model.cancelMark()

        XCTAssertEqual(state, before)
        XCTAssertEqual(state.open?.record.portion, middle)
    }

    func testTheInspectorCannotWriteNotes() {
        open(as: .inspector)
        let before = state
        model.editNote("Not mine to write")
        model.saveNote()
        XCTAssertEqual(state, before)
    }

    func testASavedNoteIsThereAfterReopening() {
        open(as: .reviewer)
        model.editNote("  Corner looks folded ")
        XCTAssertEqual(state.open?.noteChanged, true)
        model.saveNote()
        XCTAssertEqual(state.open?.noteChanged, false)
        model.back()
        XCTAssertEqual(state.screen, .cases)
        model.openCase("DEMO-A")
        XCTAssertEqual(state.open?.noteText, "Corner looks folded")
        model.back()
        model.openCase("DEMO-B")
        XCTAssertEqual(state.open?.noteText, "")
    }

    func testLeavingWithAnUnsavedNoteAsksFirst() {
        open(as: .reviewer)
        model.editNote("Half a thought")
        model.back()
        XCTAssertEqual(state.question, .discardNote)
        XCTAssertEqual(state.screen, .oneCase)

        model.stay()
        XCTAssertNil(state.question)
        XCTAssertEqual(state.open?.noteText, "Half a thought")

        model.back()
        model.discardNote()
        XCTAssertEqual(state.screen, .cases)
        model.openCase("DEMO-A")
        XCTAssertEqual(state.open?.noteText, "")
    }

    func testUndoingTheEditByHandNeedsNoQuestion() {
        open(as: .reviewer)
        model.editNote("x")
        model.editNote("")
        model.back()
        XCTAssertNil(state.question)
        XCTAssertEqual(state.screen, .cases)
    }

    func testAFailedSaveKeepsTheNoteAndTheNextTryWorks() {
        model.setFailsNextSave(true)
        XCTAssertTrue(state.failsNextSave)
        open(as: .reviewer)
        model.editNote("Keep me")
        model.saveNote()
        XCTAssertEqual(state.open?.saveFailed, true)
        XCTAssertEqual(state.open?.noteText, "Keep me")
        XCTAssertEqual(state.open?.noteChanged, true)
        XCTAssertFalse(state.failsNextSave)

        model.saveNote()
        XCTAssertEqual(state.open?.saveFailed, false)
        XCTAssertEqual(state.open?.record.note, "Keep me")
    }

    func testAFailedConfirmKeepsTheMarkAndTheNextTryWorks() {
        model.setFailsNextSave(true)
        open(as: .inspector)
        markAndConfirm()
        XCTAssertEqual(state.open?.saveFailed, true)
        XCTAssertEqual(state.open?.mark?.portion, middle)
        XCTAssertNil(state.open?.record.portion)

        model.confirmMark()
        XCTAssertEqual(state.open?.saveFailed, false)
        XCTAssertEqual(state.open?.record.portion, middle)
    }

    func testAFailedListKeepsTheSearchAndTheNextTryWorks() {
        model.setFailsNextRead(true)
        model.choose(.inspector)
        XCTAssertEqual(state.readFailure, .list)
        XCTAssertTrue(state.cases.isEmpty)
        model.search("DEMO-B")

        model.tryReadingAgain()
        XCTAssertNil(state.readFailure)
        XCTAssertEqual(state.query, "DEMO-B")
        XCTAssertEqual(state.visibleCases.map(\.id), ["DEMO-B"])
    }

    func testACaseThatDoesNotOpenKeepsTheSearchAndTheNextTryWorks() {
        model.choose(.reviewer)
        model.search("DEMO")
        failures.nextRead = true
        model.openCase("DEMO-C")
        XCTAssertEqual(state.screen, .cases)
        XCTAssertEqual(state.readFailure, .oneCase("DEMO-C"))
        XCTAssertEqual(state.query, "DEMO")
        XCTAssertEqual(state.visibleCases.count, 5)

        model.tryReadingAgain()
        XCTAssertEqual(state.screen, .oneCase)
        XCTAssertEqual(state.open?.record.id, "DEMO-C")
        XCTAssertNil(state.readFailure)
    }

    func testASecondFastTapChangesNothing() {
        model.choose(.inspector)
        model.choose(.reviewer)
        XCTAssertEqual(state.role, .inspector)
        model.openCase("DEMO-A")
        model.openCase("DEMO-B")
        XCTAssertEqual(state.open?.record.id, "DEMO-A")
    }

    func testANoteOfOnlySpacesIsNoNote() {
        open(as: .reviewer)
        model.editNote(" \n  ")
        XCTAssertEqual(state.open?.noteChanged, false)
        model.saveNote()
        XCTAssertEqual(state.open?.record.note, "")
        model.back()
        XCTAssertNil(state.question)
        XCTAssertEqual(state.screen, .cases)
    }

    func testALongNoteStaysButIsNotSavedUntilItIsShorter() {
        let longest = String(repeating: "📦", count: OpenCase.longestNote)
        open(as: .reviewer)
        model.editNote(longest + "x")
        XCTAssertEqual(state.open?.noteTooLong, true)
        model.saveNote()
        XCTAssertEqual(state.open?.noteText, longest + "x")
        XCTAssertEqual(state.open?.record.note, "")

        model.editNote("  \(longest)\n")
        XCTAssertEqual(state.open?.noteTooLong, false)
        model.saveNote()
        XCTAssertEqual(state.open?.record.note, longest)
    }

    func testASavedNoteCanBeRemovedAgain() {
        open(as: .reviewer)
        model.editNote("Note")
        model.saveNote()
        model.editNote("")
        XCTAssertEqual(state.open?.noteChanged, true)
        model.saveNote()
        model.back()
        XCTAssertEqual(state.cases.first?.note, "")
    }

    func testMarkingAgainstTheOrderOfReadingWorksToo() {
        open(as: .inspector)
        model.extendMark(Cell(column: 3, row: 2)) // VoiceOver can extend before anything was marked
        XCTAssertEqual(state.open?.mark?.portion, Portion(left: 3, top: 2, right: 3, bottom: 2))
        model.extendMark(Cell(column: 0, row: 0))
        XCTAssertEqual(state.open?.mark?.portion, .whole)
    }

    func testResetAsksFirstAndThenRestoresTheBundledCases() {
        open(as: .inspector)
        markAndConfirm()
        toStart()
        open(as: .reviewer)
        model.editNote("Note")
        model.saveNote()
        toStart()
        model.setFailsNextRead(true)

        model.askToReset()
        XCTAssertEqual(state.question, .resetDemo)
        model.stay()
        XCTAssertNil(state.question)
        XCTAssertTrue(state.failsNextRead)

        model.askToReset()
        model.resetDemo()
        var fresh = DemoState()
        fresh.resetDone = true
        XCTAssertEqual(state, fresh)
        open(as: .reviewer)
        XCTAssertNil(state.open?.record.portion)
        XCTAssertEqual(state.open?.record.note, "")
    }
}
