import Foundation

/// Reads the bundled cases once and keeps them, with all notes and marked parts, in memory.
/// Nothing is written to the phone, so closing the app forgets everything.
final class InMemoryCaseStore: CaseStore {
    private let readFixtures: () throws -> Data
    private var records: [CaseRecord]?

    init(readFixtures: @escaping () throws -> Data) {
        self.readFixtures = readFixtures
    }

    /// The cases that are packed into the app.
    convenience init() {
        self.init {
            guard let file = Bundle.main.url(forResource: "fixtures", withExtension: "json") else {
                throw LocalReadError()
            }
            return try Data(contentsOf: file)
        }
    }

    func listCases() throws -> [CaseRecord] {
        try loaded()
    }

    func openCase(_ reference: String) throws -> CaseRecord {
        guard let record = try loaded().first(where: { $0.id == reference }) else { throw LocalReadError() }
        return record
    }

    func savePortion(_ portion: Portion?, for reference: String) throws {
        try change(reference) { $0.portion = portion }
    }

    func saveNote(_ note: String, for reference: String) throws {
        try change(reference) { $0.note = note }
    }

    func reset() {
        records = nil
    }

    private func loaded() throws -> [CaseRecord] {
        if let records { return records }
        guard let data = try? readFixtures() else { throw LocalReadError() }
        let fresh = try FixtureDecoder.decode(data).map { CaseRecord(parcel: $0) }
        records = fresh
        return fresh
    }

    private func change(_ reference: String, _ edit: (inout CaseRecord) -> Void) throws {
        guard var changed = records, let index = changed.firstIndex(where: { $0.id == reference }) else {
            throw LocalSaveError()
        }
        edit(&changed[index])
        records = changed
    }
}
