import Foundation

extension DemoModel {
    func monitor() async {
        guard api != nil else { return }
        while !Task.isCancelled {
            let start = ProcessInfo.processInfo.systemUptime
            var issue: TextKey?
            do { try await OnlineAPI().check() }
            catch { issue = Connectivity.diagnosis(error) }
            guard !Task.isCancelled else { return }
            let recovered = link.failures > 0 && issue == nil
            link.observe(issue, ms: Int((ProcessInfo.processInfo.systemUptime - start) * 1000))
            if recovered, state.screen == .cases, !online.busy, online.error == .unavailable,
               state.cases.isEmpty, online.pending == nil { fetchPage(online.page) }
            do { try await Task.sleep(nanoseconds: link.pause + UInt64.random(in: 0...350_000_000)) }
            catch { return }
        }
    }

    private var scope: [String]? {
        guard let name = online.user?.username, let key = state.open?.record.remote,
              let role = state.role, online.user?.allows(role) == true else { return nil }
        return [Bundle.main.object(forInfoDictionaryKey: "ShipPilotOrigin") as? String ?? "",
                name,role == .reviewer ? "review" : "mark",key.source,key.oid,key.cid]
    }
    func keep(_ change: Change? = nil, discard: Bool = false) {
        guard let vault, let scope, let open = state.open else { return }
        var edit: LocalEdit?
        if !discard, change != nil || open.mark != nil || open.noteChanged {
            let mark = change == nil ? open.mark?.portion : change?.row.portion
            edit = LocalEdit(version: open.record.version, command: change?.id,
                             note: state.role == .reviewer ? open.noteText : "", portion: mark)
        }
        do { try vault.save(edit, scope: scope); online.storageIssue = false }
        catch { online.storageIssue = true }
    }
    func recover(_ original: CaseRecord) {
        online.recovered = false
        online.staleDraft = false
        online.storageIssue = false
        guard let scope, let role = state.role, let vault else { return }
        do {
            guard let draft = try vault.load(scope: scope) else { return }
            var row = original
            if role == .inspector { row.portion = draft.portion }
            else { row.note = draft.note.trimmingCharacters(in: .whitespacesAndNewlines) }
            if row == original { keep(discard: true); return }
            var open = OpenCase(original)
            if role == .reviewer { open.noteText = draft.note }
            if role == .inspector, let area = draft.portion {
                open.mark = Mark(start: Cell(column: area.left, row: area.top), end: Cell(column: area.right, row: area.bottom))
            }
            if draft.version != original.version {
                online.staleDraft = true
                online.error = .conflict
            } else if let id = draft.command, UUID(uuidString: id) != nil {
                online.pending = Change(role: role, row: row, id: id)
            }
            state.open = open
            online.recovered = true
        } catch { online.storageIssue = true }
    }
}
