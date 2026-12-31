import XCTest

/// Rotation, screen readers and language.
@MainActor
final class ConditionsTests: DemoUITestCase {

    private func turn(_ orientation: UIDeviceOrientation) {
        XCUIDevice.shared.orientation = orientation
        let sideways = orientation.isLandscape
        let turned = expectation(for: NSPredicate { [app] _, _ in
            guard let frame = app?.windows.firstMatch.frame else { return false }
            return (frame.width > frame.height) == sideways
        }, evaluatedWith: nil)
        wait(for: [turned], timeout: 10)
    }

    func test13_rotationKeepsAnUnfinishedMark() {
        tap("role.inspector")
        openCase("DEMO-A")
        mark(from: "1.2", to: "3.3")
        turn(.landscapeLeft)
        XCTAssertTrue(app.navigationBars["DEMO-A"].exists)
        assertLabel("mark.status", "Rows 1–3, columns 2–3")
        reveal("mark.status")
        photo("13-marking-turned")
        turn(.portrait)
        assertLabel("mark.status", "Rows 1–3, columns 2–3")
        tap("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))
    }

    func test13_rotationKeepsAnUnsavedNoteAndTheSearch() {
        confirmPreviewOfDemoA()
        tap("role.reviewer")
        search("DEMO-A")
        openCase("DEMO-A")
        write("Written before turning")
        turn(.landscapeLeft)
        assertNote("Written before turning")
        assertLabel("note.status", "Not saved yet")
        photo("13-reviewer-turned")
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        turn(.portrait)
        assertNote("Written before turning")
        goBack()
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        assertCases(["DEMO-A"])
        XCTAssertEqual(element("search.field").value as? String, "DEMO-A")
    }

    func test13_rotationKeepsAnOpenQuestion() {
        tap("role.reviewer")
        openCase("DEMO-A")
        write("Still here")
        goBack()
        XCTAssertTrue(app.alerts["Discard this note?"].waitForExistence(timeout: 5))
        turn(.landscapeLeft)
        XCTAssertTrue(app.alerts["Discard this note?"].exists)
        turn(.portrait)
        answer("Keep editing")
        assertNote("Still here")
    }

    /// Apple's own check for contrast, touch size, descriptions, clipped text and text that does not grow.
    /// "Element detection" is left out: it reads the letter printed on the drawn parcel, which is part of a
    /// picture that already has a description. Also left out is what lies behind the navigation bar or the
    /// keyboard, because nobody can read it there, and the keyboard itself, which belongs to iOS.
    func test16_applesAccessibilityAuditFindsNothing() throws {
        guard #available(iOS 17.0, *) else { throw XCTSkip("Apple's check begins with iOS 17") }
        var problems: [String] = []
        var seenOnce: [String] = []
        try visitEveryPage { page in
            let first = try complaints()
            if first.isEmpty { return }
            // A page that was still moving can look faded. Whatever is really wrong is there again.
            let again = try complaints()
            for (what, place) in first.sorted(by: { $0.key < $1.key }) {
                if again.keys.contains(what) {
                    problems.append("\(page): \(what) \(place)")
                    photo("failure-audit-\(page)")
                    tree("failure-audit-\(page)")
                } else {
                    seenOnce.append("\(page): \(what) \(place)")
                    photo("16-seen-once-\(page)")
                }
            }
        }
        // Not forgotten: the report names them
        if !seenOnce.isEmpty { keep(seenOnce.joined(separator: "\n"), as: "16-seen-once") }
        XCTAssertEqual(problems, [])
    }

    /// What Apple's check says about this page, and where.
    @available(iOS 17.0, *)
    private func complaints() throws -> [String: CGRect] {
        waitUntilNothingMoves()
        let page = snapshot()
        let covers = [page.bar, page.keyboard].compactMap { $0 }
        var found: [String: CGRect] = [:]
        try audit([.contrast, .hitRegion, .sufficientElementDescription, .dynamicType, .textClipped, .trait]) { issue in
            guard let element = issue.element else { return false }
            let frame = element.frame
            if covers.contains(where: { $0.intersects(frame) }) { return true }
            found["\(issue.compactDescription) '\(element.identifier)' '\(element.label)'"] = frame
            return true
        }
        return found
    }

    func test16_everyCellIsAButtonWithAPlaceInItsName() {
        tap("role.inspector")
        openCase("DEMO-A")
        for row in 1...3 {
            for column in 1...4 {
                let cell = app.buttons["cell.\(row).\(column)"]
                XCTAssertEqual(cell.label, "Row \(row), column \(column)")
            }
        }
        tap("cell.1.1")
        assertLabel("mark.status", "Rows 1–1, columns 1–1")
        XCTAssertTrue(app.buttons["cell.1.1"].isSelected)
    }

    func test17_chineseIsAChoiceAndIsRemembered() {
        tap("language.zh")
        assertText("选择角色")
        XCTAssertTrue(element("language.zh").isSelected)
        assertLabel("demo.label", "演示")
        photo("17-start-chinese")

        app.terminate()
        app.launch()
        assertText("选择角色")
        confirmPreviewOfDemoA()
        tap("role.reviewer")
        assertLabel("case.DEMO-A", "DEMO-A, 轻了 180 克, 预览已确认")
        photo("17-cases-chinese")
        openCase("DEMO-A")
        assertLabel("weight.sent", "寄出, 840 克")
        assertLabel("weight.returned", "退回, 660 克")
        assertLabel("weight.result", "轻了 180 克")
        photo("17-reviewer-chinese")
        write("1")
        goBack()
        XCTAssertTrue(app.alerts["放弃这条备注？"].waitForExistence(timeout: 5))
        answer("放弃")
        toStart()

        tap("language.en")
        assertText("Choose a role")
        XCTAssertTrue(element("language.en").isSelected)
        assertLabel("demo.label", "DEMO")
    }

    func test17_noTextIsLeftInEnglishOnAChinesePage() {
        tap("language.zh")
        assertText("选择角色")
        let same = "Inspection Demo|English|DEMO-[A-E]|ZZZ|Corner looks folded"
        var problems: [String] = []
        visitEveryPage { page in
            for text in textsOnPage() where text.range(of: "\\p{Han}", options: .regularExpression) == nil {
                if text.range(of: "^(\(same))?$", options: .regularExpression) == nil {
                    problems.append("\(page): \(text)")
                }
            }
        }
        XCTAssertEqual(problems, [])
        tap("language.en")
        assertText("Choose a role")
    }

    /// One start out of many could stay empty.
    func test18_everyColdLaunchShowsTheFirstPage() {
        for number in 1...25 {
            app.terminate()
            app.launch()
            XCTAssertTrue(element("role.inspector").waitForExistence(timeout: 30), "Start \(number) stayed empty")
        }
    }

    func test18_aColdLaunchForgetsNotesAndMarks() {
        confirmPreviewOfDemoA()
        tap("role.reviewer")
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less, Preview confirmed")
        app.terminate()
        app.launch()
        assertText("Choose a role")
        tap("role.reviewer")
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
    }
}
