import SwiftUI

extension Color {
    fileprivate init(hex: UInt32) {
        self.init(
            red: Double((hex >> 16) & 0xFF) / 255,
            green: Double((hex >> 8) & 0xFF) / 255,
            blue: Double(hex & 0xFF) / 255
        )
    }
}

/// Few colours with fixed jobs: paper and ink, the brown of a parcel, and one accent for each role.
enum Palette {
    static let ink = Color(hex: 0x1D2B3A)
    static let inkSoft = Color(hex: 0x55616E)
    static let paper = Color(hex: 0xF7F3EA)
    static let line = Color(hex: 0xDDD4C3)

    static let kraft = Color(hex: 0xD9A55F)
    static let kraftLight = Color(hex: 0xEBC78F)
    static let kraftDark = Color(hex: 0xB57F3C)
    static let kraftEdge = Color(hex: 0x7C5424)
    static let tape = Color(hex: 0xF8EBCD)

    static let teal = Color(hex: 0x0A6C68)
    static let tealSoft = Color(hex: 0xD8ECEA)
    static let plum = Color(hex: 0x6A3D8F)
    static let plumSoft = Color(hex: 0xEADFF3)

    /// Only for "that did not work". Never for a weight difference.
    static let brick = Color(hex: 0xA23B2A)
    static let brickSoft = Color(hex: 0xF9E4DE)
}

extension Optional where Wrapped == DemoRole {
    var accent: Color { self == .reviewer ? Palette.plum : Palette.teal }
    var accentSoft: Color { self == .reviewer ? Palette.plumSoft : Palette.tealSoft }
}

/// The demo's own icons, stored as vector files in the asset catalog. They only decorate; words sit next to them.
struct Icon: View {
    enum Name: String {
        case alert, back, check, clear, equal, frame, less, more, note, reset, search, swap, unknown
    }

    let name: Name
    @ScaledMetric private var size: CGFloat

    init(_ name: Name, size: CGFloat = 22) {
        self.name = name
        _size = ScaledMetric(wrappedValue: size)
    }

    var body: some View {
        Image(name.rawValue)
            .renderingMode(.template)
            .resizable()
            .scaledToFit()
            .frame(width: size, height: size)
            .accessibilityHidden(true)
    }
}

/// The one main action of a page.
struct MainButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        Face(configuration: configuration)
    }

    private struct Face: View {
        let configuration: ButtonStyleConfiguration
        @Environment(\.demoRole) private var role
        @Environment(\.isEnabled) private var isEnabled

        var body: some View {
            configuration.label
                .buttonFrame()
                .foregroundStyle(isEnabled ? Color.white : Palette.inkSoft)
                .background(isEnabled ? role.accent : Palette.paper, in: Capsule())
                .overlay(Capsule().strokeBorder(isEnabled ? Color.clear : Palette.line))
                .opacity(configuration.isPressed ? 0.75 : 1)
        }
    }
}

/// Every other action.
struct QuietButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        Face(configuration: configuration)
    }

    private struct Face: View {
        let configuration: ButtonStyleConfiguration
        @Environment(\.demoRole) private var role

        var body: some View {
            configuration.label
                .buttonFrame()
                .foregroundStyle(role.accent)
                .background(Color.white, in: Capsule())
                .overlay(Capsule().strokeBorder(Palette.inkSoft))
                .opacity(configuration.isPressed ? 0.6 : 1)
        }
    }
}

private extension View {
    func buttonFrame() -> some View {
        font(.body.weight(.semibold))
            .multilineTextAlignment(.center)
            .padding(.horizontal, 22)
            .padding(.vertical, 10)
            .frame(minHeight: 48)
            // Last, because a frame with only a least height can be squeezed until the words touch its border
            .allLines()
            .contentShape(Capsule())
    }
}
