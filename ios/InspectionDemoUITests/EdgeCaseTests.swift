import XCTest

/// What people do although nobody planned it.
@MainActor
final class EdgeCaseTests: DemoUITestCase {

    // MARK: Notes

    func test19_aLongNoteStaysButHasToBeShortenedBeforeItIsSaved() {
        let longest = String(repeating: "0123456789", count: 50)
        tap("role.reviewer")
        openCase("DEMO-A")
        write(longest + "x")
        assertLabel("note.tooLong", "Too long: 501 of 500 characters")
        XCTAssertFalse(element("note.save").isEnabled)
        assertNote(longest + "x")
        waitUntilNothingMoves()
        let page = snapshot()
        if let field = page.named["note.field"]?.frame, let keyboard = page.keyboard {
            XCTAssertLessThanOrEqual(field.maxY, keyboard.minY, "the keyboard covers the last line")
        } else {
            XCTFail("This test needs the note and the keyboard on the screen")
        }
        photo("19-note-too-long")

        element("note.field").typeText(XCUIKeyboardKey.delete.rawValue)
        assertLabel("note.status", "Not saved yet")
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        goBack()
        openCase("DEMO-A")
        assertNote(longest)
    }

    func test19_emojiLineBreaksAndSignsAreKeptExactly() {
        let note = "📦 角上有折痕\nSecond line: 50% \\ <b> %@\n👩🏽‍🔧 ok"
        tap("role.reviewer")
        openCase("DEMO-B")
        write(note)
        assertNote(note)
        tap("note.save")
        photo("19-note-emoji")
        goBack()
        openCase("DEMO-B")
        assertNote(note)
    }

    func test19_aNoteOfOnlySpacesIsNoNote() {
        tap("role.reviewer")
        openCase("DEMO-C")
        write("   ")
        XCTAssertFalse(element("note.save").isEnabled)
        assertNowhere("note.status")
        goBack()
        XCTAssertTrue(element("search.field").waitForExistence(timeout: 5))
        assertLabel("case.DEMO-C", "DEMO-C, Cannot compare")
    }

