import XCTest
@testable import InspectionDemo

@MainActor
final class OnlineTests: XCTestCase {
    private let origin = "https://unit.example.org"
    private var row: [String: Any] {
        ["source": "DESK", "cid": "A+B&4", "oid": "o#5", "reference": "Ref", "version": String(repeating: "a", count: 64),
         "stage": "OPEN", "note": "", "sent": 0, "portion": [0, 0, 1, 1]]
    }
    private var cookie: String { "ship_session=" + String(repeating: "a", count: 43) }
    private func reply(_ req: URLRequest, _ json: [String: Any], _ status: Int = 200,
                       cookie: String? = nil, mime: String = "application/json") throws -> (Data, HTTPURLResponse) {
        var headers = ["Content-Type": mime]
        if let cookie { headers["Set-Cookie"] = cookie + "; Secure; HttpOnly" }
        let response = HTTPURLResponse(url: try XCTUnwrap(req.url), statusCode: status, httpVersion: nil, headerFields: headers)
        return (try JSONSerialization.data(withJSONObject: json), try XCTUnwrap(response))
    }

    private func makeAPI(_ call: @escaping OnlineAPI.Transport) async throws -> OnlineAPI {
        let api = OnlineAPI(origin: origin) { req in
            XCTAssertFalse(req.httpShouldHandleCookies)
            XCTAssertEqual(req.value(forHTTPHeaderField: "X-Active"), "1")
            XCTAssertEqual(req.value(forHTTPHeaderField: "X-Workbench"), "1")
            if req.url?.path == "/identity/login" {
                XCTAssertNil(req.value(forHTTPHeaderField: "Cookie"))
                XCTAssertEqual(req.value(forHTTPHeaderField: "Origin"), self.origin)
                return try self.reply(req, ["username": "test", "permissions": ["manage"], "must_change": false], cookie: self.cookie)
            }
            XCTAssertEqual(req.value(forHTTPHeaderField: "Cookie"), self.cookie)
            XCTAssertEqual(req.value(forHTTPHeaderField: "X-User"), "test")
            return try await call(req)
        }
        _ = try await api.authenticate(name: "test", password: "fixture")
        return api
    }

    func testRoleMatrixAndMandatoryChange() {
        for name in ["risk", "returns", "service", "manage", "shipping", "admin"] {
            let user = Operator(username: "op", permissions: [name], must_change: false)
            XCTAssertEqual(user.allows(.reviewer), ["risk", "manage", "service"].contains(name))
            XCTAssertEqual(user.allows(.inspector), ["returns", "manage"].contains(name))
            XCTAssertEqual(user.advice, ["risk", "manage"].contains(name))
            let locked = Operator(username: "op", permissions: [name], must_change: true)
            XCTAssertFalse(locked.allows(.reviewer) || locked.allows(.inspector) || locked.advice)
        }
    }

    func testRejectUnsafeOriginBeforeSending() async {
        for site in ["", "http://unit.example.org", "https://service.example.invalid", origin + "/path", origin + "@example.org"] {
            let api = OnlineAPI(origin: site) { _ in XCTFail("Unexpected request"); throw ServiceError.invalid }
            do { try await api.check(); XCTFail() } catch { XCTAssertEqual(error as? ServiceError, .configuration) }
        }
    }

    func testStatusHasNoCredentialsAndChecksHostedMode() async throws {
        for hosted in [true, false] {
            let api = OnlineAPI(origin: origin) { req in
                XCTAssertNil(req.httpBody)
                XCTAssertNil(req.value(forHTTPHeaderField: "Cookie"))
                return try self.reply(req, ["secure": true, "setup": false, "hosted": hosted, "user": NSNull()])
            }
            do { try await api.check(); XCTAssertTrue(hosted) } catch { XCTAssertFalse(hosted) }
        }
    }

