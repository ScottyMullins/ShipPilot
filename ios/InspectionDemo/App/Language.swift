import SwiftUI

enum AppLanguage: String, CaseIterable {
    case english = "en"
    case chinese = "zh-Hans"
}

/// Remembers the chosen language. Until somebody chooses, the app is in English on every phone.
@MainActor
final class LanguageChoice: ObservableObject {
    static let key = "language"

    private let defaults: UserDefaults

    @Published var current: AppLanguage {
        didSet { defaults.set(current.rawValue, forKey: Self.key) }
    }

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        current = defaults.string(forKey: Self.key).flatMap(AppLanguage.init(rawValue:)) ?? .english
    }
}

/// Looks up texts in the language chosen in the app, whatever the language of the phone is.
struct Texts {
    private let bundle: Bundle

    init(_ language: AppLanguage) {
        let folder = Bundle.main.path(forResource: language.rawValue, ofType: "lproj")
        bundle = folder.flatMap(Bundle.init(path:)) ?? .main
    }

    func callAsFunction(_ key: TextKey, _ values: CVarArg...) -> String {
        let text = bundle.localizedString(forKey: key.rawValue, value: nil, table: nil)
        return values.isEmpty ? text : String(format: text, arguments: values)
    }
}

private struct TextsKey: EnvironmentKey {
    static let defaultValue = Texts(.english)
}

private struct DemoRoleKey: EnvironmentKey {
    static let defaultValue: DemoRole? = nil
}

extension EnvironmentValues {
    var texts: Texts {
        get { self[TextsKey.self] }
        set { self[TextsKey.self] = newValue }
    }

    var demoRole: DemoRole? {
        get { self[DemoRoleKey.self] }
        set { self[DemoRoleKey.self] = newValue }
    }
}
