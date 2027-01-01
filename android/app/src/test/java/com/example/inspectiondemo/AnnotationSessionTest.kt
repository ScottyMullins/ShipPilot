package com.example.inspectiondemo

import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.ParcelCase
import com.example.inspectiondemo.domain.Portion
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

private class MemoryReceipts : ReceiptStore {
    val slots = mutableMapOf<String, String>()
    override fun find(key: String) = slots[key]?.let(Pending::decode)
    override fun reserve(key: String, pending: Pending) = slots.putIfAbsent(key, pending.encode()) == null
    override fun resolve(key: String, pending: Pending) = slots.remove(key, pending.encode())
}

private class SimulatedService : MobileService by OnlineApi() {
    var writes = 0
    var checks = 0
    var failure: String? = "NETWORK"
    var response: Verified? = null
    override fun save(item: CaseRecord, action: String, id: String): CaseRecord {
        writes++
        failure?.let { throw ServiceFailure(it) }
        return item.copy(version = "b".repeat(64))
    }

    override fun verify(item: CaseRecord, action: String, pending: Pending): Verified? {
        checks++
        return response
    }
}

class AnnotationSessionTest {
    private val store = MemoryReceipts()
    private val service = SimulatedService()
    private val session = AnnotationSession(service, store)
    private val item = CaseRecord(ParcelCase("sample", null, 0), note = "Case note",
        source = "SIM", oid = "1", cid = "2", stage = "OPEN", version = "a".repeat(64))
    private val saved = item.copy(version = "b".repeat(64))
    private val pending = Pending.create(item, "note")

    @Test fun lostResponseThenRestartOnlyVerifiesOriginal() {
        assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
        val restored = AnnotationSession(service, store)
        val command = restored.open("one", saved, "note")!!
        assertEquals(pending, command)
        assertFalse(store.slots.toString().contains(item.note))
        assertFalse(store.slots.toString().contains("one"))
        assertNull(restored.verify("one", saved, "note", command))
        assertThrows(ServiceFailure::class.java) {
            restored.submit("one", item, "note", Pending.create(item, "note"))
        }
        val latest = saved.copy(version = "c".repeat(64), note = "A later update")
        service.response = Verified(saved, latest)
        assertEquals(latest, restored.verify("one", saved, "note", command)?.current)
        assertEquals(1, service.writes)
        assertEquals(2, service.checks)
        assertNull(session.open("one", latest, "note"))
    }

    @Test fun aNewActorSourceCaseOrRoleCannotClaimAnOperation() {
        assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
        assertNull(session.open("two", item, "note"))
        assertNull(session.open("one", item.copy(source = "DESK"), "note"))
        assertNull(session.open("one", item.copy(oid = "7"), "note"))
        assertNull(session.open("one", item.copy(cid = "3"), "note"))
        assertNull(session.open("one", item, "mark"))
        assertThrows(IllegalArgumentException::class.java) { session.verify("two", item, "note", pending) }
        assertEquals(0, service.checks)
    }

    @Test fun wrongPayloadCannotBeConfirmed() {
        assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
        service.response = Verified(saved.copy(note = "Different"), saved)
        assertThrows(IllegalArgumentException::class.java) { session.verify("one", item, "note", pending) }
        assertEquals(pending, session.open("one", item, "note"))
    }

    @Test fun clearMarkAndRectangleAreDistinct() {
        val mark = item.copy(portion = Portion(0, 0, 3, 2))
        val command = Pending.create(mark, "mark")
        assertFalse(command.matches(saved, "mark"))
        assertFalse(command.matches(mark, "mark"))
        assertTrue(command.matches(mark.copy(note = "", version = saved.version), "mark"))
        assertFalse(command.matches(saved.copy(portion = Portion(0, 0, 1, 1)), "mark"))
    }

    @Test fun staleRejectionReleasesButAmbiguousFailureDoesNot() {
        service.failure = "CONFLICT"
        assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
        assertTrue(store.slots.isEmpty())
        service.failure = "UNAVAILABLE"
        assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
        assertEquals(pending, session.open("one", item, "note"))
    }

