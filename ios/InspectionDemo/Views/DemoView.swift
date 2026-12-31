import SwiftUI

/// The start page leads to the cases, and the cases lead to one case.
/// Each page has one way in and one way back.
struct DemoView: View {
    @ObservedObject var model: DemoModel
    @ObservedObject var language: LanguageChoice

    /// Keeps the colours of the cases while they fade out after the role was left.
    @State private var lastRole: DemoRole?
    /// While a page moves, the next tap was still meant for the page before.
    @State private var isMoving = false

    var body: some View {
        let texts = Texts(language.current)
        let role = model.state.role ?? lastRole
        ZStack {
            if model.state.screen == .start {
                StartView(model: model, language: language)
                    .environment(\.demoRole, nil)
                    .transition(.opacity)
            } else {
                NavigationStack(path: path) {
                    CaseListView(model: model)
                        .navigationDestination(for: String.self) { _ in
                            CaseView(model: model)
                        }
                }
                .tint(role.accent)
                .environment(\.demoRole, role)
                .transition(.opacity)
            }
        }
        .disabled(model.online.busy)
        .safeAreaInset(edge: .bottom) {
            if model.api != nil { OnlineStatus(model: model) }
        }
        .animation(.easeInOut(duration: 0.25), value: model.state.screen == .start)
        .allowsHitTesting(!isMoving)
        .onChange(of: model.state.role) { role in
            if let role { lastRole = role }
        }
        .task(id: model.state.screen) {
            isMoving = true
            try? await Task.sleep(nanoseconds: 250_000_000)
            if !Task.isCancelled { isMoving = false }
        }
        .alert(texts(.discardTitle), isPresented: asks(.discardNote)) {
            Button(texts(.discardKeep), role: .cancel) { model.stay() }
            Button(texts(.discardConfirm), role: .destructive) { model.discardNote() }
        } message: {
            Text(texts(.discardBody))
        }
        .alert(texts(.resetTitle), isPresented: asks(.resetDemo)) {
            Button(texts(.resetCancel), role: .cancel) { model.stay() }
            Button(texts(.resetConfirm), role: .destructive) { model.resetDemo() }
        } message: {
            Text(texts(.resetBody))
        }
        .tint(role.accent)
        .environment(\.texts, texts)
        .environment(\.locale, Locale(identifier: language.current.rawValue))
        .preferredColorScheme(.light)
    }

    private func asks(_ question: Question) -> Binding<Bool> {
        Binding(
            get: { model.state.question == question },
            set: { shown in
                if !shown && model.state.question == question { model.stay() }
            }
        )
    }

    /// Follows the model. The system changes it only when somebody swipes back or taps the back button.
    private var path: Binding<[String]> {
        Binding(
            get: {
                guard model.state.screen == .oneCase, let open = model.state.open else { return [] }
                return [open.record.id]
            },
            set: { path in
                if path.isEmpty && model.state.screen == .oneCase { model.back() }
            }
        )
    }
}
