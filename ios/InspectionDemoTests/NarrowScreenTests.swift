import SwiftUI
import XCTest
@testable import InspectionDemo

/// Draws whole pages, 320 points wide or with the largest text, and keeps the pictures for a look by eye.
@MainActor
final class NarrowScreenTests: XCTestCase {

    /// 320 points are narrower than any current iPhone.
    private func draw(
        _ name: String,
        kind: String = "narrow",
        size: CGSize = CGSize(width: 320, height: 1_200),
        text: DynamicTypeSize = .large,
        _ prepare: (DemoModel) -> Void
    ) throws {
        let width = size.width
        let model = DemoModel()
        prepare(model)
        let language = LanguageChoice(defaults: try XCTUnwrap(UserDefaults(suiteName: "narrow-test")))
        let page = UIHostingController(
            rootView: DemoView(model: model, language: language).environment(\.dynamicTypeSize, text)
        )
        let window = UIWindow(windowScene: try scene())
        window.frame = CGRect(origin: .zero, size: size)
        window.rootViewController = page
        window.makeKeyAndVisible()
        defer { window.isHidden = true }
        RunLoop.main.run(until: Date().addingTimeInterval(1))

        XCTAssertEqual(page.view.bounds.width, width)
        let pages = scrollViews(in: page.view).filter { $0.bounds.height > 300 }
        XCTAssertFalse(pages.isEmpty, "\(name) was not laid out")
        for scroll in pages {
            // iOS 16 rounds large words up by a third of a point
            XCTAssertLessThan(scroll.contentSize.width, width + 1, "\(name) is wider than the screen")
        }
        try keep("\(kind)-\(name)", window)
        // A page that is longer than the window gets a second picture of its end
        if let page = pages.first(where: { $0.contentSize.height > $0.bounds.height }) {
            page.setContentOffset(CGPoint(x: 0, y: page.contentSize.height - page.bounds.height), animated: false)
            RunLoop.main.run(until: Date().addingTimeInterval(0.3))
            try keep("\(kind)-\(name)-end", window)
        }
    }

    private func keep(_ name: String, _ window: UIWindow) throws {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        let picture = UIGraphicsImageRenderer(bounds: window.bounds, format: format).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        XCTAssertGreaterThan(try colours(in: picture), 12, "\(name) is an empty picture")
        let attachment = XCTAttachment(image: picture)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    /// Only a window that belongs to the running app is really drawn.
    private func scene() throws -> UIWindowScene {
        for _ in 0..<50 {
            for case let scene as UIWindowScene in UIApplication.shared.connectedScenes { return scene }
            RunLoop.main.run(until: Date().addingTimeInterval(0.1))
        }
        XCTFail("The app never got a window")
        throw CocoaError(.featureUnsupported)
    }

    private func colours(in picture: UIImage) throws -> Int {
        let (width, height) = (64, 240)
        let context = try XCTUnwrap(CGContext(
            data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ))
        context.draw(try XCTUnwrap(picture.cgImage), in: CGRect(x: 0, y: 0, width: width, height: height))
        let pixels = try XCTUnwrap(context.data).bindMemory(to: UInt32.self, capacity: width * height)
        return Set(UnsafeBufferPointer(start: pixels, count: width * height)).count
    }

    private func scrollViews(in view: UIView) -> [UIScrollView] {
        view.subviews.flatMap { scrollViews(in: $0) + [($0 as? UIScrollView)].compactMap { $0 } }
    }

    private func confirmPreview(_ model: DemoModel) {
        model.choose(.inspector)
        model.openCase("DEMO-A")
        model.startMark(Cell(column: 1, row: 1))
        model.extendMark(Cell(column: 2, row: 2))
        model.confirmMark()
    }

    private func review(_ model: DemoModel) {
        confirmPreview(model)
        model.back()
        model.back()
        model.choose(.reviewer)
        model.openCase("DEMO-A")
        model.editNote("Corner looks folded")
    }

    func testPagesFitWithTheLargestText() throws {
        // iOS 16 draws nothing at all in a much higher window
        func large(_ name: String, _ prepare: (DemoModel) -> Void) throws {
            try draw(name, kind: "largest", size: CGSize(width: 390, height: 2_400), text: .accessibility5, prepare)
        }
        try large("start") { model in
            model.askToReset()
            model.resetDemo()
        }
        try large("cases") { $0.choose(.inspector) }
        try large("empty-search") { model in
            model.choose(.inspector)
            model.search("ZZZ")
        }
        try large("failed-read") { model in
            model.setFailsNextRead(true)
            model.choose(.inspector)
            model.search("DEMO")
        }
        for reference in ["DEMO-A", "DEMO-B", "DEMO-C", "DEMO-D", "DEMO-E"] {
            try large("inspector-\(reference)") { model in
                model.choose(.inspector)
                model.openCase(reference)
                model.startMark(Cell(column: 0, row: 0))
            }
        }
        try large("reviewer") { review($0) }
        try large("reviewer-without-preview") { model in
            model.choose(.reviewer)
            model.openCase("DEMO-C")
            model.editNote(String(repeating: "x", count: 501))
        }
        try large("failed-save") { model in
            review(model)
            model.setFailsNextSave(true)
            model.saveNote()
        }
    }

    func testStartFits() throws {
        try draw("start") { _ in }
    }

    func testCasesFit() throws {
        try draw("cases") { $0.choose(.inspector) }
    }

    func testMarkingFits() throws {
        try draw("marking") { model in
            confirmPreview(model)
            model.startMark(Cell(column: 0, row: 0))
        }
    }

    func testReviewerFits() throws {
        try draw("reviewer") { review($0) }
    }
}