    func testRejectRedirectHTMLAndBadCookie() async {
        for (code, mime, issue) in [(302, "application/json", ServiceError.unavailable), (200, "text/html", .unavailable),
                                   (200, "application/json", .expired), (429, "application/json", .locked)] {
            let api = OnlineAPI(origin: origin) { req in
                try self.reply(req, ["username": "op", "must_change": false, "permissions": []], code, cookie: "wrong", mime: mime)
            }
            do { _ = try await api.authenticate(name: "op", password: "fixture"); XCTFail() }
            catch { XCTAssertEqual(error as? ServiceError, issue) }
        }
    }

    func testReadAndEncoding() async throws {
        let api = try await makeAPI { req in
            let address = try XCTUnwrap(req.url?.absoluteString)
            XCTAssertTrue(address.contains("A%2BB%264"))
            if req.url?.path == "/mobile/v1/cases" {
                return try self.reply(req, ["source": "DESK", "page": 2, "total": 21, "size": 20, "items": [self.row]])
            }
            XCTAssertTrue(address.contains("o%235"))
            return try self.reply(req, self.row)
        }
        let (rows, count) = try await api.list("DESK", page: 2, search: "A+B&4")
        XCTAssertEqual(count, 21)
        let detail = try await api.detail(XCTUnwrap(rows.first?.remote))
        XCTAssertEqual(detail, rows.first)
        XCTAssertNil(detail.parcel.returnedGrams)
        XCTAssertEqual(detail.parcel.sentGrams, 0)
    }

    func testRejectDifferentCaseAndInvalidGrid() async throws {
        let api = try await makeAPI { req in try self.reply(req, self.row) }
        do { _ = try await api.detail(RemoteKey(source: "DESK", oid: "wrong", cid: "other")); XCTFail() }
        catch { XCTAssertEqual(error as? ServiceError, .unavailable) }
        for grid in [[0,0], [0,0,4,2], [0,2,1,0], [-1,0,1,1]] {
            var bad = row
            bad["portion"] = grid
            let wire = try JSONDecoder().decode(ServiceRow.self, from: JSONSerialization.data(withJSONObject: bad))
            XCTAssertThrowsError(try wire.checked(source: "DESK"))
        }
    }

    func testNoteLimitAndClearMark() throws {
        var item = try JSONDecoder().decode(ServiceRow.self, from: JSONSerialization.data(withJSONObject: row)).checked(source: "DESK")
        item.note = String(repeating: "🟩", count: 500)
        XCTAssertNoThrow(try Change(role: .reviewer, row: item).payload())
        item.note += "a"
        XCTAssertThrowsError(try Change(role: .reviewer, row: item).payload())
        item.portion = nil
        let payload = try Change(role: .inspector, row: item).payload()
        XCTAssertTrue(payload["portion"] is NSNull)
        XCTAssertNil(payload["note"])
    }

    private func settle(_ model: DemoModel) async throws {
        for _ in 0..<200 where model.online.busy { try await Task.sleep(nanoseconds: 5_000_000) }
        XCTAssertFalse(model.online.busy)
    }

    func testLostResponseRetriesIdenticalRequestAndDoesNotDuplicate() async throws {
        var requests = [Data]()
        let api = try await makeAPI { req in
            let body = try XCTUnwrap(req.httpBody)
            let fields = try XCTUnwrap(JSONSerialization.jsonObject(with: body) as? [String: Any])
            XCTAssertEqual(req.url?.path, "/mobile/v1/actions")
            XCTAssertEqual(req.value(forHTTPHeaderField: "Idempotency-Key"), fields["command_id"] as? String)
            XCTAssertEqual(fields["note"] as? String, "shared")
            XCTAssertNil(fields["portion"])
            requests.append(body)
            if requests.count == 1 { throw URLError(.timedOut) }
            var saved = self.row
            saved["version"] = String(repeating: "b", count: 64)
            saved["note"] = "shared"
            saved["replayed"] = true
            return try self.reply(req, saved)
        }
        let model = try editor(api)
        model.editNote(" shared ")
        model.saveNote()
        model.saveNote()
        try await settle(model)
        XCTAssertNotNil(model.online.pending)
        XCTAssertEqual(requests.count, 1)
        model.retryChange()
        try await settle(model)
        XCTAssertEqual(requests.count, 2)
        XCTAssertEqual(requests.first, requests.last)
        XCTAssertNil(model.online.pending)
        XCTAssertEqual(model.state.open?.record.note, "shared")
    }

