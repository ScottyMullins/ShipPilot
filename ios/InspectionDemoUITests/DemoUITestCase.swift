import UIKit
import XCTest

/// Shared steps for the tests that drive the real app in a simulator or on an iPhone.
@MainActor
class DemoUITestCase: XCTestCase {

    let all = ["DEMO-A", "DEMO-B", "DEMO-C", "DEMO-D", "DEMO-E"]
    var app: XCUIApplication!

    /// Launch options, for example a text size or the language of the phone.
    var options: [String] { [] }
    var orientation: UIDeviceOrientation { .portrait }

    override func setUp() async throws {
        continueAfterFailure = false
        XCUIDevice.shared.orientation = orientation
        app = XCUIApplication()
        app.launchArguments = options + ["-FixtureTour"]
        app.launch()
    }

    override func tearDown() async throws {
        if let run = testRun, run.failureCount > 0 {
            photo("failure-\(name)")
            tree("failure-\(name)")
        }
        XCUIDevice.shared.orientation = .portrait
    }

    // MARK: Steps

    func element(_ id: String) -> XCUIElement {
        app.descendants(matching: .any).matching(identifier: id).firstMatch
    }

    /// Waits for an element, scrolls to it if needed and taps it.
    func tap(_ id: String, line: UInt = #line) {
        let target = element(id)
        XCTAssertTrue(target.waitForExistence(timeout: 8), "\(id) is missing", line: line)
        reveal(id)
        target.tap()
    }

    /// Flips a switch. iOS reacts only to the switch itself, at the end of the line.
    func flip(_ id: String) {
        let target = app.switches[id].firstMatch
        XCTAssertTrue(target.waitForExistence(timeout: 8), "\(id) is missing")
        reveal(id)
        let before = isOn(id)
        for attempt in 1...2 {
            // As long as a person taps. A tap without any length got lost now and then.
            target.coordinate(withNormalizedOffset: CGVector(dx: 1, dy: 0.5)).withOffset(CGVector(dx: -26, dy: 0))
                .press(forDuration: 0.1)
            for _ in 0..<15 where isOn(id) == before { Thread.sleep(forTimeInterval: 0.3) }
            if isOn(id) != before {
                // Not forgotten: the report names it
                if attempt == 2 { keep("\(name): \(id) reacted only to the second tap", as: "16-second-tap") }
                return
            }
        }
        XCTFail("\(id) did not react to two taps")
    }

    func isOn(_ id: String) -> Bool {
        app.switches[id].firstMatch.value as? String == "1"
    }

    func answer(_ button: String) {
        let target = app.alerts.buttons[button]
        XCTAssertTrue(target.waitForExistence(timeout: 5), "No answer \(button)")
        target.tap()
        XCTAssertTrue(app.alerts.firstMatch.waitForNonExistence(timeout: 5))
    }

    /// Goes back with the button in the bar: the system's own, or the one that asks first.
    func goBack() {
        let bar = app.navigationBars.firstMatch
        XCTAssertTrue(bar.waitForExistence(timeout: 5))
        bar.buttons.element(boundBy: 0).tap()
    }

    func openCase(_ reference: String) {
        tap("case.\(reference)")
        XCTAssertTrue(app.navigationBars[reference].waitForExistence(timeout: 5), "\(reference) did not open")
    }

    /// From a case back to the start page.
    func toStart() {
        if !element("search.field").exists { goBack() }
        XCTAssertTrue(element("search.field").waitForExistence(timeout: 5))
        goBack()
        XCTAssertTrue(element("role.inspector").waitForExistence(timeout: 5))
    }

    func search(_ text: String) {
        tap("search.field")
        element("search.field").typeText(text)
    }

    func write(_ note: String) {
        tap("note.field")
        element("note.field").typeText(note)
    }

    /// Drags a finger over the drawing, from one cell to another.
    func mark(from first: String, to last: String) {
        reveal("cell.2.2")
        let start = element("cell.\(first)").coordinate(withNormalizedOffset: CGVector(dx: 0.4, dy: 0.4))
        let end = element("cell.\(last)").coordinate(withNormalizedOffset: CGVector(dx: 0.6, dy: 0.6))
        start.press(forDuration: 0.05, thenDragTo: end, withVelocity: .default, thenHoldForDuration: 0.1)
    }

    func confirmPreviewOfDemoA() {
        tap("role.inspector")
        openCase("DEMO-A")
        mark(from: "2.2", to: "3.3")
        tap("mark.confirm")
        toStart()
    }

    /// Everything on screen, read once. Asking for the elements one by one takes many times longer.
    struct Snapshot {
        var named: [String: XCUIElementSnapshot] = [:]
        var window = CGRect.zero
        var bar: CGRect?
        /// The keys together with the row of suggestions above them.
        var keyboard: CGRect?
    }

