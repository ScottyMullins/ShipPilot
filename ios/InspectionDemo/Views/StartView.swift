import SwiftUI

private let sample = "DEMO-A"
private let samplePart = Portion(left: 1, top: 1, right: 2, bottom: 2)

struct StartView: View {
    @ObservedObject var model: DemoModel
    @ObservedObject var language: LanguageChoice
    @Environment(\.texts) private var texts
    @Environment(\.horizontalSizeClass) private var widthClass
    @Environment(\.verticalSizeClass) private var heightClass
    @ScaledMetric(relativeTo: .title2) private var wordsWidth: CGFloat = 150

    var body: some View {
        Page {
            languageBar
            hero
            if Bundle.main.object(forInfoDictionaryKey: "ShipPilotSite") != nil {
                Text(language.current == .english
                    ? "Private workspace. Verify the address before signing in and sign out in the browser when finished."
                    : "企业独立站点。登录前请核对地址，结束后请在浏览器中退出登录。")
                if let destination = model.api?.businessURL {
                    Link(destination: destination) {
                        Text(language.current == .english ? "Business orders · Open in browser" : "正式订单 · 在浏览器中打开")
                            .frame(maxWidth: .infinity, minHeight: 48)
                    }
                    .accessibilityIdentifier("business.browser")
                } else {
                    Text(language.current == .english ? "Contact your site operator." : "请联系站点运维。")
                }
            } else if model.api != nil {
                AccountPanel(model: model)
                if let user = model.online.user {
                    if user.allows(.inspector) && user.allows(.reviewer) {
                        PanelTitle(texts(.startTitle))
                        roleCards
                    } else if user.allows(.inspector) { inspectorCard }
                    else if user.allows(.reviewer) { reviewerCard }
                }
                if let destination = model.api?.businessURL {
                    Link(destination: destination) {
                        Text(language.current == .english ? "Business orders · Open in browser" : "正式订单 · 在浏览器中打开")
                            .frame(maxWidth: .infinity, minHeight: 48)
                    }
                    .accessibilityIdentifier("business.browser")
                }
            } else {
                PanelTitle(texts(.startTitle))
                roleCards
                demoTools
            }
        }
    }

    private var languageBar: some View {
        HStack(spacing: 0) {
            languageButton(.english, texts(.languageEnglish), id: "language.en")
            languageButton(.chinese, texts(.languageChinese), id: "language.zh")
        }
        .background(Color.white, in: Capsule())
        .overlay(Capsule().strokeBorder(Palette.line))
        .frame(maxWidth: .infinity, alignment: .trailing)
    }

    private func languageButton(_ choice: AppLanguage, _ name: String, id: String) -> some View {
        let selected = language.current == choice
        return Button {
            language.current = choice
        } label: {
            Text(name)
                .font(.subheadline.weight(.semibold))
                .padding(.horizontal, 18)
                .frame(minHeight: 48)
                .foregroundStyle(selected ? Color.white : Palette.ink)
                .background(selected ? Palette.ink : Color.clear, in: Capsule())
                .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
        .accessibilityIdentifier(id)
    }

    private var hero: some View {
        WordsFirst(words: wordsWidth) {
            heroWords
            ParcelPicture(reference: sample)
                .overlay(
                    MarkingCorners().stroke(
                        .white.opacity(0.9),
                        style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)
                    )
                )
        }
        .foregroundStyle(.white)
        .padding(20)
        .background(Palette.ink, in: RoundedRectangle(cornerRadius: 28, style: .continuous))
    }

