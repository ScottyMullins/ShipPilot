import Foundation

enum ServiceError: Error, Equatable {
    case configuration, unavailable, login, locked, password, expired, denied, conflict, invalid
}

struct Operator: Decodable {
    let username: String
    let permissions: [String]
    let must_change: Bool

    func allows(_ role: DemoRole) -> Bool {
        let required = role == .inspector ? ["manage", "returns"] : ["manage", "risk", "service"]
        return !must_change && !Set(permissions).isDisjoint(with: required)
    }

    var advice: Bool { !must_change && (permissions.contains("risk") || permissions.contains("manage")) }
}

struct RemoteKey: Equatable, Hashable {
    let source: String
    let oid: String
    let cid: String

    var id: String { "\(source)/\(oid.utf8.count):\(oid)/\(cid)" }
    var fields: [String: String] { ["source": source, "oid": oid, "cid": cid] }
}

struct ServiceRow: Decodable {
    let source, oid, cid, version, reference, stage, note: String
    let sent, returned: Int?
    let portion: [Int]?
    let replayed: Bool?

    func checked(source expected: String) throws -> CaseRecord {
        guard source == expected, ["SIM", "DESK"].contains(source),
              [oid, cid].allSatisfy({ (1...128).contains($0.unicodeScalars.count) }),
              !reference.isEmpty, note.unicodeScalars.count <= 500,
              version.count == 64, version.allSatisfy({ "0123456789abcdef".contains($0) }),
              [sent, returned].compactMap({ $0 }).allSatisfy({ (0...999999999).contains($0) })
        else { throw ServiceError.unavailable }
        var row = CaseRecord(parcel: ParcelCase(reference: reference, sentGrams: sent, returnedGrams: returned))
        row.remote = RemoteKey(source: source, oid: oid, cid: cid)
        row.version = version
        row.stage = stage
        row.note = note
        if let p = portion {
            guard p.count == 4, 0 <= p[0], p[0] <= p[2], p[2] < PictureGrid.columns,
                  0 <= p[1], p[1] <= p[3], p[3] < PictureGrid.rows else { throw ServiceError.unavailable }
            row.portion = Portion(left: p[0], top: p[1], right: p[2], bottom: p[3])
        }
        return row
    }
}

struct Change: Equatable {
    let role: DemoRole
    let row: CaseRecord
    let id: String

    init(role: DemoRole, row: CaseRecord, id: String = UUID().uuidString.lowercased()) {
        self.role = role
        self.row = row
        self.id = id
    }

    func payload() throws -> [String: Any] {
        guard let key = row.remote else { throw ServiceError.invalid }
        var body: [String: Any] = key.fields
        body["command_id"] = id
        body["version"] = row.version
        switch role {
        case .inspector:
            body["action"] = "mark"
            if let p = row.portion { body["portion"] = [p.left, p.top, p.right, p.bottom] }
            else { body["portion"] = NSNull() }
        case .reviewer:
            guard row.note.unicodeScalars.count <= 500 else { throw ServiceError.invalid }
            body["action"] = "note"
            body["note"] = row.note
        }
        return body
    }
}

private final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

@MainActor
final class OnlineAPI {
    typealias Transport = (URLRequest) async throws -> (Data, HTTPURLResponse)
    private let origin: String
    private let send: Transport
    private var session: (name: String, cookie: String)?
    private static let limit = 2_097_152

    init(origin: String = Bundle.main.object(forInfoDictionaryKey: "ShipPilotOrigin") as? String ?? "",
         transport: Transport? = nil) {
        self.origin = origin
        let config = URLSessionConfiguration.ephemeral
        config.httpShouldSetCookies = false
        config.httpCookieStorage = nil
        config.urlCache = nil
        config.urlCredentialStorage = nil
        config.timeoutIntervalForRequest = 20
        config.timeoutIntervalForResource = 35
        let client = URLSession(configuration: config)
        send = transport ?? { request in
            let (bytes, response) = try await client.bytes(for: request, delegate: NoRedirect())
            guard let http = response as? HTTPURLResponse, http.expectedContentLength <= Self.limit
            else { throw ServiceError.unavailable }
            var data = Data()
            for try await byte in bytes {
                guard data.count < Self.limit else { throw ServiceError.unavailable }
                data.append(byte)
            }
            return (data, http)
        }
    }

