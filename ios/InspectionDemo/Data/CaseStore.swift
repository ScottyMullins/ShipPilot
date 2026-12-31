/// Everything the app can do with cases. All of it happens on this phone.
protocol CaseStore: AnyObject {
    /// Throws `LocalReadError` if the bundled cases cannot be read.
    func listCases() throws -> [CaseRecord]

    /// Throws `LocalReadError` if the case cannot be read.
    func openCase(_ reference: String) throws -> CaseRecord

    /// Keeps the part the inspector marked, or removes it when `portion` is nil. Throws `LocalSaveError`.
    func savePortion(_ portion: Portion?, for reference: String) throws

    /// Throws `LocalSaveError` if the note cannot be kept.
    func saveNote(_ note: String, for reference: String) throws

    /// Goes back to the bundled cases and forgets every note and marked part.
    func reset()
}

struct LocalReadError: Error {}
struct LocalSaveError: Error {}