    @Test fun definiteHoldReleasesOnlyTheOriginalWrite() {
        for (reason in listOf("DOSSIER_HOLD", "RECONCILIATION_HOLD", "SWITCH_ISOLATED", "SWITCH_PAUSED")) {
            service.failure = failure(409, reason, annotation = true).code
            assertEquals("HOLD", service.failure)
            assertThrows(ServiceFailure::class.java) { session.submit("one", item, "note", pending) }
            assertNull(session.open("one", item, "note"))
        }
        assertEquals("UNAVAILABLE", failure(503, "SWITCH_PAUSED", annotation = true).code)
    }

    @Test fun malformedSlotFailsClosed() {
        for (encoded in listOf("", "a:b:c", pending.encode() + "x", pending.encode().substring(1))) {
            assertThrows(IllegalArgumentException::class.java) { Pending.decode(encoded) }
        }
    }

    @Test fun untrustedRepliesMustMatchEveryBinding() {
        val original = JSONObject().put("command_id", pending.id).put("base_version", pending.base)
            .put("action", "note").put("oid", item.oid).put("cid", item.cid).put("source", "SIM")
            .put("sent", JSONObject.NULL).put("returned", 0).put("version", saved.version)
            .put("note", saved.note).put("reference", "sample").put("stage", "OPEN")
        val current = JSONObject(original.toString())
        val doc = JSONObject().put("status", "CONFIRMED").put("receipt", original).put("current", current)
        assertEquals(Verified(saved, saved), verified(doc, item, "note", pending))
        for (field in listOf("command_id", "base_version", "version", "action", "source", "oid", "cid", "note")) {
            val changed = JSONObject(doc.toString())
            changed.getJSONObject("receipt").put(field, "wrong")
            assertThrows(IllegalArgumentException::class.java) { verified(changed, item, "note", pending) }
        }
        current.put("cid", "3")
        assertThrows(IllegalArgumentException::class.java) { verified(doc, item, "note", pending) }
        assertNull(verified(JSONObject().put("status", "PENDING"), item, "note", pending))
    }

    @Test fun compositionSelectionAndUndoPreserveConfirmedTextOnly() {
        for (word in listOf("你好", "かな", "안녕", "verified", "e\u0301")) {
            val original = OpenCase(item)
            var draft = original
            for (candidate in listOf("n", "ni", word)) {
                draft = draft.copy(editor = TextFieldValue(candidate, TextRange(candidate.length, 0),
                    composition = TextRange(0, candidate.length)))
                assertEquals(candidate, draft.editor.text)
                assertEquals(TextRange(candidate.length, 0), draft.editor.selection)
                assertFalse(draft.canSave)
            }
            val committed = draft.copy(editor = draft.editor.copy(composition = null))
            assertEquals(word, committed.note)
            assertTrue(committed.canSave)
            assertFalse(committed.copy(editor = original.editor).canSave)
            assertFalse(committed.copy(stale = true).canSave)
            assertFalse(committed.copy(pending = pending).canSave)
        }
    }

    @Test fun unicodeLimitsAreCodePointsAndNeverSplitASurrogate() {
        for (length in 499..501) {
            val note = "🙂".repeat(length - 4) + "\ne\u0301x"
            val draft = OpenCase(item, editor = TextFieldValue("  $note  "))
            assertEquals(length, draft.noteLength)
            assertEquals(length <= 500, draft.canSave)
            assertEquals(note, draft.note)
        }
        assertFalse(OpenCase(item, editor = TextFieldValue("text\uD800")).canSave)
    }

    @Test fun incompatibleServerDoesNotGetAWriteOrStrandTheJournal() {
        val legacy = object : MobileService by service, ReceiptProbe {
            override fun beforeWrite(item: CaseRecord, action: String, pending: Pending) {
                throw ServiceFailure("NO_RECEIPTS")
            }
        }
        val result = assertThrows(ServiceFailure::class.java) {
            AnnotationSession(legacy, store).submit("one", item, "note", pending)
        }
        assertEquals("NO_RECEIPTS", result.code)
        assertEquals(0, service.writes)
        assertTrue(store.slots.isEmpty())
    }

    @Test fun oldDraftRetainsOriginalIdAndCannotDisplaceANewerReservation() {
        val original = session.recover("one", item, "note", pending.id)
        assertEquals(pending, original)
        assertEquals(original, session.recover("one", item, "note", Pending.create(item, "note").id))
        assertNull(session.verify("one", item, "note", original))
        assertEquals(original, session.open("one", item, "note"))
        assertEquals(0, service.writes)
    }
}
