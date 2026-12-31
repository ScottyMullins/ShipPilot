import XCTest

final class OnlineLaunchTests: XCTestCase {
    @MainActor
    func testOnlineEntryHasNoOfflineBypass() {
        let app = XCUIApplication()
        app.launch()
        let username = app.textFields["online.username"]
        XCTAssertTrue(username.waitForExistence(timeout: 15))
        XCTAssertTrue(app.secureTextFields["online.password"].exists)
        XCTAssertFalse(app.buttons["role.inspector"].exists)
        XCTAssertFalse(app.buttons["role.reviewer"].exists)
        XCTAssertFalse(app.buttons["online.submit"].isEnabled)
        for id in ["language.zh", "language.en"] {
            app.buttons[id].tap()
            XCTAssertTrue(username.exists)
        }
    }
}
