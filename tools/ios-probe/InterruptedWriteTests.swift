extension OnlineTests {
    func testRestartAndReplayAfterTimeout() async throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        var ids = [String]()
        let api = try await makeAPI { request in
            ids.append(try XCTUnwrap(request.value(forHTTPHeaderField: "Idempotency-Key")))
            if ids.count == 1 { throw URLError(.networkConnectionLost) }
            var saved = self.row
            saved["note"] = "sample"
            saved["version"] = String(repeating: "b", count: 64)
            saved["replayed"] = true
            return try self.reply(request, saved)
        }
        let first = try editor(api)
        first.vault = DraftVault(root: dir)
        first.editNote("sample")
        first.saveNote()
        first.saveNote()
        try await settle(first)
        XCTAssertEqual(ids.count, 1)
        let reopened = try editor(api)
        reopened.vault = DraftVault(root: dir)
        let base = try XCTUnwrap(reopened.state.open?.record)
        reopened.recover(base)
        XCTAssertTrue(reopened.online.recovered)
        XCTAssertEqual(ids.count, 1)
        XCTAssertEqual(reopened.online.pending?.id, ids.first)
        reopened.retryChange()
        try await settle(reopened)
        XCTAssertTrue(ids.count == 2 && ids.first == ids.last)
        XCTAssertNil(reopened.online.pending)
        XCTAssertEqual(reopened.state.open?.record.note, "sample")
        reopened.recover(base)
        XCTAssertFalse(reopened.online.recovered)
    }

    func testStaleDraftCannotBeResubmitted() async throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let api = try await makeAPI { _ in
            XCTFail("unexpected outbound write")
            throw URLError(.networkConnectionLost)
        }
        let editor1 = try editor(api)
        editor1.vault = DraftVault(root: dir)
        editor1.editNote("draft")
        var latest = row
        latest["version"] = String(repeating: "d", count: 64)
        latest["note"] = "another reviewer"
        let wire = try JSONDecoder().decode(ServiceRow.self, from: JSONSerialization.data(withJSONObject: latest))
        let newer = try wire.checked(source: "DESK")
        let editor2 = try editor(api)
        editor2.state.open = OpenCase(newer)
        editor2.vault = DraftVault(root: dir)
        editor2.recover(newer)
        XCTAssertEqual(editor2.state.open?.noteText, "draft")
        XCTAssertEqual(editor2.state.open?.record.note, "another reviewer")
        XCTAssertEqual(editor2.online.error, .conflict)
        editor2.online.error = nil
        editor2.saveNote()
        try await settle(editor2)
        XCTAssertEqual(editor2.online.error, .conflict)
        XCTAssertNil(editor2.online.pending)
    }
}
