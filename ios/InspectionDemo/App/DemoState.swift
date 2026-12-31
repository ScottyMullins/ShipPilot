import Foundation

enum DemoRole: CaseIterable {
    case inspector, reviewer
}

enum Screen {
    case start, cases, oneCase
}

/// Something the app must not do without asking first.
enum Question {
    case discardNote, resetDemo
}

enum ReadFailure: Equatable {
    case list
    case oneCase(String)
}

/// A part being marked: from the first cell touched to the latest one.
struct Mark: Equatable {
    var start: Cell
    var end: Cell

    var portion: Portion { .between(start, end) }
}

/// The case on screen, with input that has not been saved yet.
struct OpenCase: Equatable {
    /// Longer notes stay in the field, but have to be shortened before they can be saved.
    static let longestNote = 500

    var record: CaseRecord
    var mark: Mark?
    var noteText: String
    var saveFailed = false

    init(_ record: CaseRecord) {
        self.record = record
        noteText = record.note
    }

    /// What would be saved. Spaces and empty lines around a note do not belong to it.
    var note: String { noteText.trimmingCharacters(in: .whitespacesAndNewlines) }
    var noteChanged: Bool { note != record.note }

    /// Counted the same way as in the Android app, so that both accept the same notes.
    var noteLength: Int { note.unicodeScalars.count }
    var noteTooLong: Bool { noteLength > Self.longestNote }
}

/// Everything the screens show. It holds plain values only: no JSON and no files.
struct DemoState: Equatable {
    var screen = Screen.start
    var role: DemoRole?
    var cases: [CaseRecord] = []
    var query = ""
    var readFailure: ReadFailure?
    /// Counts only while `screen` is `.oneCase`. It stays filled so that the page can slide away.
    var open: OpenCase?
    var question: Question?
    var failsNextRead = false
    var failsNextSave = false
    var resetDone = false

    var visibleCases: [CaseRecord] { cases.matching(query) }
}
