package com.example.inspectiondemo

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.ParcelCase
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import java.util.UUID

/** No networking. This exercises the Android main thread, real preferences and ViewModel lifecycle. */
class RecoveryTest {
    @get:Rule val app = createAndroidComposeRule<MainActivity>()
    private val actor = "fixture-" + UUID.randomUUID()
    private val operator = Operator(actor, false, setOf(DemoRole.Reviewer), false)
    private val sample = CaseRecord(ParcelCase("Shared", null, null),
        oid = "1", cid = "1", version = "a".repeat(64))
    private val other = sample.copy(cid = "2")
    private val fixture = object : MobileService by OnlineApi() {
        var resumed = operator
        var current = sample
        var writes = 0
        var checks = 0
        var problem: String? = null
        var committed: CaseRecord? = null
        override fun login(name: String, password: String) = operator
        override fun resume(): Operator {
            problem?.let { throw ServiceFailure(it) }
            return resumed
        }
        override fun list(source: String, page: Int, query: String) = Batch(listOf(current, other), 2, 1, 20)
        override fun detail(item: CaseRecord) = if (item.cid == "1") current else other
        override fun save(item: CaseRecord, action: String, id: String): CaseRecord {
            writes++
            committed = item.copy(version = "b".repeat(64))
            current = committed!!
            throw ServiceFailure("NETWORK")
        }
        override fun verify(item: CaseRecord, action: String, pending: Pending): Verified {
            checks++
            return Verified(committed!!, current)
        }
    }
    private var model = DemoViewModel(fixture)

    private fun step(call: () -> Unit) {
        app.runOnIdle(call)
        // Observe the result after the main thread has applied the entire request callback.
        app.waitUntil(8000) { app.runOnUiThread { !model.state.busy } }
    }

    private fun open() {
        step { model.login(actor, "fixture") }
        step { model.chooseRole(DemoRole.Reviewer) }
        step { model.openCase(model.state.cases.first()) }
        assertEquals("1", model.state.open?.record?.cid)
    }

    @Test fun interruptionAndAccountRevocationRequireNewAuthorization() {
        open()
        val owner = model.state.open!!.owner
        step { model.editNote(owner, TextFieldValue("Unsent")) }
        step { model.background() }
        assertTrue(model.state.locked)
        fixture.problem = "NETWORK"
        step { model.foreground() }
        assertTrue(model.state.locked && model.state.resumeFailed)
        fixture.problem = null
        step { model.foreground() }
        assertFalse(model.state.locked)
        assertEquals("Unsent", model.state.open?.note)
        step { model.background() }
        fixture.current = sample.copy(version = "b".repeat(64))
        step { model.foreground() }
        assertTrue(model.state.open!!.stale)
        step { model.saveNote(owner) }
        assertEquals(0, fixture.writes)
        step { model.background() }
        fixture.problem = "DENIED"
        step { model.foreground() }
        assertEquals("", model.state.username)
        assertNull(model.state.open)
        assertTrue(model.state.cases.isEmpty())
    }

    @Test fun delayedInputAndDuplicateSaveCannotOverwriteAnotherDraft() {
        open()
        val prior = model.state.open!!.owner
        step { model.reloadCase() }
        val owner = model.state.open!!.owner
        step { model.editNote(prior, TextFieldValue("Late text")) }
        assertEquals("", model.state.open?.note)
        step {
            model.editNote(owner, TextFieldValue("ni", composition = TextRange(0, 2)))
            model.saveNote(owner)
        }
        assertEquals(0, fixture.writes)
        step {
            model.editNote(owner, TextFieldValue("你好 한글 かな e\u0301"))
            model.saveNote(owner)
            model.saveNote(owner)
        }
        assertEquals("PENDING", model.state.error)
        assertEquals("你好 한글 かな e\u0301", fixture.committed?.note)
        assertEquals(1, fixture.writes)
        model = DemoViewModel(fixture)
        open()
        assertNotNull(model.state.open?.pending)
        step { model.saveNote(model.state.open!!.owner) }
        step { model.verifySave() }
        assertEquals(1, fixture.checks)
        assertEquals(1, fixture.writes)
        assertTrue(model.state.open!!.confirmed)
        assertNull(model.state.open?.pending)
    }

