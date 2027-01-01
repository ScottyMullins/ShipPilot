import XCTest

final class LiveButtonTests: XCTestCase {
    @MainActor
    func testLiveButton() {
        let app = XCUIApplication()
        app.launch()
        let button = app.buttons["online.check"]
        guard button.waitForExistence(timeout: 20) else { return XCTFail("NETCHECK missing button") }
        if !button.isHittable { app.swipeUp() }
        button.tap()
        XCTAssertTrue(app.staticTexts["Connection verified"].waitForExistence(timeout: 45),
                      "NETCHECK verification not displayed")
        XCTAssertFalse(app.buttons["online.submit"].isEnabled)
        XCTAssertFalse(app.buttons["role.reviewer"].exists)
        let desk = app.descendants(matching: .any).matching(identifier: "business.browser").firstMatch
        if !desk.exists || !desk.isHittable { app.swipeUp() }
        XCTAssertTrue(desk.waitForExistence(timeout: 8))
        XCTAssertTrue(desk.isEnabled)
    }
}
