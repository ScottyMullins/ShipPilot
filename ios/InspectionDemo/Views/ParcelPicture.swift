import SwiftUI

/// A drawn parcel, made of shapes only. No photo is involved.
/// The drawing is 400 x 300 units, so one marking cell is 100 x 100.
struct ParcelPicture: View {
    let reference: String
    /// The part to show, enlarged to fill the picture.
    var part = Portion.whole
    /// A part to outline.
    var marked: Portion?
    /// Whether the rest fades, so that the marked part stands out.
    var fades = true
    var showsCells = false
    /// What VoiceOver says, or nil when the picture only decorates.
    var spoken: String?

    @Environment(\.demoRole) private var role

    var body: some View {
        let accent = role.accent
        Canvas { context, size in
            let zoom = size.width / (CGFloat(part.columns) * 100)
            var scene = context
            scene.clip(to: Path(CGRect(origin: .zero, size: size)))
            scene.scaleBy(x: zoom, y: zoom)
            scene.translateBy(x: CGFloat(-part.left * 100), y: CGFloat(-part.top * 100))
            drawParcel(in: scene)
            if showsCells { drawCells(in: context, size: size) }
            if let marked { draw(marked, accent: accent, in: context, size: size) }
        }
        .aspectRatio(CGFloat(part.columns) / CGFloat(part.rows), contentMode: .fit)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(spoken ?? "")
        .accessibilityAddTraits(.isImage)
        .accessibilityHidden(spoken == nil)
    }

    private func drawParcel(in scene: GraphicsContext) {
        scene.fill(
            Path(ellipseIn: CGRect(x: 58, y: 246, width: 290, height: 34)),
            with: .color(Palette.ink.opacity(0.10))
        )

        let front = shape([(70, 112), (272, 112), (272, 262), (70, 262)])
        let top = shape([(70, 112), (128, 58), (330, 58), (272, 112)])
        let side = shape([(272, 112), (330, 58), (330, 206), (272, 262)])
        scene.fill(front, with: .color(Palette.kraft))
        scene.fill(top, with: .color(Palette.kraftLight))
        scene.fill(side, with: .color(Palette.kraftDark))

        // Tape over the top and down the front, with a torn end
        scene.fill(shape([(154, 112), (188, 112), (246, 58), (212, 58)]), with: .color(Palette.tape))
        scene.fill(
            shape([(154, 112), (188, 112), (188, 152), (179.5, 145), (171, 152), (162.5, 145), (154, 152)]),
            with: .color(Palette.tape)
        )
        for face in [front, top, side] {
            scene.stroke(face, with: .color(Palette.kraftEdge.opacity(0.55)), lineWidth: 1.6)
        }

        // Two arrows: this side up
        for x in [92.0, 116.0] {
            line(in: scene, Palette.kraftEdge, 4, (x, 240), (x, 208))
            line(in: scene, Palette.kraftEdge, 4, (x - 8, 217), (x, 208))
            line(in: scene, Palette.kraftEdge, 4, (x + 8, 217), (x, 208))
        }
        line(in: scene, Palette.kraftEdge, 4, (82, 249), (126, 249))

        // Label: the last character of the reference, two lines of "text" and a bar code
        let label = Path(CGRect(x: 192, y: 168, width: 70, height: 80))
        scene.fill(label, with: .color(.white))
        scene.stroke(label, with: .color(Palette.kraftEdge.opacity(0.35)), lineWidth: 1.2)
        scene.draw(
            Text(String(reference.suffix(1)))
                .font(.system(size: 34, weight: .black))
                .foregroundColor(Palette.ink),
            at: CGPoint(x: 212, y: 194)
        )
        line(in: scene, Palette.inkSoft, 3, (230, 184), (254, 184))
        line(in: scene, Palette.inkSoft, 3, (230, 194), (248, 194))
        line(in: scene, Palette.inkSoft, 3, (230, 204), (254, 204))
        var x: CGFloat = 199
        for width: CGFloat in [3, 1.5, 4, 2, 1.5, 5, 2, 3, 1.5, 4, 2] {
            scene.fill(Path(CGRect(x: x, y: 218, width: width, height: 22)), with: .color(Palette.ink))
            x += width + 2.6
        }

        // A small crease, in a different place on each parcel, so that there is something to mark
        let places: [(Double, Double)] = [(98, 136), (236, 138), (100, 178), (300, 150), (282, 78)]
        let (creaseX, creaseY) = places[Int(reference.unicodeScalars.last?.value ?? 0) % places.count]
        line(in: scene, Palette.kraftEdge, 2.4, (creaseX - 11, creaseY + 7), (creaseX - 2, creaseY - 9))
        line(in: scene, Palette.kraftEdge, 2.4, (creaseX - 1, creaseY + 10), (creaseX + 8, creaseY - 7))
        line(in: scene, Palette.kraftEdge, 2.4, (creaseX + 9, creaseY + 8), (creaseX + 15, creaseY - 3))
    }

