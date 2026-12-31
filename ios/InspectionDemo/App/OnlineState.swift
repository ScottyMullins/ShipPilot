import Foundation

struct OnlineState {
    var user: Operator?
    var source = "SIM"
    var page = 1
    var total = 0
    var busy = false
    var error: ServiceError?
    var connected = false
    var pending: Change?
    var advice: String?
    var signedOutLocally = false
    var storageIssue = false
    var recovered = false
    var staleDraft = false

    mutating func resetList() {
        page = 1
        total = 0
        error = nil
        pending = nil
        staleDraft = false
        recovered = false
        advice = nil
    }
}

extension DemoModel {
    // Serialize navigation, writes and account transitions. Never enqueue a disconnected write.
    private func perform(_ action: @escaping (OnlineAPI) async throws -> Void) {
        guard let api, !online.busy else { return }
        online.busy = true
        online.error = nil
        online.signedOutLocally = false
        Task {
            defer { online.busy = false }
            do { try await action(api) }
            catch {
                let issue = error as? ServiceError ?? .unavailable
                if issue == .expired {
                    api.forget()
                    state = DemoState()
                    online = OnlineState()
                }
                online.connected = false
                online.error = issue
            }
        }
    }

    func checkConnection() {
        guard online.user == nil else { return }
        perform { service in
            try await service.check()
            self.online.connected = true
        }
    }

    func signIn(name: String, password: String, current: String?) {
        guard !password.isEmpty, (current == nil ? online.user == nil : online.user?.must_change == true) else { return }
        perform { service in
            if current == nil { try await service.check() }
            let user = try await service.authenticate(name: name, password: password, current: current)
            self.state = DemoState()
            self.online = OnlineState(user: user)
        }
    }

    func signOut() {
        guard state.screen == .start, online.user != nil else { return }
        perform { service in
            self.state = DemoState()
            self.online = OnlineState(busy: true)
            do { try await service.logout() }
            catch { self.online.signedOutLocally = true }
        }
    }

    func enter(_ role: DemoRole) {
        guard state.screen == .start, !online.busy, online.user?.allows(role) == true else { return }
        state = DemoState(screen: .cases, role: role)
        online.resetList()
        fetchPage(1)
    }

    func fetchPage(_ page: Int) {
        guard state.screen == .cases, !online.busy, let role = state.role,
              online.user?.allows(role) == true else { return }
        state.cases = []
        online.page = page
        let source = online.source
        let query = state.query.trimmingCharacters(in: .whitespacesAndNewlines)
        perform { service in
            let (rows, count) = try await service.list(source, page: page, search: query)
            self.state.cases = rows
            self.online.total = count
        }
    }

    func fetchDetail(_ id: String) {
        guard state.screen == .cases, let key = state.cases.first(where: { $0.id == id })?.remote else { return }
        perform { service in
            let row = try await service.detail(key)
            self.state.open = OpenCase(row)
            self.state.screen = .oneCase
            self.recover(row)
        }
    }

    func submit(_ role: DemoRole, _ row: CaseRecord) {
        guard !online.busy, state.screen == .oneCase, state.role == role, online.user?.allows(role) == true,
              state.open?.record.remote == row.remote, state.open?.record.version == row.version else { return }
        guard !online.staleDraft else { online.error = .conflict; return }
        if let previous = online.pending {
            guard previous.role == role && previous.row == row else { return }
        } else {
            online.pending = Change(role: role, row: row)
        }
        retryChange()
    }

    func retryChange() {
        guard !online.busy, !online.staleDraft, let change = online.pending, state.role == change.role,
              online.user?.allows(change.role) == true, state.open?.record.remote == change.row.remote else { return }
        keep(change)
        guard !online.storageIssue else { return }
        perform { service in
            do {
                let saved = try await service.save(change)
                self.keep(discard: true)
                self.online.recovered = false
                self.state.open = OpenCase(saved)
                self.online.pending = nil
            } catch {
                if let failure = error as? ServiceError, failure != .unavailable { self.online.pending = nil }
                throw error
            }
        }
    }

    func showAdvice() {
        guard state.role == .reviewer, online.user?.advice == true, online.pending == nil,
              let key = state.open?.record.remote else { return }
        perform { service in
            self.online.advice = nil
            let value = try await service.advice(key)
            self.online.advice = value
        }
    }
}