    func snapshot() -> Snapshot {
        var result = Snapshot()
        guard let root = try? app.snapshot() else { return result }
        var frames: [CGRect] = []
        func visit(_ node: XCUIElementSnapshot) {
            frames.append(node.frame)
            if !node.identifier.isEmpty && result.named[node.identifier] == nil { result.named[node.identifier] = node }
            switch node.elementType {
            case .window: if result.window == .zero { result.window = node.frame }
            case .navigationBar: result.bar = node.frame
            case .keyboard: result.keyboard = node.frame
            default: break
            }
            node.children.forEach(visit)
        }
        visit(root)
        if let reported = result.keyboard {
            // iOS 16 reports the keyboard of a phone held sideways as if the phone were upright
            let window = result.window
            let upright = window.width > window.height && reported.height > reported.width
            func real(_ frame: CGRect) -> CGRect {
                guard upright else { return frame }
                return CGRect(x: frame.minY, y: window.height - frame.maxX, width: frame.height, height: frame.width)
            }
            let keys = real(reported)
            // iOS reports the row of suggestions apart from the keys. It ends exactly where the keys begin.
            let row = frames.map(real).filter { abs($0.maxY - keys.minY) <= 1 && (30...60).contains($0.height) }
            let top = row.map(\.minY).min() ?? keys.minY
            result.keyboard = CGRect(x: keys.minX, y: top, width: keys.width, height: keys.maxY - top)
        }
        return result
    }

    /// Waits until the page and the keyboard have stopped moving. A slow phone still draws the movement
    /// when the app already reports where everything will be, so this looks at the screen as well.
    func waitUntilNothingMoves() {
        var before = (page: snapshot(), screen: smallScreen())
        for _ in 0..<20 {
            Thread.sleep(forTimeInterval: 0.25)
            let now = (page: snapshot(), screen: smallScreen())
            let places = { (page: Snapshot) in page.named.mapValues { $0.frame } }
            let changed = zip(now.screen, before.screen).filter { abs(Int($0) - Int($1)) > 6 }.count
            // The writing mark of a field blinks and the clock goes on. Together they are less than one point in 200.
            if now.page.keyboard == before.page.keyboard && places(now.page) == places(before.page)
                && changed <= now.screen.count / 200 { return }
            before = now
        }
    }

    /// The screen as 100 x 200 shades of grey.
    private func smallScreen() -> [UInt8] {
        let (width, height) = (100, 200)
        var shades = [UInt8](repeating: 0, count: width * height)
        guard let picture = XCUIScreen.main.screenshot().image.cgImage else { return shades }
        shades.withUnsafeMutableBytes { bytes in
            let small = CGContext(
                data: bytes.baseAddress, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width,
                space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue
            )
            small?.draw(picture, in: CGRect(x: 0, y: 0, width: width, height: height))
        }
        return shades
    }

    /// Scrolls with a finger at the edge of the page, so that the drawing is never touched by accident.
    func reveal(_ id: String) {
        var before: CGRect?
        var (way, share): (CGFloat, CGFloat) = (0, 1)
        for _ in 0..<40 {
            let page = snapshot()
            guard let frame = page.named[id]?.frame else { return }
            let window = page.window
            let top = (page.bar?.maxY ?? window.minY + 24) + 4
            let bottom = min(page.keyboard?.minY ?? window.maxY, window.maxY - 24) - 4
            let fits = frame.height <= bottom - top
            if fits ? (frame.minY >= top && frame.maxY <= bottom) : (frame.midY >= top && frame.midY <= bottom) {
                // After a swipe the page can still glide or spring back, and then a tap would only stop it
                if before == nil || before == frame { return }
                before = frame
                Thread.sleep(forTimeInterval: 0.2)
                continue
            }
            before = frame

            // Starts well inside the page. Near the edges iOS takes a swipe for one of its own and leaves the app.
            let height = bottom - top
            var distance = max(-height * 0.55, min(height * 0.55, frame.midY - (top + bottom) / 2))
            // A page glides on after a swipe. Whenever it went too far, the next swipes are half as long.
            if distance * way < 0 { share /= 2 }
            way = distance
            distance *= share
            // iOS takes a shorter way for a tap
            if abs(distance) < 20 { distance = distance < 0 ? -20 : 20 }
            // Right next to the panels. Before iOS 26 a page does not reach the sides of a phone that is held sideways.
            let panels = page.named.values.map(\.frame.maxX).filter { $0 < window.maxX }.max() ?? window.maxX
            let side = min(panels + 8, window.maxX - 5)
            let from = app.coordinate(withNormalizedOffset: .zero)
                .withOffset(CGVector(dx: side, dy: top + height * (distance > 0 ? 0.8 : 0.2)))
            from.press(
                forDuration: 0.02,
                thenDragTo: from.withOffset(CGVector(dx: 0, dy: -distance)),
                withVelocity: .fast,
                thenHoldForDuration: 0.1
            )
        }
    }

    // MARK: Checks

