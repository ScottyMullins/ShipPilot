import Foundation
import XCTest
@testable import InspectionDemo

@MainActor
final class ConnectivityTests: XCTestCase {
    func testHeartbeatIsBoundedAndResets() {
        var link = Connectivity()
        for _ in 0..<200 { link.observe(.linkLost, ms: 45) }
        XCTAssertEqual(link.pause, 60_000_000_000)
        link.observe(nil, ms: 2100)
        XCTAssertEqual(link.label, .linkSlow)
        XCTAssertEqual(link.failures, 0)
        link.observe(nil, ms: 23)
        XCTAssertEqual(link.label, .linkUp)
        XCTAssertEqual(link.attempted, 202)
        XCTAssertEqual(link.successful, 2)
    }

    func testTrustErrorsCannotRetry() {
        for code in [URLError.Code.secureConnectionFailed, .serverCertificateUntrusted,
                     .serverCertificateHasBadDate, .appTransportSecurityRequiresSecureConnection] {
            XCTAssertFalse(Connectivity.transient(URLError(code)))
            XCTAssertEqual(Connectivity.diagnosis(URLError(code)), .linkTLS)
        }
        XCTAssertTrue(Connectivity.transient(URLError(.timedOut)))
        XCTAssertEqual(Connectivity.diagnosis(URLError(.dnsLookupFailed)), .linkDNS)
    }

    func testRecoveryRequiresMatchingAccountRoleAndSubject() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let vault = DraftVault(root: root)
        let scope = ["origin","u","review","SIM","a/b","c"]
        var edit = LocalEdit(version: "A", command: UUID().uuidString, note: "draft", portion: .whole)
        try vault.save(edit, scope: scope)
        let reopened = DraftVault(root: root)
        XCTAssertEqual(try reopened.load(scope: scope)?.note, "draft")
        XCTAssertEqual(try reopened.load(scope: scope)?.command, edit.command)
        XCTAssertEqual(try reopened.load(scope: scope)?.portion, Portion.whole)
        for index in scope.indices {
            var other = scope
            other[index] += "x"
            XCTAssertNil(try reopened.load(scope: other))
        }
        edit.created = Date(timeIntervalSinceNow: -DraftVault.lifetime - 1)
        try vault.save(edit, scope: scope)
        XCTAssertNil(try reopened.load(scope: scope))
        try vault.save(edit, scope: scope)
        try Data([0]).write(to: vault.file(scope))
        XCTAssertThrowsError(try reopened.load(scope: scope))
    }

    func testRetryUsesSameReadAndNeverReplaysLogin() async throws {
        var reads = 0
        var logins = 0
        let api = OnlineAPI(origin: "https://unit.example.org") { req in
            let url = try XCTUnwrap(req.url)
            if req.httpMethod == "POST" {
                logins += 1
                let response = try XCTUnwrap(HTTPURLResponse(url: url, statusCode: 200,
                    httpVersion: nil, headerFields: ["Content-Type":"application/json",
                    "Set-Cookie":"ship_session=" + String(repeating: "a", count: 43) + "; Secure; HttpOnly"]))
                let json: [String:Any] = ["username":"test","permissions":["risk"],"must_change":false]
                return (try JSONSerialization.data(withJSONObject: json), response)
            }
            reads += 1
            if reads == 1 { throw URLError(.networkConnectionLost) }
            let response = try XCTUnwrap(HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil,
                                                          headerFields: ["Content-Type":"application/json"]))
            let json: [String:Any] = ["page":1, "size":20, "total":0, "source":"SIM", "items":[]]
            return (try JSONSerialization.data(withJSONObject: json), response)
        }
        _ = try await api.authenticate(name: "test", password: "fixture")
        let result = try await api.list("SIM", page: 1, search: "")
        XCTAssertEqual(result.1, 0)
        XCTAssertEqual(logins, 1)
        XCTAssertEqual(reads, 2)
    }
}
