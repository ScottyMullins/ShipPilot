import XCTest

/// The walkthrough of the brief, in its order. The numbers are used in the test report for both platforms.
@MainActor
final class WalkthroughTests: DemoUITestCase {

    // MARK: 1. Demo label and roles

    func test01_theFirstPageIsInEnglishAndShowsTheDemoLabelAndBothRoles() {
        assertLabel("demo.label", "DEMO")
        XCTAssertTrue(element("demo.label").isHittable)
        assertText("Inspection Demo")
        assertText("Choose a role")
        assertLabel("role.inspector", "Inspector, Mark part of a parcel")
        assertLabel("role.reviewer", "Reviewer, Compare and add a note")
        XCTAssertTrue(element("language.en").isSelected)
        XCTAssertFalse(element("language.zh").isSelected)
        photo("01-start")
    }

    func test02_eachRoleOpensTheCasesWithoutAPassword() {
        for (id, name) in [("role.inspector", "Inspector"), ("role.reviewer", "Reviewer")] {
            tap(id)
            XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
            assertLabel("role.current", name)
            assertLabel("demo.label", "DEMO")
            XCTAssertEqual(app.secureTextFields.count, 0)
            assertCases(all)
            goBack()
            assertText("Choose a role")
        }
    }

    // MARK: 2. Search

    func test03_aCaseIsFoundByItsReference() {
        tap("role.inspector")
        photo("03-cases")
        search("demo-d")
        assertCases(["DEMO-D"])
        openCase("DEMO-D")
        goBack()
        XCTAssertTrue(element("case.DEMO-D").waitForExistence(timeout: 5))
        assertCases(["DEMO-D"])
    }

    func test03_aSearchWithoutAResultSaysSoAndCanBeCleared() {
        tap("role.inspector")
        search("ZZZ")
        assertLabel("search.empty", "No case matches “ZZZ”")
        assertCases([])
        photo("03-empty-search")
        tap("search.empty.clear")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        assertNowhere("search.empty")
        assertCases(all)

        search("b")
        XCTAssertTrue(element("case.DEMO-A").waitForNonExistence(timeout: 5))
        assertCases(["DEMO-B"])
        tap("search.clear")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        assertCases(all)
        assertNowhere("search.clear")
    }

    // MARK: 3. Weights

    func test04_everyCaseShowsItsWeightsAndDifferenceWithoutBlame() {
        let why = "Weight alone does not show why."
        let expected: [(String, [String], [String])] = [
            ("DEMO-A", ["Sent, 840 g", "Returned, 660 g", "180 g less"], ["Returned is lighter than sent.", why]),
            ("DEMO-B", ["Sent, 375 g", "Returned, 375 g", "Same weight"], ["Returned and sent match."]),
            ("DEMO-C", ["Sent, 710 g", "Returned, No reading", "Cannot compare"], ["A weight was not measured."]),
            ("DEMO-D", ["Sent, 420 g", "Returned, 485 g", "65 g more"], ["Returned is heavier than sent.", why]),
            ("DEMO-E", ["Sent, 260 g", "Returned, 0 g", "260 g less"],
             ["The scale read 0 g. That is a real reading.", why]),
        ]
        let blame = ["fault", "blame", "guilt", "damage", "stolen", "theft", "lost", "fraud", "cheat", "wrong", "suspic"]

        tap("role.inspector")
        for (reference, weights, details) in expected {
            openCase(reference)
            assertLabel("weight.sent", weights[0])
            assertLabel("weight.returned", weights[1])
            assertLabel("weight.result", weights[2])
            let shown = app.staticTexts.matching(identifier: "weight.detail").allElementsBoundByIndex.map(\.label)
            XCTAssertEqual(shown, details, reference)
            for text in textsOnPage() {
                XCTAssertFalse(blame.contains { text.lowercased().contains($0) }, text)
            }
            photo("04-weight-\(reference)")
            goBack()
        }
    }

    // MARK: 4. Marking a part

