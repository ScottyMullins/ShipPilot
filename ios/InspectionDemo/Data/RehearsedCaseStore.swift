/// The two switches under "Demo tools". Each one makes a single later read or save fail.
final class RehearsedFailures {
    var nextRead = false
    var nextSave = false

    func clear() {
        nextRead = false
        nextSave = false
    }
}

/// Passes everything on to another store, except for the one read or save that was asked to fail.
final class RehearsedCaseStore: CaseStore {
    private let store: CaseStore
    private let failures: RehearsedFailures

    init(_ store: CaseStore, failures: RehearsedFailures) {
        self.store = store
        self.failures = failures
    }

    func listCases() throws -> [CaseRecord] {
        try read()
        return try store.listCases()
    }

    func openCase(_ reference: String) throws -> CaseRecord {
        try read()
        return try store.openCase(reference)
    }

    func savePortion(_ portion: Portion?, for reference: String) throws {
        try save()
        try store.savePortion(portion, for: reference)
    }

    func saveNote(_ note: String, for reference: String) throws {
        try save()
        try store.saveNote(note, for: reference)
    }

    func reset() {
        failures.clear()
        store.reset()
    }

    private func read() throws {
        guard failures.nextRead else { return }
        failures.nextRead = false
        throw LocalReadError()
    }

    private func save() throws {
        guard failures.nextSave else { return }
        failures.nextSave = false
        throw LocalSaveError()
    }
}
