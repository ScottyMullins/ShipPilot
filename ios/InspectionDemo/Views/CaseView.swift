import SwiftUI
import UIKit

struct CaseView: View {
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts
    @Environment(\.horizontalSizeClass) private var widthClass
    @Environment(\.verticalSizeClass) private var heightClass
    @Environment(\.dynamicTypeSize) private var typeSize
    /// Changes whenever the keyboard leaves another height for the page.
    @State private var room: CGFloat = 0

    var body: some View {
        if let open = model.state.open {
            ScrollViewReader { page in
                Page {
                    if model.api != nil { OnlineDetail(model: model, open: open) }
                    else { RoleLine() }
                    panels(open, showNote: { withAnimation { page.scrollTo(NotePanel.place, anchor: .bottom) } })
                        .disabled(model.online.pending != nil || model.online.staleDraft)
                }
                .background(
                    GeometryReader { area in
                        let height = area.size.height - area.safeAreaInsets.bottom
                        Color.clear
                            .onAppear { room = height }
                            .onChange(of: height) { room = $0 }
                    }
                )
            }
            .navigationTitle(open.record.parcel.reference)
            .navigationBarTitleDisplayMode(.inline)
            // With an unsaved note, a back button that asks first takes the place of the system's own.
            .navigationBarBackButtonHidden(open.noteChanged)
            .toolbar {
                if open.noteChanged {
                    ToolbarItem(placement: .navigationBarLeading) {
                        Button {
                            model.back()
                        } label: {
                            Icon(.back).foregroundStyle(Palette.ink)
                        }
                        .accessibilityLabel(texts(.backToCases))
                        .accessibilityIdentifier("nav.back")
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func panels(_ open: OpenCase, showNote: @escaping () -> Void) -> some View {
        let reviewing = model.state.role == .reviewer
        let wide = (widthClass == .regular || heightClass == .compact) && !typeSize.isAccessibilitySize
        if wide {
            HStack(alignment: .top, spacing: 16) {
                VStack(spacing: 16) {
                    WeightPanel(parcel: open.record.parcel)
                    if reviewing { NotePanel(open: open, model: model, room: room, showNote: showNote) }
                }
                if reviewing {
                    ComparePanel(record: open.record)
                } else {
                    MarkPanel(open: open, model: model)
                }
            }
        } else {
            WeightPanel(parcel: open.record.parcel)
            if reviewing {
                ComparePanel(record: open.record)
                NotePanel(open: open, model: model, room: room, showNote: showNote)
            } else {
                MarkPanel(open: open, model: model)
            }
        }
    }
}

// MARK: Inspector

private struct MarkPanel: View {
    let open: OpenCase
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts
    @Environment(\.verticalSizeClass) private var heightClass

    var body: some View {
        Panel {
            PanelTitle(texts(.parcelTitle))
            MarkingPicture(
                reference: open.record.parcel.reference,
                shown: open.mark?.portion ?? open.record.portion,
                onStart: { model.startMark($0) },
                onExtend: { model.extendMark($0) }
            )
            // Leaves room to scroll past the picture when the phone is held sideways
            .frame(maxWidth: .infinity, maxHeight: heightClass == .compact ? 200 : 420)
            StatusLine(icon: .frame, text: open.mark.map { range(of: $0.portion) } ?? texts(.markHint))
                .accessibilityIdentifier("mark.status")
            if open.saveFailed { SaveFailedLine() }
            if open.mark != nil {
                FlowLayout {
                    Button(texts(.markCancel)) { model.cancelMark() }
                        .buttonStyle(QuietButtonStyle())
                        .accessibilityIdentifier("mark.cancel")
                    Button(texts(.markConfirm)) { model.confirmMark() }
                        .buttonStyle(MainButtonStyle())
                        .accessibilityIdentifier("mark.confirm")
                }
            }
            if let confirmed = open.record.portion {
                PanelTitle(texts(.picturePreview))
                PartPicture(reference: open.record.parcel.reference, portion: confirmed)
                    .frame(maxWidth: .infinity)
                if open.mark == nil {
                    Button(texts(.markReset)) { model.resetMark() }
                        .buttonStyle(QuietButtonStyle())
                        .accessibilityIdentifier("mark.reset")
                }
            }
        }
    }

    private func range(of portion: Portion) -> String {
        texts(.markRange, portion.top + 1, portion.bottom + 1, portion.left + 1, portion.right + 1)
    }
}

/// The drawing the inspector marks. A tap marks one cell and a drag marks a rectangle.
/// VoiceOver gets every cell as a button of its own, so nobody has to drag.
private struct MarkingPicture: View {
    let reference: String
    let shown: Portion?
    let onStart: (Cell) -> Void
    let onExtend: (Cell) -> Void
    @Environment(\.texts) private var texts
    @State private var dragStart: CGPoint?

    var body: some View {
        ParcelPicture(reference: reference, marked: shown, showsCells: true)
            .background(Palette.paper)
            .overlay {
                GeometryReader { area in
                    cells
                        .contentShape(Rectangle())
                        .gesture(marking(in: area.size))
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func marking(in size: CGSize) -> some Gesture {
        func cell(at point: CGPoint) -> Cell {
            Cell.at(x: point.x / max(size.width, 1), y: point.y / max(size.height, 1))
        }
        func follow(_ drag: DragGesture.Value) {
            // A new starting point means a new drag, even if the system cut the last one short
            if dragStart != drag.startLocation {
                dragStart = drag.startLocation
                onStart(cell(at: drag.startLocation))
            }
            onExtend(cell(at: drag.location))
        }
        return DragGesture(minimumDistance: 0)
            .onChanged { follow($0) }
            .onEnded { drag in
                // On a busy phone the last piece of the way comes only together with the end
                follow(drag)
                dragStart = nil
            }
    }

    private var cells: some View {
        VStack(spacing: 0) {
            ForEach(0..<PictureGrid.rows, id: \.self) { row in
                HStack(spacing: 0) {
                    ForEach(0..<PictureGrid.columns, id: \.self) { column in
                        target(Cell(column: column, row: row))
                    }
                }
            }
        }
    }

    private func target(_ cell: Cell) -> some View {
        let isMarked = shown?.contains(cell) ?? false
        return Color.clear
            .contentShape(Rectangle())
            .accessibilityElement()
            .accessibilityLabel(texts(.spokenCell, cell.row + 1, cell.column + 1))
            .accessibilityAddTraits(isMarked ? [.isButton, .isSelected] : .isButton)
            .accessibilityAction { onStart(cell) }
            .accessibilityAction(named: Text(texts(.spokenCellExtend))) { onExtend(cell) }
            .accessibilityIdentifier("cell.\(cell.row + 1).\(cell.column + 1)")
    }
}

// MARK: Reviewer

/// Both pictures next to each other, or below each other when the text is very large.
private struct ComparePanel: View {
    let record: CaseRecord
    @Environment(\.texts) private var texts
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
            : AnyLayout(HStackLayout(alignment: .top, spacing: 12))
        Panel {
            layout {
                VStack(alignment: .leading, spacing: 8) {
                    PanelTitle(texts(.pictureOriginal))
                    ParcelPicture(
                        reference: record.parcel.reference,
                        marked: record.portion,
                        fades: false, // the original stays as it is; only the frame shows where the preview is from
                        spoken: texts(record.portion == nil ? .spokenDrawing : .spokenDrawingMarked, record.parcel.reference)
                    )
                    .accessibilityIdentifier("picture.original")
                    .background(Palette.paper)
                    .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                VStack(alignment: .leading, spacing: 8) {
                    PanelTitle(texts(.picturePreview))
                    if let portion = record.portion {
                        PartPicture(reference: record.parcel.reference, portion: portion)
                    } else {
                        noPreview
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var noPreview: some View {
        VStack(spacing: 8) {
            Icon(.frame, size: 34)
            Text(texts(.previewNone))
                .font(.subheadline)
                .multilineTextAlignment(.center)
                .allLines()
                .accessibilityIdentifier("preview.none")
        }
        .foregroundStyle(Palette.plum)
        .padding(12)
        .frame(maxWidth: .infinity, minHeight: 100)
        .allLines()
        .background(Palette.plumSoft, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

private struct PartPicture: View {
    let reference: String
    let portion: Portion
    @Environment(\.texts) private var texts
    @Environment(\.demoRole) private var role

    var body: some View {
        ParcelPicture(reference: reference, part: portion, spoken: texts(.spokenEnlarged, reference))
            .accessibilityIdentifier("picture.preview")
            .background(Palette.paper)
            .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(role.accent, lineWidth: 2))
            // Never higher than 240 points. A limit of the height itself would leave a gap above a low picture.
            .frame(maxWidth: 240 * CGFloat(portion.columns) / CGFloat(portion.rows))
    }
}

private struct NotePanel: View {
    static let place = "note"

    let open: OpenCase
    @ObservedObject var model: DemoModel
    let room: CGFloat
    /// Scrolls this panel into view, down to the line being written.
    let showNote: () -> Void
    @Environment(\.texts) private var texts
    @FocusState private var writing: Bool

    var body: some View {
        Panel {
            // Above the field, so that the keyboard never covers them
            FlowLayout(spreads: true) {
                PanelTitle(texts(.noteTitle))
                Button(texts(.noteSave)) {
                    writing = false
                    model.saveNote()
                }
                .buttonStyle(MainButtonStyle())
                .disabled(!open.noteChanged || open.noteTooLong)
                .accessibilityIdentifier("note.save")
            }
            if open.noteTooLong {
                StatusLine(
                    icon: .alert,
                    text: texts(.noteTooLong, open.noteLength, OpenCase.longestNote),
                    color: Palette.brick
                )
                .accessibilityIdentifier("note.tooLong")
            } else if open.saveFailed {
                SaveFailedLine()
            } else if open.noteChanged {
                StatusLine(icon: .note, text: texts(.noteUnsaved)).accessibilityIdentifier("note.status")
            } else if !open.record.note.isEmpty {
                StatusLine(icon: .check, text: texts(model.api == nil ? .noteSaved : .sharedSaved), color: Palette.plum)
                    .accessibilityIdentifier("note.status")
            }
            TextField(
                texts(.noteTitle),
                text: Binding(get: { open.noteText }, set: { model.editNote($0) }),
                prompt: Text(texts(.notePlaceholder)).foregroundColor(Palette.inkSoft),
                axis: .vertical
            )
            .lineLimit(3...8)
            .focused($writing)
            .padding(14)
            .overlay(
                RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .strokeBorder(open.saveFailed || open.noteTooLong ? Palette.brick : Palette.inkSoft)
            )
            .accessibilityIdentifier("note.field")
        }
        .id(Self.place)
        // The keyboard would otherwise cover the words while they are written
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardDidShowNotification)) { _ in
            if writing { showNote() }
        }
        .onChange(of: open.noteText) { _ in
            if writing { showNote() }
        }
        // The keyboard can still grow after it has opened, for example by its row of suggestions
        .task(id: room) {
            try? await Task.sleep(nanoseconds: 350_000_000)
            if writing && !Task.isCancelled { showNote() }
        }
    }
}

private struct SaveFailedLine: View {
    @Environment(\.texts) private var texts

    var body: some View {
        StatusLine(icon: .alert, text: texts(.saveFailed), color: Palette.brick, urgent: true)
            .accessibilityIdentifier("save.failed")
    }
}
