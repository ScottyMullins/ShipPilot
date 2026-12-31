import Foundation

/// Turns the bundled JSON into cases. Anything unexpected is an error, never a guess.
enum FixtureDecoder {
    private struct File: Decodable {
        let schema: Int
        let synthetic: Bool
        let weightUnit: String
        let cases: [Row]
    }

    private struct Row: Decodable {
        let reference: String
        let sent: Int?
        let returned: Int?

        private enum Field: CodingKey {
            case reference, sent, returned
        }

        init(from decoder: Decoder) throws {
            let row = try decoder.container(keyedBy: Field.self)
            reference = try row.decode(String.self, forKey: .reference)
            sent = try Row.grams(.sent, in: row)
            returned = try Row.grams(.returned, in: row)
        }

        /// null in the file means "not measured". A missing field is a broken file.
        private static func grams(_ field: Field, in row: KeyedDecodingContainer<Field>) throws -> Int? {
            guard row.contains(field) else { throw LocalReadError() }
            return try row.decodeNil(forKey: field) ? nil : row.decode(Int.self, forKey: field)
        }
    }

    static func decode(_ data: Data) throws -> [ParcelCase] {
        guard let file = try? JSONDecoder().decode(File.self, from: data),
              file.schema == 1, file.synthetic, file.weightUnit == "g"
        else { throw LocalReadError() }

        let cases = file.cases.map {
            ParcelCase(reference: $0.reference, sentGrams: $0.sent, returnedGrams: $0.returned)
        }
        let references = cases.map(\.reference)
        let weights = cases.flatMap { [$0.sentGrams, $0.returnedGrams] }.compactMap { $0 }
        guard !cases.isEmpty,
              Set(references).count == references.count,
              references.allSatisfy({ !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }),
              weights.allSatisfy({ $0 >= 0 })
        else { throw LocalReadError() }
        return cases
    }
}
