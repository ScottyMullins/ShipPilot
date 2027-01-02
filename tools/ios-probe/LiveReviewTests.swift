import XCTest
@testable import InspectionDemo

final class LiveReviewTests: XCTestCase {
    @MainActor
    func testTemporaryReviewer() async {
        let env = ProcessInfo.processInfo.environment
        guard let user = env["QA_LOGIN"], user.hasPrefix("qanet2502"),
              let secret = env["QA_PASS"], !secret.isEmpty
        else { return XCTFail("NETCHECK missing isolated test identity") }
        let client = OnlineAPI()
        var stage = "login"
        do {
            let initial = try await client.authenticate(name: user, password: secret)
            guard initial.username == user, initial.must_change, initial.permissions == ["risk"] else {
                try await client.logout()
                return XCTFail("NETCHECK unexpected initial role")
            }
            stage = "rotate"
            let fresh = UUID().uuidString
            let reviewer = try await client.authenticate(name: user, password: fresh, current: secret)
            guard reviewer.allows(.reviewer), !reviewer.allows(.inspector) else {
                try await client.logout()
                return XCTFail("NETCHECK unexpected permissions")
            }
            stage = "page"
            let (first, total) = try await client.list("SIM", page: 1, search: "")
            guard total == 10_000, first.count == 20 else {
                try await client.logout()
                return XCTFail("NETCHECK unexpected simulation size")
            }
            stage = "search"
            let (rows, matches) = try await client.list("SIM", page: 1, search: "MA-00000251")
            guard matches == 1, rows.count == 1, let key = rows[0].remote, key.source == "SIM", key.cid == "251" else {
                try await client.logout()
                return XCTFail("NETCHECK wrong simulation record")
            }
            stage = "read"
            var row = try await client.detail(key)
            guard row.portion != nil,
                  row.note == "ShipPilot QA 2.5.0 RC - shared review" else {
                try await client.logout()
                return XCTFail("NETCHECK initial review differs")
            }
            stage = "save"
            row.note = "ShipPilot QA 2.5.0 RC - iOS verified"
            let destination = try XCTUnwrap(client.businessURL)
            let base = try XCTUnwrap(Bundle.main.object(forInfoDictionaryKey: "ShipPilotOrigin") as? String)
            XCTAssertTrue(destination.absoluteString == base + "/?business=1")
            let change = Change(role: .reviewer, row: row)
            let saved = try await client.save(change)
            stage = "replay"
            let replay = try await client.save(change)
            XCTAssertTrue(saved.version == replay.version && saved.note == replay.note)
            stage = "logout"
            try await client.logout()
            do {
                _ = try await client.detail(key)
                XCTFail("NETCHECK session survived logout")
            } catch ServiceError.expired {}
            stage = "login again"
            _ = try await client.authenticate(name: user, password: fresh)
            stage = "read back"
            let latest = try await client.detail(key)
            XCTAssertTrue(latest.version == saved.version && latest.note == row.note && latest.portion == row.portion)
            try await client.logout()
            print("NETCHECK reviewer passed rotation role paging search peer-mark save replay logout readback")
        } catch {
            try? await client.logout()
            if let failure = error as? ServiceError {
                XCTFail("NETCHECK \(stage) failed \(failure)")
            } else {
                let e = error as NSError
                XCTFail("NETCHECK \(stage) failed \(e.domain) code \(e.code)")
            }
        }
    }
}
