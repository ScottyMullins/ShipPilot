import SwiftUI
import XCTest
@testable import InspectionDemo

/// Every text colour must reach 4.5 : 1 on its background, the usual limit for small text.
final class ContrastTests: XCTestCase {

    private func luminance(_ color: Color) -> Double {
        var (red, green, blue, alpha): (CGFloat, CGFloat, CGFloat, CGFloat) = (0, 0, 0, 0)
        UIColor(color).getRed(&red, green: &green, blue: &blue, alpha: &alpha)
        func linear(_ part: CGFloat) -> Double {
            part <= 0.04045 ? Double(part) / 12.92 : pow((Double(part) + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)
    }

    func testEveryTextCanBeReadOnItsBackground() {
        let pairs: [(String, Color, Color)] = [
            ("ink on paper", Palette.ink, Palette.paper),
            ("ink on white", Palette.ink, .white),
            ("soft ink on paper", Palette.inkSoft, Palette.paper),
            ("soft ink on white", Palette.inkSoft, .white),
            ("inspector on paper", Palette.teal, Palette.paper),
            ("inspector on white", Palette.teal, .white),
            ("inspector on its card", Palette.teal, Palette.tealSoft),
            ("white on inspector button", .white, Palette.teal),
            ("reviewer on paper", Palette.plum, Palette.paper),
            ("reviewer on white", Palette.plum, .white),
            ("reviewer on its card", Palette.plum, Palette.plumSoft),
            ("white on reviewer button", .white, Palette.plum),
            ("failure on white", Palette.brick, .white),
            ("failure on its panel", Palette.brick, Palette.brickSoft),
            ("ink on the failure panel", Palette.ink, Palette.brickSoft),
            ("demo label on ink", Palette.kraftLight, Palette.ink),
        ]
        for (name, text, background) in pairs {
            let (a, b) = (luminance(text), luminance(background))
            let contrast = (max(a, b) + 0.05) / (min(a, b) + 0.05)
            XCTAssertGreaterThanOrEqual(contrast, 4.5, name)
        }
    }
}
