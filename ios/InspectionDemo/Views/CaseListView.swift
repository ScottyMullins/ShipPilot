import SwiftUI

struct CaseListView: View {
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts
    @FocusState private var searching: Bool

    var body: some View {
        let state = model.state
        Page {
            if model.api != nil { OnlinePager(model: model) }
            else { RoleLine() }
            SearchField(
                query: Binding(get: { model.state.query }, set: { model.search($0) }),
                focus: $searching,
                onClear: { model.clearSearch() }
            )
            .onSubmit { if model.api != nil { model.fetchPage(1) } }
            if model.api != nil {
                Button(texts(.findCases)) {
                    searching = false
                    model.fetchPage(1)
                }.buttonStyle(QuietButtonStyle())
            }
            if let failure = state.readFailure {
                failurePanel(failure)
            }
            if state.readFailure != .list {
                let shown = model.api == nil ? state.visibleCases : state.cases
                if shown.isEmpty && !model.online.busy && model.online.error == nil {
                    if model.api != nil { Text(texts(.noneFound)) }
                    else { emptySearch }
                }
                ForEach(shown) { record in
                    CaseCard(record: record) {
                        // Otherwise the keyboard would come back together with this page
                        searching = false
                        model.openCase(record.id)
                    }
                }
            }
        }
        .navigationTitle(texts(.casesTitle))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarLeading) {
                Button {
                    model.back()
                } label: {
                    Icon(.swap)
                }
                .accessibilityLabel(texts(.changeRole))
                .accessibilityIdentifier("nav.back")
            }
        }
    }

    /// A pasted page of text would push the button out of sight, so only its start is repeated.
    private var shownQuery: String {
        let query = model.state.query
        return query.count <= 40 ? query : String(query.prefix(40)) + "…"
    }

    private var emptySearch: some View {
        Panel {
            VStack(spacing: 14) {
                Icon(.search, size: 40)
                    .padding(22)
                    .foregroundStyle(model.state.role.accent)
                    .background(model.state.role.accentSoft, in: Circle())
                Text(texts(.searchEmpty, shownQuery))
                    .font(.headline)
                    .multilineTextAlignment(.center)
                    .allLines()
                    .accessibilityIdentifier("search.empty")
                Button(texts(.searchClear)) {
                    searching = false
                    model.clearSearch()
                }
                .buttonStyle(MainButtonStyle())
                .accessibilityIdentifier("search.empty.clear")
            }
            .frame(maxWidth: .infinity)
        }
    }

    private func failurePanel(_ failure: ReadFailure) -> some View {
        Panel(fill: Palette.brickSoft, line: Palette.brickSoft) {
            StatusLine(icon: .alert, text: words(for: failure), color: Palette.brick, urgent: true)
                .accessibilityIdentifier("read.failed")
            if !model.state.query.isEmpty { Text(texts(.readFailedHint)).font(.subheadline).allLines() }
            Button(texts(.tryAgain)) {
                searching = false
                model.tryReadingAgain()
            }
            .buttonStyle(MainButtonStyle())
            .accessibilityIdentifier("read.retry")
        }
    }

    private func words(for failure: ReadFailure) -> String {
        switch failure {
        case .list: return texts(.readFailed)
        case .oneCase(let reference): return texts(.openFailed, reference)
        }
    }
}

private struct SearchField: View {
    @Binding var query: String
    let focus: FocusState<Bool>.Binding
    let onClear: () -> Void
    @Environment(\.texts) private var texts

    var body: some View {
        // The label rests in the middle and makes room above as soon as somebody writes
        let resting = query.isEmpty && !focus.wrappedValue
        HStack(spacing: 12) {
            Icon(.search).foregroundStyle(Palette.inkSoft)
            VStack(alignment: .leading, spacing: -6) {
                // A line of its own, so that large text can wrap
                label(.caption).opacity(resting ? 0 : 1)
                TextField("", text: $query)
                    .focused(focus)
                    .textInputAutocapitalization(.characters)
                    .autocorrectionDisabled()
                    .submitLabel(.search)
                    .frame(minHeight: 44)
                    .accessibilityLabel(texts(.searchLabel))
                    .accessibilityIdentifier("search.field")
            }
            .padding(.top, 10)
            .overlay(alignment: .leading) {
                if resting { label(.body).allowsHitTesting(false) }
            }
            if !query.isEmpty {
                Button(action: onClear) {
                    Icon(.clear, size: 20)
                        .frame(minWidth: 48, minHeight: 48)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                // Spelled out, because iOS 16 leaves out a button that shows only a picture
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(texts(.searchClear))
                .accessibilityAddTraits(.isButton)
                .accessibilityAction { onClear() }
                .accessibilityIdentifier("search.clear")
            }
        }
        .padding(.leading, 14)
        .padding(.trailing, query.isEmpty ? 14 : 2)
        .background(Color.white, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Palette.inkSoft))
    }

    /// VoiceOver gets these words from the field itself.
    private func label(_ font: Font) -> some View {
        Text(texts(.searchLabel))
            .font(font)
            .foregroundStyle(Palette.inkSoft)
            .allLines()
            .accessibilityHidden(true)
    }
}

private struct CaseCard: View {
    let record: CaseRecord
    let onOpen: () -> Void
    @Environment(\.texts) private var texts
    @Environment(\.demoRole) private var role
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let parcel = record.parcel
        Button(action: onOpen) {
            HStack(spacing: 12) {
                if !typeSize.isAccessibilitySize {
                    ParcelPicture(reference: parcel.reference, marked: record.portion, fades: false)
                        .frame(width: 76)
                }
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 10) {
                        Text(parcel.reference).font(.headline).accessibilityHidden(true)
                        if record.portion != nil { Icon(.frame, size: 20).foregroundStyle(role.accent) }
                        if !record.note.isEmpty { Icon(.note, size: 20).foregroundStyle(role.accent) }
                    }
                    WeightBar(grams: parcel.sentGrams, other: parcel.returnedGrams).frame(height: 8)
                    WeightBar(grams: parcel.returnedGrams, other: parcel.sentGrams, showsDifference: true)
                        .frame(height: 8)
                }
                ResultBadge(comparison: parcel.comparison, size: 40)
            }
            .padding(12)
            .foregroundStyle(Palette.ink)
            .background(Color.white, in: RoundedRectangle(cornerRadius: 24, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).strokeBorder(Palette.line))
            .contentShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
        }
        .buttonStyle(.plain)
        // One card is one thing to hear and to tap
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(spoken)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { onOpen() }
        .accessibilityIdentifier("case.\(parcel.reference)")
    }

    private var spoken: String {
        var words = [record.parcel.reference, resultText(record.parcel.comparison, texts)]
        if record.portion != nil { words.append(texts(.markerPreview)) }
        if !record.note.isEmpty { words.append(texts(.markerNote)) }
        return words.joined(separator: ", ")
    }
}
