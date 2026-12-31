import XCTest
@testable import InspectionDemo

/// English is the default language. Chinese must have the same texts with the same placeholders.
@MainActor
final class LanguageTests: XCTestCase {

    private func strings(_ language: AppLanguage) throws -> [String: String] {
        let folder = try XCTUnwrap(Bundle.main.path(forResource: language.rawValue, ofType: "lproj"))
        let file = URL(fileURLWithPath: folder).appendingPathComponent("Localizable.strings")
        let list = try PropertyListSerialization.propertyList(from: Data(contentsOf: file), format: nil)
        return try XCTUnwrap(list as? [String: String])
    }

    private func matches(_ pattern: String, in text: String) throws -> [String] {
        let expression = try NSRegularExpression(pattern: pattern)
        let range = NSRange(text.startIndex..., in: text)
        return expression.matches(in: text, range: range).map { (text as NSString).substring(with: $0.range) }
    }

    func testEveryTextExistsInBothLanguages() throws {
        let keys = Set(TextKey.allCases.map(\.rawValue))
        for language in AppLanguage.allCases {
            let texts = try strings(language)
            XCTAssertEqual(Set(texts.keys), keys)
            XCTAssertTrue(texts.values.allSatisfy { !$0.isEmpty })
        }
    }

    func testTheDefaultTextsAreEnglish() throws {
        let withHan = try strings(.english).filter { try !matches("\\p{Han}", in: $0.value).isEmpty }
        XCTAssertEqual(Array(withHan.keys), ["language_chinese"])
    }

    func testPlaceholdersMatch() throws {
        let english = try strings(.english)
        for (key, text) in try strings(.chinese) {
            let pattern = "%\\d\\$(lld|@)"
            XCTAssertEqual(
                try matches(pattern, in: text).sorted(),
                try matches(pattern, in: XCTUnwrap(english[key])).sorted(),
                key
            )
        }
    }

    func testEnglishIsUsedUntilSomebodyChoosesAndTheChoiceIsRemembered() throws {
        let name = "language-test"
        let defaults = try XCTUnwrap(UserDefaults(suiteName: name))
        defaults.removePersistentDomain(forName: name)
        defer { defaults.removePersistentDomain(forName: name) }

        let choice = LanguageChoice(defaults: defaults)
        XCTAssertEqual(choice.current, .english)
        choice.current = .chinese
        XCTAssertEqual(LanguageChoice(defaults: defaults).current, .chinese)
        defaults.set("something else", forKey: LanguageChoice.key)
        XCTAssertEqual(LanguageChoice(defaults: defaults).current, .english)
    }

    func testTextsFollowTheChoiceInTheApp() {
        XCTAssertEqual(Texts(.english)(.startTitle), "Choose a role")
        XCTAssertEqual(Texts(.chinese)(.startTitle), "选择角色")
        XCTAssertEqual(Texts(.english)(.resultLess, 180), "180 g less")
        XCTAssertEqual(Texts(.chinese)(.resultLess, 180), "轻了 180 克")
        XCTAssertEqual(Texts(.english)(.searchEmpty, "ZZZ"), "No case matches “ZZZ”")
        XCTAssertEqual(Texts(.english)(.markRange, 1, 3, 2, 3), "Rows 1–3, columns 2–3")
    }
}