    /// Apple's own check. On a busy Mac it can give up without having judged anything. Only then it starts again.
    @available(iOS 17.0, *)
    func audit(_ types: XCUIAccessibilityAuditType, _ judge: @escaping (XCUIAccessibilityAuditIssue) throws -> Bool) throws {
        for attempt in 1...4 {
            do {
                return try app.performAccessibilityAudit(for: types, judge)
            } catch let error as NSError where error.code == -56 && attempt < 4 {
                Thread.sleep(forTimeInterval: 5)
            }
        }
    }

    func assertLabel(_ id: String, _ text: String, line: UInt = #line) {
        let target = element(id)
        XCTAssertTrue(target.waitForExistence(timeout: 5), "\(id) is missing", line: line)
        XCTAssertEqual(target.label, text, line: line)
    }

    func assertText(_ text: String, line: UInt = #line) {
        XCTAssertTrue(app.staticTexts[text].firstMatch.waitForExistence(timeout: 5), "Missing: \(text)", line: line)
    }

    func assertNote(_ text: String, line: UInt = #line) {
        let field = element("note.field")
        XCTAssertTrue(field.waitForExistence(timeout: 5), line: line)
        let value = field.value as? String ?? ""
        // An empty field reports its hint as the value
        XCTAssertEqual(value == "What do you see?" ? "" : value, text, line: line)
    }

    func assertCases(_ references: [String], line: UInt = #line) {
        let page = snapshot()
        let shown = all.filter { page.named["case.\($0)"] != nil }
        XCTAssertEqual(shown, references, line: line)
    }

    func assertNowhere(_ id: String, line: UInt = #line) {
        XCTAssertNil(snapshot().named[id], "\(id) should not be here", line: line)
    }

    /// The cells VoiceOver calls "selected", in reading order.
    func markedCells() -> [String] {
        let page = snapshot()
        return (1...3).flatMap { row in (1...4).map { "\(row).\($0)" } }
            .filter { page.named["cell.\($0)"]?.isSelected == true }
    }

    func textsOnPage() -> [String] {
        app.staticTexts.allElementsBoundByIndex.map(\.label)
    }

    /// How bright one point of an element is on the screen, from 0 to 1. The point is given as fractions of its size.
    func brightness(of id: String, x: Double, y: Double) throws -> Double {
        let picture = try XCTUnwrap(element(id).screenshot().image.cgImage)
        let (width, height) = (Double(picture.width), Double(picture.height))
        let pixel = try XCTUnwrap(CGContext(
            data: nil, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 4,
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ))
        pixel.draw(picture, in: CGRect(x: -(width * x).rounded(), y: -(height * (1 - y)).rounded(), width: width, height: height))
        let bytes = try XCTUnwrap(pixel.data).bindMemory(to: UInt8.self, capacity: 4)
        return (Double(bytes[0]) * 0.3 + Double(bytes[1]) * 0.59 + Double(bytes[2]) * 0.11) / 255
    }

    /// Opens every page, every question and every failure message once, and calls `check` on each.
    func visitEveryPage(_ check: (String) throws -> Void) rethrows {
        try check("start")
        flip("tools.failRead")
        tap("role.inspector")
        XCTAssertTrue(element("read.failed").waitForExistence(timeout: 5))
        try check("failed read")
        tap("read.retry")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        try check("cases")
        search("ZZZ")
        XCTAssertTrue(element("search.empty").waitForExistence(timeout: 5))
        try check("empty search")
        tap("search.clear")

        for reference in all {
            openCase(reference)
            try check("inspector, \(reference)")
            goBack()
        }
        openCase("DEMO-A")
        mark(from: "2.2", to: "3.3")
        XCTAssertTrue(element("mark.confirm").waitForExistence(timeout: 5))
        try check("marking")
        tap("mark.confirm")
        XCTAssertTrue(element("mark.reset").waitForExistence(timeout: 5))
        try check("confirmed preview")
        toStart()

        flip("tools.failSave")
        tap("role.reviewer")
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        try check("cases with a confirmed preview")
        openCase("DEMO-C")
        try check("reviewer without a preview")
        goBack()
        openCase("DEMO-A")
        try check("reviewer with a preview")
        write("Corner looks folded")
        try check("unsaved note")
        tap("note.save")
        XCTAssertTrue(element("save.failed").waitForExistence(timeout: 5))
        try check("failed save")
        tap("note.save")
        XCTAssertTrue(element("save.failed").waitForNonExistence(timeout: 5))
        try check("saved note")
        goBack()
        XCTAssertTrue(element("case.DEMO-A").waitForExistence(timeout: 5))
        try check("cases with a saved note")
        goBack()
        tap("tools.reset")
        // By name, in either language. With large text the two answers change places.
        app.alerts.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Reset", "重置")).firstMatch.tap()
        XCTAssertTrue(element("reset.done").waitForExistence(timeout: 5))
        try check("after the reset")
    }

    /// Keeps a picture of the screen in the test results.
    func photo(_ name: String) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }

    /// Keeps a list of everything on the screen in the test results.
    func tree(_ name: String) {
        keep(app.debugDescription, as: "\(name)-tree")
    }

    func keep(_ words: String, as name: String) {
        let attachment = XCTAttachment(string: words)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