    var businessURL: URL? {
        guard origin.range(of: #"^https://[a-z0-9.-]+\.[a-z]{2,63}$"#, options: .regularExpression) != nil,
              !origin.hasSuffix(".invalid") else { return nil }
        return URL(string: origin + "/?business=1")
    }

    func forget() { session = nil }

    private func exchange(_ request: URLRequest, retry: Bool) async throws -> (Data, HTTPURLResponse) {
        var attempt = 0
        while true {
            try Task.checkCancellation()
            do {
                let result = try await send(request)
                guard retry, attempt < 2, [502,503,504].contains(result.1.statusCode),
                      result.1.value(forHTTPHeaderField: "Retry-After") == nil else { return result }
            } catch {
                guard retry, attempt < 2, Connectivity.transient(error) else { throw error }
            }
            try await Task.sleep(nanoseconds: UInt64(450_000_000 << attempt) + UInt64.random(in: 0...200_000_000))
            attempt += 1
        }
    }

    private struct ErrorBody: Decodable { let code: String? }

    private func request<T: Decodable>(_ path: String, query: [String: String] = [:],
                                       body: [String: Any]? = nil, command: String? = nil,
                                       as type: T.Type) async throws -> (T, HTTPURLResponse) {
        guard origin.range(of: #"^https://[a-z0-9.-]+\.[a-z]{2,63}$"#, options: .regularExpression) != nil,
              !origin.hasSuffix(".invalid"), var url = URLComponents(string: origin + path)
        else { throw ServiceError.configuration }
        if !query.isEmpty {
            url.queryItems = query.sorted { $0.key < $1.key }.map { URLQueryItem(name: $0.key, value: $0.value) }
            url.percentEncodedQuery = url.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")
        }
        guard let endpoint = url.url else { throw ServiceError.invalid }
        var req = URLRequest(url: endpoint, cachePolicy: .reloadIgnoringLocalCacheData)
        req.httpShouldHandleCookies = false
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        if path == "/identity/status" { req.setValue("ios", forHTTPHeaderField: "X-Link-Client") }
        else { req.setValue("1", forHTTPHeaderField: "X-Active") }
        req.setValue("1", forHTTPHeaderField: "X-Workbench")
        if let session {
            req.setValue(session.cookie, forHTTPHeaderField: "Cookie")
            req.setValue(session.name, forHTTPHeaderField: "X-User")
        } else if !["/identity/status", "/identity/login"].contains(path) { throw ServiceError.expired }
        if let body {
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.setValue(origin, forHTTPHeaderField: "Origin")
            req.setValue(command, forHTTPHeaderField: "Idempotency-Key")
            req.httpBody = try JSONSerialization.data(withJSONObject: body, options: [.sortedKeys])
        }
        let (data, http) = try await exchange(req, retry: body == nil && path != "/identity/status")
        guard data.count <= Self.limit, http.url == endpoint else { throw ServiceError.unavailable }
        let decoder = JSONDecoder()
        guard (200...299).contains(http.statusCode) else {
            let code = (try? decoder.decode(ErrorBody.self, from: data))?.code ?? ""
            if http.statusCode == 429 || code == "ACCOUNT_LOCKED" { throw ServiceError.locked }
            if code == "INVALID_LOGIN" || (http.statusCode == 401 && path == "/identity/login") { throw ServiceError.login }
            if code == "CURRENT_PASSWORD" || (code.hasPrefix("PASSWORD_") && code != "PASSWORD_CHANGE_REQUIRED") {
                throw ServiceError.password
            }
            if http.statusCode == 401 || code == "PASSWORD_CHANGE_REQUIRED" {
                forget()
                throw ServiceError.expired
            }
            if http.statusCode == 403 { throw ServiceError.denied }
            if http.statusCode == 409 { throw ServiceError.conflict }
            if [400, 422].contains(http.statusCode) { throw ServiceError.invalid }
            throw ServiceError.unavailable
        }
        guard http.mimeType == "application/json" else { throw ServiceError.unavailable }
        return (try decoder.decode(type, from: data), http)
    }

    private struct Status: Decodable { let secure, hosted, setup: Bool; let user: Operator? }
    func check() async throws {
        guard session == nil else { throw ServiceError.denied }
        let (status, _) = try await request("/identity/status", as: Status.self)
        guard status.secure, status.hosted, !status.setup, status.user == nil else { throw ServiceError.unavailable }
    }

    func authenticate(name: String, password: String, current: String? = nil) async throws -> Operator {
        if current == nil { forget() }
        let path = current == nil ? "/identity/login" : "/identity/password"
        var fields = ["password": password]
        if let current { fields["current"] = current } else { fields["username"] = name }
        let (user, http) = try await request(path, body: fields, as: Operator.self)
        guard !user.username.isEmpty, user.username.rangeOfCharacter(from: .controlCharacters) == nil,
              current == nil || user.username == session?.name,
              let value = http.value(forHTTPHeaderField: "Set-Cookie"),
              let cookie = value.split(separator: ";").first.map(String.init),
              cookie.range(of: #"^ship_[A-Za-z0-9_]+=[A-Za-z0-9_-]{43}$"#, options: .regularExpression) != nil
        else { forget(); throw ServiceError.expired }
        session = (user.username, cookie)
        return user
    }

    private struct Empty: Decodable {}
    func logout() async throws {
        defer { forget() }
        _ = try await request("/identity/logout", body: [:], as: Empty.self)
    }

    private struct Batch: Decodable { let source: String; let page, total, size: Int; let items: [ServiceRow] }
    func list(_ source: String, page: Int, search: String) async throws -> ([CaseRecord], Int) {
        guard (1...999999).contains(page), search.unicodeScalars.count <= 128 else { throw ServiceError.invalid }
        let q = ["source": source, "page": String(page), "q": search]
        let (batch, _) = try await request("/mobile/v1/cases", query: q, as: Batch.self)
        let rows = try batch.items.map { try $0.checked(source: source) }
        guard batch.page == page, batch.source == source, batch.size == 20, batch.total >= 0,
              rows.count <= 20, rows.count <= batch.total, Set(rows.map(\.id)).count == rows.count
        else { throw ServiceError.unavailable }
        return (rows, batch.total)
    }

    func detail(_ key: RemoteKey) async throws -> CaseRecord {
        let (wire, _) = try await request("/mobile/v1/case", query: key.fields, as: ServiceRow.self)
        let result = try wire.checked(source: key.source)
        guard result.remote == key else { throw ServiceError.unavailable }
        return result
    }

    func save(_ change: Change) async throws -> CaseRecord {
        let (wire, _) = try await request("/mobile/v1/actions", body: change.payload(), command: change.id, as: ServiceRow.self)
        let result = try wire.checked(source: change.row.remote?.source ?? "")
        guard result.remote == change.row.remote, wire.replayed != nil, result.version != change.row.version,
              change.role == .reviewer ? result.note == change.row.note : result.portion == change.row.portion
        else { throw ServiceError.unavailable }
        return result
    }

    struct Advice: Decodable {
        struct Frame: Decodable { let product, quality, defect, confidence: String? }
        struct Result: Decodable { let frames: [Frame]? }
        struct Job: Decodable { let phase: String; let mode: String?; let result: Result? }
        let jobs: [Job]
    }
    func advice(_ key: RemoteKey) async throws -> String {
        let (data, _) = try await request("/advice/state", query: key.fields, as: Advice.self)
        guard let job = data.jobs.first(where: { $0.phase == "DONE" && $0.result?.frames != nil }),
              let frames = job.result?.frames, !frames.isEmpty else { return "" }
        return (job.mode == "CLOUD" ? "CLOUD" : "SIM") + "\n" + frames.enumerated().map { i, frame in
            "#\(i + 1)  " + [frame.product, frame.quality, frame.defect, frame.confidence]
                .map { $0 ?? "—" }.joined(separator: " · ")
        }.joined(separator: "\n")
    }
}