    func test05_aDragMarksAPartAndCancelRemovesIt() {
        tap("role.inspector")
        openCase("DEMO-A")
        assertNowhere("mark.cancel")
        assertNowhere("mark.confirm")
        reveal("cell.2.2")
        let before = element("cell.1.1").frame

        mark(from: "1.2", to: "3.3")
        XCTAssertEqual(element("cell.1.1").frame, before, "the page must not scroll")
        assertLabel("mark.status", "Rows 1–3, columns 2–3")
        XCTAssertEqual(markedCells(), ["1.2", "1.3", "2.2", "2.3", "3.2", "3.3"])
        photo("05-marking")

        tap("mark.cancel")
        assertLabel("mark.status", "Drag or tap to mark a part")
        XCTAssertEqual(markedCells(), [])
        assertNowhere("picture.preview")
        goBack()
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
    }

    func test05_theMarkedPartStaysClearAndTheRestFades() throws {
        tap("role.inspector")
        openCase("DEMO-A")
        reveal("cell.2.2")
        // Two plain spots of the drawing: the front of the parcel and its side
        let front = try brightness(of: "cell.2.2", x: 0.4, y: 0.7)
        let side = try brightness(of: "cell.2.4", x: 0.12, y: 0.5)

        mark(from: "2.2", to: "3.3")
        assertLabel("mark.status", "Rows 2–3, columns 2–3")
        XCTAssertEqual(try brightness(of: "cell.2.2", x: 0.4, y: 0.7), front, accuracy: 0.02)
        XCTAssertGreaterThan(try brightness(of: "cell.2.4", x: 0.12, y: 0.5), side + 0.15, "the rest should fade")
    }

    func test05_cancelKeepsAnEarlierPreview() {
        tap("role.inspector")
        openCase("DEMO-A")
        tap("cell.2.2")
        assertLabel("mark.status", "Rows 2–2, columns 2–2")
        tap("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))

        tap("cell.1.4")
        XCTAssertEqual(markedCells(), ["1.4"])
        tap("mark.cancel")
        XCTAssertTrue(element("picture.preview").exists)
        XCTAssertEqual(markedCells(), ["2.2"])
    }

    func test06_aConfirmedPreviewIsThereAfterReopeningAndCanBeReset() {
        tap("role.inspector")
        openCase("DEMO-A")
        mark(from: "2.2", to: "3.3")
        tap("mark.confirm")
        assertLabel("picture.preview", "Enlarged part of parcel DEMO-A")
        assertNowhere("mark.confirm")
        reveal("mark.reset")
        photo("06-preview")

        goBack()
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less, Preview confirmed")
        assertLabel("case.DEMO-B", "DEMO-B, Same weight")
        openCase("DEMO-A")
        XCTAssertTrue(element("picture.preview").exists)
        XCTAssertEqual(markedCells(), ["2.2", "2.3", "3.2", "3.3"])

        tap("mark.reset")
        XCTAssertTrue(element("picture.preview").waitForNonExistence(timeout: 5))
        XCTAssertEqual(markedCells(), [])
        goBack()
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
    }

    func test06_thePageStillScrollsOutsideThePicture() {
        tap("role.inspector")
        openCase("DEMO-A")
        let line = element("weight.sent")
        let before = line.frame.minY
        let start = line.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        start.press(forDuration: 0.02, thenDragTo: start.withOffset(CGVector(dx: 0, dy: -120)))
        XCTAssertLessThan(line.frame.minY, before, "the page should have moved up")
        assertLabel("mark.status", "Drag or tap to mark a part")
    }

    // MARK: 5. Reviewer

    func test07_theReviewerSeesBothPicturesAndCannotChangeTheMark() {
        confirmPreviewOfDemoA()
        tap("role.reviewer")
        openCase("DEMO-A")
        assertLabel("picture.original", "Drawing of parcel DEMO-A with a marked part")
        assertLabel("picture.preview", "Enlarged part of parcel DEMO-A")
        reveal("picture.original")
        photo("07-reviewer")
        for id in ["cell.1.1", "mark.status", "mark.cancel", "mark.confirm", "mark.reset"] { assertNowhere(id) }

        // Touching the pictures does nothing. The finger goes left: on iOS 26 a swipe to the right leads one page back.
        let picture = element("picture.original")
        picture.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.1))
            .press(forDuration: 0.05, thenDragTo: picture.coordinate(withNormalizedOffset: CGVector(dx: 0.1, dy: 0.2)))
        picture.tap()
        element("picture.preview").tap()