    private func drawCells(in context: GraphicsContext, size: CGSize) {
        var lines = Path()
        for column in 1..<PictureGrid.columns {
            let x = size.width * CGFloat(column) / CGFloat(PictureGrid.columns)
            lines.move(to: CGPoint(x: x, y: 0))
            lines.addLine(to: CGPoint(x: x, y: size.height))
        }
        for row in 1..<PictureGrid.rows {
            let y = size.height * CGFloat(row) / CGFloat(PictureGrid.rows)
            lines.move(to: CGPoint(x: 0, y: y))
            lines.addLine(to: CGPoint(x: size.width, y: y))
        }
        context.stroke(
            lines,
            with: .color(Palette.ink.opacity(0.28)),
            style: StrokeStyle(lineWidth: 1, dash: [5, 5])
        )
    }

    private func draw(_ portion: Portion, accent: Color, in context: GraphicsContext, size: CGSize) {
        let cell = CGSize(
            width: size.width / CGFloat(PictureGrid.columns),
            height: size.height / CGFloat(PictureGrid.rows)
        )
        let area = CGRect(
            x: CGFloat(portion.left) * cell.width,
            y: CGFloat(portion.top) * cell.height,
            width: CGFloat(portion.columns) * cell.width,
            height: CGFloat(portion.rows) * cell.height
        )
        if fades {
            var veil = Path(CGRect(origin: .zero, size: size))
            veil.addRect(area)
            context.fill(veil, with: .color(.white.opacity(0.62)), style: FillStyle(eoFill: true))
        }

        let inner = Path(area.insetBy(dx: 3, dy: 3))
        context.stroke(inner, with: .color(.white), lineWidth: 6)
        context.stroke(inner, with: .color(accent), lineWidth: 3)
    }

    private func shape(_ points: [(Double, Double)]) -> Path {
        var path = Path()
        path.addLines(points.map { CGPoint(x: $0.0, y: $0.1) })
        path.closeSubpath()
        return path
    }

    private func line(
        in scene: GraphicsContext,
        _ color: Color,
        _ width: CGFloat,
        _ from: (Double, Double),
        _ to: (Double, Double)
    ) {
        var path = Path()
        path.move(to: CGPoint(x: from.0, y: from.1))
        path.addLine(to: CGPoint(x: to.0, y: to.1))
        scene.stroke(path, with: .color(color), style: StrokeStyle(lineWidth: width, lineCap: .round))
    }
}

/// The four corners of a camera frame, as on the app icon.
struct MarkingCorners: Shape {
    func path(in rect: CGRect) -> Path {
        var path = Path()
        let length: CGFloat = 15
        guard rect.width > 3 * length, rect.height > 3 * length else { return path }
        let frame = rect.insetBy(dx: 3, dy: 3)
        for (x, wayX) in [(frame.minX, length), (frame.maxX, -length)] {
            for (y, wayY) in [(frame.minY, length), (frame.maxY, -length)] {
                path.move(to: CGPoint(x: x, y: y + wayY))
                path.addLine(to: CGPoint(x: x, y: y))
                path.addLine(to: CGPoint(x: x + wayX, y: y))
            }
        }
        return path
    }
}
