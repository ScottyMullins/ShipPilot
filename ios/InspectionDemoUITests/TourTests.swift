import XCTest

/// One tour through every function of the brief, repeated under conditions that change the layout.
@MainActor
class TourTestCase: DemoUITestCase {

    func tour() {
        assertLabel("demo.label", "DEMO")
        assertText("Choose a role")
        XCTAssertTrue(element("language.en").isSelected)
        photo("tour-start")

        flip("tools.failRead")
        tap("role.inspector")
        XCTAssertTrue(app.navigationBars["Cases"].waitForExistence(timeout: 5))
        XCTAssertTrue(element("read.failed").waitForExistence(timeout: 5))
        tap("read.retry")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        photo("tour-cases")
        for clear in ["search.clear", "search.empty.clear"] {
            search("ZZZ")
            assertLabel("search.empty", "No case matches “ZZZ”")
            tap(clear)
            XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        }
        for (reference, result) in zip(all, ["180 g less", "Same weight", "Cannot compare", "65 g more", "260 g less"]) {
            openCase(reference)
            assertLabel("weight.result", result)
            goBack()
        }

        openCase("DEMO-A")
        mark(from: "1.1", to: "1.2")
        assertLabel("mark.status", "Rows 1–1, columns 1–2")
        tap("mark.cancel")
        assertLabel("mark.status", "Drag or tap to mark a part")
        mark(from: "2.2", to: "3.3")
        assertLabel("mark.status", "Rows 2–3, columns 2–3")
        photo("tour-marking")
        tap("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))
        tap("mark.reset")
        XCTAssertTrue(element("picture.preview").waitForNonExistence(timeout: 5))
        mark(from: "2.2", to: "3.3")
        tap("mark.confirm")
        XCTAssertTrue(element("picture.preview").waitForExistence(timeout: 5))
        toStart()

        flip("tools.failSave")
        tap("role.reviewer")
        openCase("DEMO-A")
        assertLabel("picture.original", "Drawing of parcel DEMO-A with a marked part")
        reveal("picture.preview")
        photo("tour-reviewer")
        let (original, preview) = (element("picture.original").frame, element("picture.preview").frame)
        if preview.minX >= original.maxX {
            XCTAssertEqual(original.minY, preview.minY, accuracy: 1, "Side by side, both pictures begin at the same height")
        }
        write("Tape looks loose")
        goBack()
        XCTAssertTrue(app.alerts["Discard this note?"].waitForExistence(timeout: 5))
        photo("tour-question")
        answer("Keep editing")
        tap("note.save")
        assertLabel("save.failed", "Not saved. Your input is still here.")
        assertNote("Tape looks loose")
        tap("note.save")
        assertLabel("note.status", "Saved until the app closes")
        reveal("note.save")
        photo("tour-note")
        goBack()
        openCase("DEMO-A")
        assertNote("Tape looks loose")
        toStart()

        tap("tools.reset")
        answer("Reset")
        assertLabel("reset.done", "Bundled cases restored")
        tap("role.reviewer")
        assertLabel("case.DEMO-A", "DEMO-A, 180 g less")
    }
}

/// The largest text iOS offers.
final class LargeTextTourTests: TourTestCase {
    override var options: [String] {
        ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXXXL"]
    }

    func test14_everyFunctionWorksWithTheLargestText() {
        tour()
    }

    func test14_noTextIsCutOffWithTheLargestText() throws {
        var problems: [String] = []
        try visitEveryPage { page in
            waitUntilNothingMoves()
            problems += cutOffTexts().map { "\(page): \($0)" }
            // Apple's own check begins with iOS 17
            guard #available(iOS 17.0, *) else { return }
            try audit([.textClipped]) { issue in
                problems.append("\(page): \(issue.compactDescription) '\(issue.element?.label ?? "-")'")
                return true
            }
        }
        XCTAssertEqual(problems, [])
    }

    /// Every text of the page, also those that would have to be scrolled into view.
    private func cutOffTexts() -> [String] {
        guard let root = try? app.snapshot() else { return ["nothing to read"] }
        let buttons = ["mark.cancel", "mark.confirm", "mark.reset", "note.save", "read.retry", "search.empty.clear"]
        var found: [String] = []
        func look(at node: XCUIElementSnapshot, inPage: Bool, parent: XCUIElementSnapshot?) {
            let inPage = inPage || node.elementType == .scrollView
            var place = node.frame.size
            var isText = node.elementType == .staticText
                // The demo label has a frame of its own and never more than one line
                && node.identifier != "demo.label"
                && node.label.range(of: "\\p{Han}", options: .regularExpression) == nil
            // iOS 16 gives the words of a button with an icon the frame of the whole button
            let fillsButton = isText && parent?.elementType == .button
                && parent?.frame.insetBy(dx: 2, dy: 2).contains(node.frame.insetBy(dx: 4, dy: 4)) == true
                && node.frame.insetBy(dx: 2, dy: 2).contains(parent?.frame.insetBy(dx: 4, dy: 4) ?? .null) == true
            if fillsButton || (node.elementType == .button && buttons.contains(node.identifier)) {
                isText = true
                place = CGSize(width: place.width - 44, height: place.height - 20)
            }
            if inPage && isText && node.children.isEmpty && !LargestText.showsAll(of: node.label, in: place) {
                found.append("'\(node.label)' does not fit into \(place)")
            }
            node.children.forEach { look(at: $0, inPage: inPage, parent: node) }
        }
        look(at: root, inPage: false, parent: nil)
        return found
    }

    /// The sizes were recorded on iOS 16.4, when the pages really showed "Weight alone does not show…" and "Next read…".
    func test14_theCheckNoticesWordsThatWereCutOff() {
        let cut = CGSize(width: 236.7, height: 174.7)
        XCTAssertFalse(LargestText.showsAll(of: "Weight alone does not show why.", in: cut))
        XCTAssertFalse(LargestText.showsAll(of: "Next read fails", in: CGSize(width: 248, height: 63.3)))
        for (words, width, height) in [
            ("Returned is lighter than sent.", 245.3, 174.7), ("Rows 2–2, columns 2–3", 241.3, 174.7),
            ("No case matches “ZZZ”", 216.3, 187.3), ("180 g less", 260.7, 67.0), ("Weight", 168.3, 63.3),
            ("Returned", 206.3, 63.3), ("660 g", 144.3, 63.3), ("Inspector", 207.7, 58.7),
            ("Confirm preview", 202.3, 125.3), ("Clear search", 160.3, 125.3), ("Cancel", 165.7, 63.3),
            ("Next save fails", 232.3, 125.3), ("Reset demo", 282, 125.3),
        ] {
            XCTAssertTrue(LargestText.showsAll(of: words, in: CGSize(width: width, height: height)), words)
        }
        // A button that was squeezed until its two lines touched the border
        XCTAssertFalse(LargestText.showsAll(of: "Reset demo", in: CGSize(width: 282, height: 95.7)))
    }
}

/// A phone held sideways from the start.
final class SidewaysTourTests: TourTestCase {
    override var orientation: UIDeviceOrientation { .landscapeLeft }

    func test13_everyFunctionWorksOnAPhoneHeldSideways() {
        tour()
    }
}

/// A phone whose own language is Chinese. The app must still start in English.
final class ChinesePhoneTourTests: TourTestCase {
    override var options: [String] { ["-AppleLanguages", "(zh-Hans)", "-AppleLocale", "zh_CN"] }

    func test17_everyFunctionIsInEnglishOnAChinesePhone() {
        tour()
    }
}