    private func editor(_ api: OnlineAPI) throws -> DemoModel {
        let model = DemoModel(api: api)
        model.online.user = Operator(username: "test", permissions: ["manage"], must_change: false)
        model.state.screen = .oneCase
        model.state.role = .reviewer
        let wire = try JSONDecoder().decode(ServiceRow.self, from: JSONSerialization.data(withJSONObject: row))
        model.state.open = OpenCase(try wire.checked(source: "DESK"))
        return model
    }

    func testRotationInvalidatesOldCookieAndLogoutForgetsNewCookie() async throws {
        let fresh = "ship_session=" + String(repeating: "b", count: 43)
        var sent = [String]()
        let api = OnlineAPI(origin: origin) { req in
            sent.append(req.value(forHTTPHeaderField: "Cookie") ?? "")
            if req.url?.path == "/identity/logout" { throw URLError(.timedOut) }
            let first = req.url?.path == "/identity/login"
            return try self.reply(req, ["username": "test", "permissions": ["manage"], "must_change": first],
                                  cookie: first ? self.cookie : fresh)
        }
        let first = try await api.authenticate(name: "test", password: "fixture")
        XCTAssertTrue(first.must_change)
        let changed = try await api.authenticate(name: "test", password: "changed", current: "fixture")
        XCTAssertFalse(changed.must_change)
        do { try await api.logout(); XCTFail() } catch { XCTAssertTrue(error is URLError) }
        do { _ = try await api.list("SIM", page: 1, search: ""); XCTFail() }
        catch { XCTAssertEqual(error as? ServiceError, .expired) }
        XCTAssertEqual(sent, ["", cookie, fresh])
    }

    func testInspectorMarkUsesInclusiveBoundsAndReviewerGetsAdvice() async throws {
        let api = try await makeAPI { req in
            if req.url?.path == "/advice/state" {
                XCTAssertEqual(req.httpMethod, "GET")
                let job: [String: Any] = ["mode": "CLOUD", "phase": "DONE", "result": ["frames": [["confidence": "HIGH"]]]]
                return try self.reply(req, ["jobs": [job]])
            }
            let body = try XCTUnwrap(req.httpBody)
            let fields = try XCTUnwrap(JSONSerialization.jsonObject(with: body) as? [String: Any])
            XCTAssertEqual(fields["portion"] as? [Int], [0, 0, 3, 2])
            XCTAssertNil(fields["note"])
            var saved = self.row
            saved["portion"] = [0, 0, 3, 2]
            saved["version"] = String(repeating: "b", count: 64)
            saved["replayed"] = false
            return try self.reply(req, saved)
        }
        let model = try editor(api)
        model.state.role = .inspector
        model.startMark(Cell(column: 3, row: 2))
        model.extendMark(Cell(column: 0, row: 0))
        model.confirmMark()
        try await settle(model)
        XCTAssertEqual(model.state.open?.record.portion, .whole)
        model.showAdvice()
        XCTAssertNil(model.online.advice)
        model.state.role = .reviewer
        model.showAdvice()
        try await settle(model)
        XCTAssertTrue(model.online.advice?.contains("HIGH") == true)
    }

    func testConflictKeepsDraftExpiryClearsSession() async throws {
        for code in [409, 401] {
            let api = try await makeAPI { req in try self.reply(req, [:], code) }
            let model = try editor(api)
            model.editNote("draft")
            model.saveNote()
            try await settle(model)
            XCTAssertNil(model.online.pending)
            if code == 409 {
                XCTAssertEqual(model.online.error, .conflict)
                XCTAssertEqual(model.state.open?.noteText, "draft")
                XCTAssertEqual(model.state.open?.record.note, "")
            } else {
                XCTAssertEqual(model.online.error, .expired)
                XCTAssertNil(model.online.user)
                XCTAssertNil(model.state.open)
            }
        }
    }
}
