import SwiftUI
import UIKit

/// The frame of every page: scrolling content on paper.
struct Page<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                content
            }
            .frame(maxWidth: 960)
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 24)
            .frame(maxWidth: .infinity)
        }
        .scrollDismissesKeyboard(.interactively)
        .background(Palette.paper.ignoresSafeArea())
        .foregroundStyle(Palette.ink)
        // A solid bar, so that no half-faded words shine through behind the title
        .toolbarBackground(Palette.paper, for: .navigationBar)
        .toolbarBackground(.visible, for: .navigationBar)
        .clearUpToTheBar()
    }
}

private extension View {
    /// iOS 26 fades whatever comes near the bar. The bar is solid here, so the words can stay clear.
    @ViewBuilder
    func clearUpToTheBar() -> some View {
        if #available(iOS 26.0, *) {
            scrollEdgeEffectHidden(true, for: .top)
        } else {
            self
        }
    }
}

extension View {
    /// Gives words, or a button with words, all the height they need. On iOS 16 a stack can offer a hair too little,
    /// and with large text the last word is then replaced by dots.
    func allLines() -> some View {
        fixedSize(horizontal: false, vertical: true)
    }
}

/// Puts views next to each other and moves them to the next line when there is no more room, like words in a text.
struct FlowLayout: Layout {
    var spacing: CGFloat = 12
    var lineSpacing: CGFloat = 8
    /// Pushes the views of a line apart, so that they reach both ends of it.
    var spreads = false

    private struct Line {
        var items: [(index: Int, size: CGSize)] = []
        var width: CGFloat = 0
        var height: CGFloat = 0
    }

    private func lines(within width: CGFloat, _ subviews: Subviews) -> [Line] {
        var lines = [Line()]
        for index in subviews.indices {
            var size = subviews[index].sizeThatFits(.unspecified)
            if size.width > width { size = subviews[index].sizeThatFits(ProposedViewSize(width: width, height: nil)) }
            var line = lines.removeLast()
            if !line.items.isEmpty && line.width + spacing + size.width > width {
                lines.append(line)
                line = Line()
            }
            line.width += (line.items.isEmpty ? 0 : spacing) + size.width
            line.height = max(line.height, size.height)
            line.items.append((index, size))
            lines.append(line)
        }
        return lines
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? .infinity
        let lines = lines(within: width, subviews)
        let height = lines.map(\.height).reduce(0, +) + lineSpacing * CGFloat(lines.count - 1)
        let used = lines.map(\.width).max() ?? 0
        return CGSize(width: spreads && width.isFinite ? width : used, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var y = bounds.minY
        for line in lines(within: bounds.width, subviews) {
            let gaps = CGFloat(line.items.count - 1)
            let gap = spreads && gaps > 0 ? spacing + (bounds.width - line.width) / gaps : spacing
            var x = bounds.minX
            for (index, size) in line.items {
                subviews[index].place(
                    at: CGPoint(x: x, y: y + (line.height - size.height) / 2),
                    proposal: ProposedViewSize(size)
                )
                x += size.width + gap
            }
            y += line.height + lineSpacing
        }
    }
}

struct Panel<Content: View>: View {
    var fill = Color.white
    var line = Palette.line
    @ViewBuilder let content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            content
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(fill, in: RoundedRectangle(cornerRadius: 24, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).strokeBorder(line))
    }
}

struct PanelTitle: View {
    let text: String

    init(_ text: String) {
        self.text = text
    }

    var body: some View {
        Text(text)
            .font(.headline)
            .allLines()
            .accessibilityAddTraits(.isHeader)
    }
}

/// The stamp that marks every page as a demo.
struct DemoLabel: View {
    var large = false
    var color = Palette.ink
    @Environment(\.texts) private var texts

    var body: some View {
        Text(texts(.demoLabel))
            .font(large ? .title.weight(.black) : .caption.weight(.black))
            .kerning(large ? 4 : 1)
            .lineLimit(1)
            .fixedSize()
            .foregroundStyle(color)
            .padding(.horizontal, large ? 16 : 10)
            .padding(.vertical, large ? 5 : 4)
            .overlay(
                RoundedRectangle(cornerRadius: large ? 12 : 8)
                    .strokeBorder(color, lineWidth: large ? 3 : 1.5)
            )
            .accessibilityIdentifier("demo.label")
    }
}

/// The first line of every page after the start page: the current role and the demo label.
struct RoleLine: View {
    @Environment(\.texts) private var texts
    @Environment(\.demoRole) private var role

    var body: some View {
        FlowLayout(spreads: true) {
            roleName
            DemoLabel()
        }
    }

    private var roleName: some View {
        HStack(spacing: 6) {
            Icon(role == .reviewer ? .note : .frame, size: 20)
            Text(texts(role == .reviewer ? .roleReviewer : .roleInspector))
                .font(.subheadline.weight(.semibold))
                .accessibilityIdentifier("role.current")
        }
        .foregroundStyle(role.accent)
    }
}

/// A short message. An urgent one is spoken by VoiceOver as soon as it appears.
struct StatusLine: View {
    let icon: Icon.Name
    let text: String
    var color = Palette.inkSoft
    var urgent = false

    var body: some View {
        HStack(spacing: 8) {
            Icon(icon, size: 20)
            Text(text).font(.subheadline).allLines()
        }
        .foregroundStyle(color)
        .accessibilityElement(children: .combine)
        .onAppear {
            if urgent { UIAccessibility.post(notification: .announcement, argument: text) }
        }
    }
}
