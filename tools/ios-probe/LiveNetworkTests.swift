import XCTest
@testable import InspectionDemo

final class LiveNetworkTests: XCTestCase {
    @MainActor
    func testNativeSession() async {
        for i in 1...3 {
            do {
                try await OnlineAPI().check()
                print("NETCHECK native attempt \(i) verified")
            } catch {
                let e = error as NSError
                XCTFail("NETCHECK attempt \(i) failed \(e.domain) code \(e.code)")
            }
        }
    }

    @MainActor
    func testAnonymousCaseBoundary() async {
        guard let origin = Bundle.main.object(forInfoDictionaryKey: "ShipPilotOrigin") as? String,
              let url = URL(string: origin + "/mobile/v1/cases?source=SIM&page=1")
        else { return XCTFail("NETCHECK missing origin") }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpCookieStorage = nil
        configuration.urlCredentialStorage = nil
        configuration.urlCache = nil
        configuration.timeoutIntervalForResource = 35
        let client = URLSession(configuration: configuration)
        defer { client.invalidateAndCancel() }
        do {
            var req = URLRequest(url: url)
            req.setValue("1", forHTTPHeaderField: "X-Workbench")
            req.setValue("1", forHTTPHeaderField: "X-Active")
            let (_, response) = try await client.data(for: req)
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            print("NETCHECK anonymous HTTP \(status)")
            XCTAssertTrue(response.url == url)
            XCTAssertEqual(status, 401)
        } catch {
            let e = error as NSError
            XCTFail("NETCHECK boundary \(e.domain) code \(e.code)")
        }
    }
}