        toStart()
        tap("role.inspector")
        openCase("DEMO-A")
        XCTAssertEqual(markedCells(), ["2.2", "2.3", "3.2", "3.3"])
    }

    func test07_withoutAPreviewTheReviewerIsToldSo() {
        tap("role.reviewer")
        openCase("DEMO-B")
        assertLabel("picture.original", "Drawing of parcel DEMO-B")
        assertLabel("preview.none", "No preview yet")
        assertNowhere("picture.preview")
    }

    func test08_aSavedNoteIsShownWhenTheCaseIsOpenedAgain() {
        tap("role.reviewer")
        openCase("DEMO-B")
        XCTAssertFalse(element("note.save").isEnabled)
        write("Tape looks loose")
        assertLabel("note.status", "Not saved yet")
        XCTAssertTrue(element("note.save").isEnabled)
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        XCTAssertFalse(element("note.save").isEnabled)
        photo("08-note-saved")

        goBack()
        assertLabel("case.DEMO-B", "DEMO-B, Same weight, Note saved")
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
        openCase("DEMO-B")
        assertNote("Tape looks loose")
        goBack()
        openCase("DEMO-C")
        assertNote("")
    }

    func test08_theNoteAndItsButtonStayInViewAboveTheKeyboard() throws {
        tap("role.reviewer")
        openCase("DEMO-B")
        write("Tape looks loose")
        waitUntilNothingMoves()
        photo("08-writing")
        let page = snapshot()
        let keyboard = try XCTUnwrap(page.keyboard, "This test needs the keyboard on the screen")
        let field = try XCTUnwrap(page.named["note.field"]?.frame)
        let button = try XCTUnwrap(page.named["note.save"]?.frame)
        XCTAssertLessThanOrEqual(field.maxY, keyboard.minY, "the keyboard covers the note")
        XCTAssertGreaterThanOrEqual(button.minY, page.bar?.maxY ?? 0, "the button left the screen")
        XCTAssertLessThanOrEqual(button.maxY, keyboard.minY, "the keyboard covers the button")
    }

    // MARK: 6. Unsaved notes, failures and reset

    func test09_leavingAnUnsavedNoteAsksFirst() {
        tap("role.reviewer")
        openCase("DEMO-A")
        write("Half a thought")

        goBack()
        XCTAssertTrue(app.alerts["Discard this note?"].waitForExistence(timeout: 5))
        photo("09-discard-question")
        answer("Keep editing")
        assertNote("Half a thought")

        // Swiping back is not a way around the question
        let edge = app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0.4))
        edge.press(forDuration: 0.05, thenDragTo: edge.withOffset(CGVector(dx: 260, dy: 0)))
        XCTAssertTrue(app.navigationBars["DEMO-A"].exists)
        assertNote("Half a thought")

        goBack()
        answer("Discard")
        XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
        openCase("DEMO-A")
        assertNote("")
    }

    /// Since iOS 26 a swipe to the right leads back from anywhere on a page, not only from its edge.
    func test09_swipingInTheMiddleOfThePageDoesNotLoseANoteEither() throws {
        guard #available(iOS 26.0, *) else { throw XCTSkip("Only iOS 26 leads back from the middle of a page") }
        func swipeRightOverThePictures(_ speed: CGFloat) {
            reveal("picture.original")
            waitUntilNothingMoves()
            let start = element("picture.original").coordinate(withNormalizedOffset: CGVector(dx: 0.15, dy: 0.5))
            start.press(
                forDuration: 0.02,
                thenDragTo: start.withOffset(CGVector(dx: 300, dy: 0)),
                withVelocity: XCUIGestureVelocity(speed),
                thenHoldForDuration: 0
            )
        }
        tap("role.reviewer")
        openCase("DEMO-A")
        // Without a note one of these swipes has to lead back. Otherwise the rest of this test proves nothing.
        let speeds: [CGFloat] = [750, 1_500, 3_000, 400, 200]
        let speed = speeds.first { speed in
            swipeRightOverThePictures(speed)
            return app.navigationBars["Cases"].waitForExistence(timeout: 3)
        }
        let leadsBack = try XCTUnwrap(speed, "No swipe led back, so nothing can be said about one with a note")

        openCase("DEMO-A")
        write("Half a thought")
        for speed in [leadsBack, 750, 1_500] {
            swipeRightOverThePictures(speed)
            // Asking first is as good as staying on the page
            if app.alerts["Discard this note?"].waitForExistence(timeout: 3) { answer("Keep editing") }
            XCTAssertTrue(app.navigationBars["DEMO-A"].exists, "The page is gone after a swipe with \(speed) points a second")
            assertNote("Half a thought")
        }
        photo("09-swiped-in-the-middle")

        goBack()
        answer("Discard")
        XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
    }

    func test10_aFailedSaveKeepsTheNoteAndTryingAgainWorks() {
        flip("tools.failSave")
        XCTAssertTrue(isOn("tools.failSave"))
        tap("role.reviewer")
        openCase("DEMO-A")
        write("Keep these words")
        tap("note.save")
        assertLabel("save.failed", "Not saved. Your input is still here.")
        assertNote("Keep these words")
        photo("10-save-failed")

        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        assertNowhere("save.failed")
        toStart()
        XCTAssertFalse(isOn("tools.failSave"))
    }

    func test10_aFailedConfirmKeepsTheMarkAndTryingAgainWorks() {
        flip("tools.failSave")
        tap("role.inspector")
        openCase("DEMO-A")
        mark(from: "1.1", to: "2.2")
        tap("mark.confirm")
        XCTAssertTrue(element("save.failed").waitForExistence(timeout: 5))
        assertLabel("mark.status", "Rows 1–2, columns 1–2")
        assertNowhere("picture.preview")

        tap("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))
        assertNowhere("save.failed")
    }

    func test11_aFailedReadKeepsTheSearchAndTryingAgainWorks() {
        flip("tools.failRead")
        XCTAssertTrue(isOn("tools.failRead"))
        tap("role.inspector")
        assertLabel("read.failed", "The cases could not be read")
        assertCases([])
        search("DEMO-B")
        photo("11-read-failed")

        tap("read.retry")
        XCTAssertTrue(element("case.DEMO-B").waitForExistence(timeout: 5))
        assertNowhere("read.failed")
        assertCases(["DEMO-B"])
        XCTAssertEqual(element("search.field").value as? String, "DEMO-B")
        goBack()
        XCTAssertTrue(element("role.inspector").waitForExistence(timeout: 5))
        XCTAssertFalse(isOn("tools.failRead"))
    }

    func test12_resetAsksFirstAndRestoresTheBundledCases() {
        confirmPreviewOfDemoA()
        tap("role.reviewer")
        openCase("DEMO-A")
        write("To be removed")
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        toStart()

        tap("tools.reset")
        XCTAssertTrue(app.alerts["Reset the demo?"].waitForExistence(timeout: 5))
        photo("12-reset-question")
        answer("Cancel")
        tap("role.reviewer")
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less, Preview confirmed, Note saved")
        goBack()

        tap("tools.reset")
        answer("Reset")
        assertLabel("reset.done", "Bundled cases restored")
        tap("role.reviewer")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        assertCases(all)
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
        openCase("DEMO-A")
        assertNote("")
        XCTAssertTrue(element("preview.none").exists)
    }

    func test12_swipingFromTheEdgeLeadsOnePageBack() {
        tap("role.inspector")
        openCase("DEMO-A")
        let edge = app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0.3))
        edge.press(forDuration: 0.05, thenDragTo: edge.withOffset(CGVector(dx: 300, dy: 0)))
        XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
        assertCases(all)
    }
}
