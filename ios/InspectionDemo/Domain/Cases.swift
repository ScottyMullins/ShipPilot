/// One bundled case. A weight is nil when it was not measured.
struct ParcelCase: Equatable {
    let reference: String
    let sentGrams: Int?
    let returnedGrams: Int?

    var comparison: WeightComparison { compareWeights(sent: sentGrams, returned: returnedGrams) }
}

/// A case together with what people added to it during this run of the app.
struct CaseRecord: Equatable, Identifiable {
    let parcel: ParcelCase
    var portion: Portion?
    var note = ""

    var remote: RemoteKey?
    var stage = ""
    var version = ""
    var id: String { remote?.id ?? parcel.reference }
}

extension Array where Element == CaseRecord {
    /// Finds cases by reference. Capitals, spaces and hyphens do not matter, so "demo a" finds DEMO-A.
    func matching(_ query: String) -> [CaseRecord] {
        let wanted = query.searchable
        return wanted.isEmpty ? self : filter { $0.parcel.reference.searchable.contains(wanted) }
    }
}

private extension String {
    var searchable: String { filter { $0.isLetter || $0.isNumber }.lowercased() }
}