    @Test fun encryptedEditsSurviveRestartWhileCompositionAndStaleVersionsCannotBeSaved() {
        val store = DraftStore(app.activity.applicationContext)
        val key = draftScope(actor, DemoRole.Reviewer, sample)
        model.vault = store
        open()
        val owner = model.state.open!!.owner
        step { model.editNote(owner, TextFieldValue("  confirmed text  ")) }
        app.waitUntil(8000) { store.read(key)?.note == "  confirmed text  " }
        step { model.editNote(owner, TextFieldValue("ni", composition = TextRange(0, 2))) }
        model = DemoViewModel(fixture).also { it.vault = store }
        open()
        assertTrue(model.recovered)
        assertEquals("  confirmed text  ", model.state.open!!.editor.text)
        assertTrue(model.state.open!!.canSave)
        fixture.current = sample.copy(version = "c".repeat(64))
        model = DemoViewModel(fixture).also { it.vault = store }
        open()
        assertEquals("CONFLICT", model.state.error)
        assertTrue(model.state.open!!.stale)
        step { model.saveNote(model.state.open!!.owner) }
        assertEquals(0, fixture.writes)
        step { model.reloadCase() }
        app.waitUntil(8000) { store.read(key) == null }
        assertFalse(model.recovered)
        assertFalse(model.state.open!!.stale)
    }

    @Test fun sameValueDoesNotConfirmALegacyDraftWithoutAnAuthenticatedReceipt() {
        val store = DraftStore(app.activity.applicationContext)
        val key = draftScope(actor, DemoRole.Reviewer, sample)
        val id = UUID.randomUUID().toString()
        store.save(key, Draft(sample.version, id, "Shared text", null))
        fixture.current = sample.copy(note = "Shared text", version = "b".repeat(64))
        fixture.committed = fixture.current
        model.vault = store
        open()
        assertEquals(id, model.state.open?.pending?.id)
        assertFalse(model.state.open!!.confirmed)
        step { model.reloadCase() }
        step { model.saveNote(model.state.open!!.owner) }
        assertEquals(id, model.state.open?.pending?.id)
        step { model.verifySave() }
        assertEquals(1, fixture.checks)
        assertEquals(0, fixture.writes)
        assertTrue(model.state.open!!.confirmed)
        app.waitUntil(8000) { store.read(key) == null }
    }

    @Test fun loopbackChecksTheOriginalReceiptAfterALaterEdit() {
        org.junit.Assume.assumeTrue(BuildConfig.API_ORIGIN == "https://localhost:16443")
        val api = OnlineApi()
        val signedIn = api.login("traderisk", "Android-Test-97531!")
        try {
            assertEquals(signedIn, api.resume())
            val first = api.list("SIM", 1, "MA-00000002").rows.single().copy(note = UUID.randomUUID().toString())
            val pending = Pending.create(first, "note")
            api.beforeWrite(first, "note", pending)
            val saved = api.save(first, "note", pending.id)
            val second = saved.copy(note = UUID.randomUUID().toString())
            val next = Pending.create(second, "note")
            api.beforeWrite(second, "note", next)
            val current = api.save(second, "note", next.id)
            assertEquals(Verified(saved, current), api.verify(current, "note", pending))
        } finally {
            api.logout()
        }
    }

    @Test fun accessChangeOnResumeMasksAndDiscardsTheActiveDraft() {
        val store = DraftStore(app.activity.applicationContext)
        val key = draftScope(actor, DemoRole.Reviewer, sample)
        model.vault = store
        open()
        step { model.editNote(model.state.open!!.owner, TextFieldValue("private draft")) }
        app.waitUntil(8000) { store.read(key) != null }
        step { model.background() }
        fixture.resumed = operator.copy(roles = setOf(DemoRole.Inspector))
        step { model.foreground() }
        assertEquals("EXPIRED", model.state.error)
        assertNull(model.state.open)
        assertEquals("", model.state.username)
        app.waitUntil(8000) { store.read(key) == null }
    }
}
