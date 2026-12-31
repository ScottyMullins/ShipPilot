import SwiftUI

struct WeightPanel: View {
    let parcel: ParcelCase
    @Environment(\.texts) private var texts

    var body: some View {
        Panel {
            PanelTitle(texts(.weightTitle))
            WeightLine(label: texts(.weightSent), grams: parcel.sentGrams, other: parcel.returnedGrams)
                .accessibilityIdentifier("weight.sent")
            WeightLine(
                label: texts(.weightReturned),
                grams: parcel.returnedGrams,
                other: parcel.sentGrams,
                showsDifference: true
            )
            .accessibilityIdentifier("weight.returned")
            HStack(spacing: 12) {
                ResultBadge(comparison: parcel.comparison, size: 52)
                VStack(alignment: .leading, spacing: 2) {
                    Text(resultText(parcel.comparison, texts))
                        .font(.title2.bold())
                        .allLines()
                        .accessibilityIdentifier("weight.result")
                    ForEach(details, id: \.self) { key in
                        Text(texts(key))
                            .font(.subheadline)
                            .foregroundStyle(Palette.inkSoft)
                            .allLines()
                            .accessibilityIdentifier("weight.detail")
                    }
                }
            }
        }
    }

    /// Says what was measured. It never names a cause or blames anybody.
    private var details: [TextKey] {
        let readsZero = parcel.sentGrams == 0 || parcel.returnedGrams == 0
        switch parcel.comparison {
        case .missing: return [.detailMissing]
        case .equal: return readsZero ? [.detailEqual, .detailZero] : [.detailEqual]
        case .less: return [readsZero ? .detailZero : .detailLess, .detailNeutral]
        case .more: return [readsZero ? .detailZero : .detailMore, .detailNeutral]
        }
    }
}

func resultText(_ comparison: WeightComparison, _ texts: Texts) -> String {
    switch comparison {
    case .missing: return texts(.resultMissing)
    case .equal: return texts(.resultEqual)
    case .less(let grams): return texts(.resultLess, grams)
    case .more(let grams): return texts(.resultMore, grams)
    }
}

struct ResultBadge: View {
    let comparison: WeightComparison
    let size: CGFloat
    @Environment(\.demoRole) private var role

    var body: some View {
        Image(icon.rawValue)
            .renderingMode(.template)
            .resizable()
            .scaledToFit()
            .padding(size * 0.22)
            .frame(width: size, height: size)
            .foregroundStyle(role.accent)
            .background(role.accentSoft, in: Circle())
            .accessibilityHidden(true)
    }

    private var icon: Icon.Name {
        switch comparison {
        case .missing: return .unknown
        case .equal: return .equal
        case .less: return .less
        case .more: return .more
        }
    }
}

private struct WeightLine: View {
    let label: String
    let grams: Int?
    let other: Int?
    var showsDifference = false
    @Environment(\.texts) private var texts

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            FlowLayout(lineSpacing: 0, spreads: true) {
                Text(label).foregroundStyle(Palette.inkSoft)
                Text(reading).font(.headline)
            }
            WeightBar(grams: grams, other: other, showsDifference: showsDifference).frame(height: 18)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(label), \(reading)")
    }

    private var reading: String {
        grams.map { texts(.weightGrams, $0) } ?? texts(.weightNoReading)
    }
}

/// One weight as a bar. Both bars of a case share a scale, and the hatched piece is the difference.
/// A missing reading is an empty dashed bar, so it never looks like a real 0 g.
struct WeightBar: View {
    let grams: Int?
    let other: Int?
    var showsDifference = false
    @Environment(\.demoRole) private var role

    var body: some View {
        let accent = role.accent
        Canvas { context, size in
            guard let grams else {
                drawMissingReading(in: context, size: size)
                return
            }
            let full = CGFloat(max(1, grams, other ?? 0))
            var bar = context
            bar.clip(to: Path(roundedRect: CGRect(origin: .zero, size: size), cornerRadius: size.height / 2))
            bar.fill(Path(CGRect(origin: .zero, size: size)), with: .color(Palette.line.opacity(0.55)))
            bar.fill(piece(from: 0, to: size.width * CGFloat(grams) / full, size), with: .color(Palette.kraft))
            if showsDifference, let other, other != grams {
                drawDifference(
                    from: size.width * CGFloat(min(grams, other)) / full,
                    to: size.width * CGFloat(max(grams, other)) / full,
                    accent: accent,
                    in: bar,
                    size: size
                )
            }
            if grams == 0 { bar.fill(piece(from: 0, to: 5, size), with: .color(Palette.ink)) }
        }
        .accessibilityHidden(true)
    }

    private func piece(from: CGFloat, to: CGFloat, _ size: CGSize) -> Path {
        Path(CGRect(x: from, y: 0, width: max(0, to - from), height: size.height))
    }

    private func drawMissingReading(in context: GraphicsContext, size: CGSize) {
        let frame = CGRect(origin: .zero, size: size).insetBy(dx: 0.75, dy: 0.75)
        context.stroke(
            Path(roundedRect: frame, cornerRadius: frame.height / 2),
            with: .color(Palette.inkSoft),
            style: StrokeStyle(lineWidth: 1.5, dash: [6, 5])
        )
    }

    private func drawDifference(
        from: CGFloat,
        to: CGFloat,
        accent: Color,
        in bar: GraphicsContext,
        size: CGSize
    ) {
        var area = bar
        area.clip(to: piece(from: from, to: to, size))
        area.fill(piece(from: from, to: to, size), with: .color(.white))
        var hatch = Path()
        for x in stride(from: from - size.height, to: to, by: 7) {
            hatch.move(to: CGPoint(x: x, y: size.height))
            hatch.addLine(to: CGPoint(x: x + size.height, y: 0))
        }
        area.stroke(hatch, with: .color(accent), lineWidth: 2)
        area.fill(piece(from: from, to: from + 2, size), with: .color(accent))
    }
}
