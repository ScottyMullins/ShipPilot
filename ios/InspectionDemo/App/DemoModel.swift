import SwiftUI

/// Network actions and the isolated fixture tour share the same editing controls.
@MainActor
final class DemoModel: ObservableObject {
    @Published var state = DemoState()
    @Published var online = OnlineState()
    @Published var link = Connectivity()
    var vault: DraftVault?
    private(set) var api: OnlineAPI?

    static func application() -> DemoModel {
        #if DEBUG
        if ProcessInfo.processInfo.arguments.contains("-FixtureTour") { return DemoModel() }
        #endif
        let model = DemoModel(api: OnlineAPI())
        model.vault = DraftVault.application
        model.vault?.prune()
        return model
    }

    convenience init(api: OnlineAPI) {
        self.init()
        self.api = api
    }

    private let store: CaseStore
    private let failures: RehearsedFailures

    init(store: CaseStore, failures: RehearsedFailures) {
        self.store = RehearsedCaseStore(store, failures: failures)
        self.failures = failures
    }

    convenience init() {
        self.init(store: InMemoryCaseStore(), failures: RehearsedFailures())
    }

    // MARK: Start

    func choose(_ role: DemoRole) {
        if api != nil { enter(role); return }
        guard state.screen == .start else { return } // a second, very fast tap
        state.screen = .cases
        state.role = role
        state.query = ""
        state.resetDone = false
        loadCases()
    }

    func setFailsNextRead(_ fails: Bool) {
        failures.nextRead = fails
        state.resetDone = false
        showSwitches()
    }

    func setFailsNextSave(_ fails: Bool) {
        failures.nextSave = fails
        state.resetDone = false
        showSwitches()
    }

    func askToReset() {
        state.question = .resetDemo
    }

    func resetDemo() {
        store.reset()
        state = DemoState()
        state.resetDone = true
    }

    // MARK: Cases

    func search(_ query: String) {
        guard !online.busy else { return }
        if api != nil && query != state.query {
            state.cases = []
            online.resetList()
        }
        state.query = query
    }

    func clearSearch() {
        search("")
        if api != nil { fetchPage(1) }
    }

    func openCase(_ reference: String) {
        if api != nil { fetchDetail(reference); return }
        guard state.screen == .cases else { return } // a second, very fast tap
        do {
            state.open = OpenCase(try store.openCase(reference))
            state.screen = .oneCase
            state.readFailure = nil
        } catch {
            state.readFailure = .oneCase(reference)
        }
        showSwitches()
    }

    func tryReadingAgain() {
        switch state.readFailure {
        case .oneCase(let reference): openCase(reference)
        case .list: loadCases()
        case nil: break
        }
    }

    private func loadCases() {
        do {
            state.cases = try store.listCases()
            state.readFailure = nil
        } catch {
            state.cases = []
            state.readFailure = .list
        }
        showSwitches()
    }

    // MARK: Moving back

    func back() {
        guard !online.busy else { return }
        if api != nil && state.screen == .cases {
            state = DemoState()
            online.resetList()
            return
        }
        switch state.screen {
        case .start:
            break
        case .cases:
            state.screen = .start
            state.role = nil
            state.readFailure = nil
        case .oneCase:
            if state.open?.noteChanged == true || (api != nil && (state.open?.mark != nil || online.pending != nil)) {
                state.question = .discardNote
            } else {
                leaveCase()
            }
        }
    }

    /// Answers a question with "no": nothing changes and the input stays.
    func stay() {
        state.question = nil
    }

    func discardNote() {
        guard state.screen == .oneCase else { return }
        leaveCase()
    }

    private func leaveCase() {
        state.screen = .cases
        state.question = nil
        if api != nil {
            keep(discard: true)
            online.recovered = false
            state.open = nil
            online.pending = nil
            online.advice = nil
            fetchPage(online.page)
            return
        }
        loadCases()
    }

    // MARK: Marking a part. Only the inspector can do this.

    func startMark(_ cell: Cell) {
        change(as: .inspector) { open in
            open.mark = Mark(start: cell, end: cell)
            open.saveFailed = false
        }
    }

    func extendMark(_ cell: Cell) {
        change(as: .inspector) { open in
            open.mark = Mark(start: open.mark?.start ?? cell, end: cell)
            open.saveFailed = false
        }
    }

    func cancelMark() {
        change(as: .inspector) { open in
            open.mark = nil
            open.saveFailed = false
        }
    }

    func confirmMark() {
        guard let mark = state.open?.mark else { return }
        savePortion(mark.portion)
    }

    func resetMark() {
        savePortion(nil)
    }

    private func savePortion(_ portion: Portion?) {
        if api != nil {
            guard var row = state.open?.record else { return }
            row.portion = portion
            submit(.inspector, row)
            return
        }
        change(as: .inspector) { open in
            do {
                try store.savePortion(portion, for: open.record.id)
                open.record.portion = portion
                open.mark = nil
                open.saveFailed = false
            } catch {
                open.saveFailed = true
            }
        }
    }

    // MARK: Writing a note. Only the reviewer can do this.

    func editNote(_ text: String) {
        change(as: .reviewer) { open in
            guard open.noteText != text else { return }
            open.noteText = text
            open.saveFailed = false
        }
    }

    func saveNote() {
        if api != nil {
            guard let open = state.open, open.noteChanged, !open.noteTooLong else { return }
            var row = open.record
            row.note = open.note
            submit(.reviewer, row)
            return
        }
        change(as: .reviewer) { open in
            guard open.noteChanged, !open.noteTooLong else { return }
            let note = open.note
            do {
                try store.saveNote(note, for: open.record.id)
                open.record.note = note
                open.noteText = note
                open.saveFailed = false
            } catch {
                open.saveFailed = true
            }
        }
    }

    /// Changes the open case, but only for the role that is allowed to.
    private func change(as role: DemoRole, _ edit: (inout OpenCase) -> Void) {
        guard !online.busy, !online.staleDraft, online.pending == nil, state.screen == .oneCase, state.role == role, var open = state.open else { return }
        edit(&open)
        if open != state.open { state.open = open; keep() }
        showSwitches()
    }

    /// Shows the failure switches as they really are: a used one has switched itself off.
    private func showSwitches() {
        if state.failsNextRead != failures.nextRead { state.failsNextRead = failures.nextRead }
        if state.failsNextSave != failures.nextSave { state.failsNextSave = failures.nextSave }
    }
}