    private var heroWords: some View {
        VStack(alignment: .leading, spacing: 10) {
            if model.api == nil { DemoLabel(large: true, color: Palette.kraftLight) }
            else { Text("ONLINE").font(.caption.bold()).kerning(3).foregroundStyle(Palette.kraftLight) }
            Text(model.api == nil ? texts(.appName) : "ShipPilot")
                .font(.title2.bold())
                .allLines()
                .accessibilityAddTraits(.isHeader)
            Text(texts(model.api == nil ? .demoPromise : .onlineHint))
                .font(.subheadline)
                .allLines()
                .foregroundStyle(.white.opacity(0.86))
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private var roleCards: some View {
        if widthClass == .regular || heightClass == .compact {
            HStack(alignment: .top, spacing: 16) {
                inspectorCard
                reviewerCard
            }
            .fixedSize(horizontal: false, vertical: true)
        } else {
            VStack(spacing: 12) {
                inspectorCard
                reviewerCard
            }
        }
    }

    private var inspectorCard: some View {
        RoleCard(role: .inspector, title: texts(.roleInspector), hint: texts(.roleInspectorHint)) {
            model.choose(.inspector)
        } picture: {
            ParcelPicture(reference: sample, marked: samplePart).framed()
        }
        .accessibilityIdentifier("role.inspector")
    }

    private var reviewerCard: some View {
        RoleCard(role: .reviewer, title: texts(.roleReviewer), hint: texts(.roleReviewerHint)) {
            model.choose(.reviewer)
        } picture: {
            HStack(spacing: 6) {
                ParcelPicture(reference: sample).framed()
                ParcelPicture(reference: sample, part: samplePart).framed()
            }
        }
        .accessibilityIdentifier("role.reviewer")
    }

    private var demoTools: some View {
        Panel {
            PanelTitle(texts(.toolsTitle))
            Toggle(isOn: Binding(
                get: { model.state.failsNextRead },
                set: { model.setFailsNextRead($0) }
            )) {
                Text(texts(.toolsFailRead)).allLines()
            }
            .frame(minHeight: 48)
            .allLines()
            .accessibilityIdentifier("tools.failRead")
            Toggle(isOn: Binding(
                get: { model.state.failsNextSave },
                set: { model.setFailsNextSave($0) }
            )) {
                Text(texts(.toolsFailSave)).allLines()
            }
            .frame(minHeight: 48)
            .allLines()
            .accessibilityIdentifier("tools.failSave")
            Button {
                model.askToReset()
            } label: {
                HStack(spacing: 8) {
                    Icon(.reset, size: 20)
                    Text(texts(.resetDemo)).allLines()
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(QuietButtonStyle())
            .accessibilityIdentifier("tools.reset")
            if model.state.resetDone {
                StatusLine(icon: .check, text: texts(.resetDone), urgent: true)
                    .accessibilityIdentifier("reset.done")
            }
        }
    }
}

/// Words with a picture at their right. The picture gives way when a narrow phone or large text needs the width.
private struct WordsFirst: Layout {
    /// The least width for the words next to the picture.
    let words: CGFloat
    private let picture = CGSize(width: 128, height: 96)
    private let spacing: CGFloat = 12

    init(words: CGFloat) {
        self.words = words
    }

    private func split(_ width: CGFloat) -> (words: CGFloat, showsPicture: Bool) {
        let rest = width - picture.width - spacing
        return rest >= words ? (rest, true) : (width, false)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? words + spacing + picture.width
        let part = split(width)
        let height = subviews[0].sizeThatFits(ProposedViewSize(width: part.words, height: nil)).height
        return CGSize(width: width, height: part.showsPicture ? max(height, picture.height) : height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let part = split(bounds.width)
        subviews[0].place(
            at: CGPoint(x: bounds.minX, y: bounds.midY),
            anchor: .leading,
            proposal: ProposedViewSize(width: part.words, height: nil)
        )
        subviews[1].place(
            at: CGPoint(x: bounds.maxX, y: bounds.midY),
            anchor: .trailing,
            proposal: part.showsPicture ? ProposedViewSize(picture) : .zero
        )
    }
}

private extension View {
    func framed() -> some View {
        background(Color.white).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}

/// A role explained by a picture. The picture moves above the words when the text is very large.
private struct RoleCard<Picture: View>: View {
    let role: DemoRole
    let title: String
    let hint: String
    let onChoose: () -> Void
    @ViewBuilder let picture: Picture
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let style = Optional(role)
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8))
            : AnyLayout(HStackLayout(spacing: 14))
        Button(action: onChoose) {
            layout {
                picture.frame(width: 124)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.title2.bold()).foregroundStyle(style.accent).allLines()
                    Text(hint).font(.subheadline).allLines()
                }
            }
            .multilineTextAlignment(.leading)
            .foregroundStyle(Palette.ink)
            .padding(16)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
            .background(style.accentSoft, in: RoundedRectangle(cornerRadius: 24, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
        }
        .buttonStyle(.plain)
        .environment(\.demoRole, role)
    }
}