    func test19_aSavedNoteCanBeRemovedAgain() {
        tap("role.reviewer")
        openCase("DEMO-A")
        write("Gone")
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        tap("note.field")
        element("note.field").typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8))
        assertNote("")
        assertLabel("note.status", "Not saved yet")
        tap("note.save")
        goBack()
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
        openCase("DEMO-A")
        assertNote("")
    }

    // MARK: Search

    func test19_theSearchTakesWhateverPeopleType() {
        tap("role.inspector")
        search("100% %@ %D \\")
        assertLabel("search.empty", "No case matches “100% %@ %D \\”")
        tap("search.clear")
        search(String(repeating: "X", count: 60))
        assertLabel("search.empty", "No case matches “\(String(repeating: "X", count: 40))…”")
        photo("19-long-search")
        tap("search.empty.clear")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        search("   ")
        assertCases(all)
    }

    // MARK: Fingers

    func test19_veryFastTapsOpenOnePageAndSaveOnce() {
        func tapThreeTimes(_ id: String) {
            XCTAssertTrue(element(id).waitForExistence(timeout: 5))
            reveal(id)
            element(id).tap(withNumberOfTaps: 3, numberOfTouches: 1)
        }
        tapThreeTimes("role.inspector")
        XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
        assertCases(all)
        tapThreeTimes("case.DEMO-B")
        XCTAssertTrue(app.navigationBars["DEMO-B"].waitForExistence(timeout: 5))
        assertLabel("mark.status", "Drag or tap to mark a part")
        mark(from: "2.2", to: "3.3")
        tapThreeTimes("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))
        toStart()

        tap("role.reviewer")
        openCase("DEMO-B")
        XCTAssertTrue(element("picture.preview").exists)
        write("Once")
        tapThreeTimes("note.save")
        assertLabel("note.status", "Saved until the app closes")
        assertNote("Once")
    }

    func test19_twoFingersLeaveAUsablePicture() {
        tap("role.inspector")
        openCase("DEMO-A")
        reveal("cell.2.2")
        app.pinch(withScale: 1.8, velocity: 1.5)
        XCTAssertTrue(app.navigationBars["DEMO-A"].exists)
        reveal("cell.2.2")
        mark(from: "1.1", to: "2.2")
        assertLabel("mark.status", "Rows 1–2, columns 1–2")
        tap("mark.cancel")
        assertLabel("mark.status", "Drag or tap to mark a part")
    }

    /// The finger leaves at full speed, so its last piece of the way arrives together with the end.
    func test19_aVeryQuickDragEndsWhereTheFingerLeaves() {
        tap("role.inspector")
        openCase("DEMO-A")
        for (from, to, rows) in [("1.1", "3.4", "Rows 1–3, columns 1–4"), ("3.3", "1.2", "Rows 1–3, columns 2–3")] {
            reveal("cell.2.2")
            element("cell.\(from)").coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).press(
                forDuration: 0.01,
                thenDragTo: element("cell.\(to)").coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)),
                withVelocity: XCUIGestureVelocity(4_000),
                thenHoldForDuration: 0
            )
            assertLabel("mark.status", rows)
            tap("mark.cancel")
        }
    }

    func test19_aDragThatLeavesThePictureStopsAtItsEdge() {
        tap("role.inspector")
        openCase("DEMO-A")
        reveal("cell.2.3")
        let window = app.windows.firstMatch.frame
        let cell = element("cell.2.3").frame
        let start = element("cell.2.3").coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        start.press(forDuration: 0.05, thenDragTo: start.withOffset(
            CGVector(dx: window.maxX - 4 - cell.midX, dy: cell.height * 1.9)
        ))
        assertLabel("mark.status", "Rows 2–3, columns 3–4")
    }

    func test19_aSidewaysDragOverThePictureMarksAndDoesNotGoBack() {
        tap("role.inspector")
        openCase("DEMO-A")
        mark(from: "2.1", to: "2.4")
        XCTAssertTrue(app.navigationBars["DEMO-A"].exists)
        assertLabel("mark.status", "Rows 2–2, columns 1–4")
    }

    func test19_partsOfEveryShapeKeepTheirProportions() {
        let shapes: [(String, String, String, String, CGFloat)] = [
            ("whole", "1.1", "3.4", "Rows 1–3, columns 1–4", 4 / 3),
            ("wide", "3.1", "3.4", "Rows 3–3, columns 1–4", 4),
            ("tall", "3.3", "1.3", "Rows 1–3, columns 3–3", 1 / 3),
        ]
        tap("role.inspector")
        openCase("DEMO-A")
        for (name, first, last, status, proportion) in shapes {
            mark(from: first, to: last)
            assertLabel("mark.status", status)
            tap("mark.confirm")
            XCTAssertTrue(element("mark.confirm").waitForNonExistence(timeout: 5))
            reveal("picture.preview")
            let frame = element("picture.preview").frame
            XCTAssertEqual(frame.width / frame.height, proportion, accuracy: proportion * 0.03, name)
            photo("19-preview-\(name)")
        }
    }

    // MARK: Leaving the app

    func test19_goingToTheHomeScreenAndBackKeepsUnsavedInput() {
        tap("role.reviewer")
        openCase("DEMO-D")
        write("Interrupted")
        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 10) || app.state == .runningBackgroundSuspended)
        app.activate()
        XCTAssertTrue(app.navigationBars["DEMO-D"].waitForExistence(timeout: 10))
        assertNote("Interrupted")
        assertLabel("note.status", "Not saved yet")
    }

    // MARK: Anything at all

    /// Taps, double taps and drags at places nobody chose. Always the same ones, so that a crash can be repeated.
    func test19_aHundredRandomActionsDoNotCrashTheApp() {
        var seed: UInt64 = 7
        func random(_ range: ClosedRange<Double>) -> Double {
            seed = seed &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
            return range.lowerBound + Double(seed >> 33) / Double(UInt32.max >> 1) * (range.upperBound - range.lowerBound)
        }
        for _ in 0..<100 {
            // Away from the edges, where iOS has gestures of its own
            let place = app.coordinate(withNormalizedOffset: CGVector(dx: random(0.05...0.95), dy: random(0.08...0.92)))
            switch random(0...10) {
            case ..<6: place.tap()
            case ..<7: place.doubleTap()
            default:
                let end = app.coordinate(withNormalizedOffset: CGVector(dx: random(0.1...0.9), dy: random(0.2...0.8)))
                place.press(forDuration: 0.03, thenDragTo: end, withVelocity: .fast, thenHoldForDuration: 0)
            }
            XCTAssertEqual(app.state, .runningForeground)
        }
        photo("19-after-random-actions")
        app.terminate()
        app.launch()
        if app.staticTexts["选择角色"].exists { tap("language.en") }
        assertText("Choose a role")
    }
}
