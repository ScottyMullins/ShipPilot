import SwiftUI

@main
struct InspectionDemoApp: App {
    @StateObject private var model = DemoModel.application()
    @Environment(\.scenePhase) private var phase
    @StateObject private var language = LanguageChoice()

    var body: some Scene {
        WindowGroup {
            DemoView(model: model, language: language)
                .overlay {
                    if phase != .active { Palette.paper.ignoresSafeArea() }
                }
        }
    }
}
