package com.example.inspectiondemo

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.text.input.TextFieldValue
import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.*
import java.util.UUID
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test

class InterruptedWriteTest {
    @get:Rule val app = createAndroidComposeRule<MainActivity>()
    private val user = UUID.randomUUID().toString()
    private val submitted = mutableListOf<String>()
    private val checked = mutableListOf<String>()
    private val original = CaseRecord(ParcelCase("R", null, null), null, "", "SIM", "1", "1", "READY", "a".repeat(64))
    private var row = original
    private var receipt: CaseRecord? = null
    private val service = object : MobileService by OnlineApi() {
        override fun login(name: String, password: String) =
            Operator(name, false, setOf(DemoRole.Reviewer), false)
        override fun list(source: String, page: Int, query: String) = Batch(listOf(row), 1, page, 20)
        override fun detail(item: CaseRecord) = row
        override fun save(item: CaseRecord, action: String, id: String): CaseRecord {
            submitted += id
            throw ServiceFailure("TIMEOUT")
        }
        override fun verify(item: CaseRecord, action: String, pending: Pending): Verified? {
            checked += pending.id
            assertEquals(original.version, pending.base)
            assertEquals("note", action)
            return receipt?.let { Verified(it, row) }
        }
    }

    private lateinit var model: DemoViewModel
    private fun step(call: () -> Unit) {
        app.runOnIdle(call)
        // Observe the result after the main thread has applied the entire request callback.
        app.waitUntil(10000) { app.runOnUiThread { !model.state.busy } }
    }
    private fun open(who: String = user) {
        model = DemoViewModel(service)
        model.vault = DraftStore(app.activity.applicationContext)
        step { model.login(who, "test") }
        step { model.chooseRole(DemoRole.Reviewer) }
        step { model.openCase(model.state.cases.single()) }
    }
    private fun interrupt() {
        open()
        val owner = model.state.open!!.owner
        step { model.editNote(owner, TextFieldValue("sample")) }
        step { model.saveNote(owner); model.saveNote(owner) }
        assertEquals("PENDING", model.state.error)
        assertEquals(1, submitted.size)
        assertEquals(submitted.single(), model.state.open?.pending?.id)
    }

    @Test fun restartReusesIdAndClearsOnSuccess() {
        interrupt()
        open("someone-else")
        assertFalse(model.recovered)
        assertNull(model.state.open?.pending)
        assertEquals("", model.state.open?.note)
        open()
        assertEquals(submitted.single(), model.state.open?.pending?.id)
        step { model.saveNote(model.state.open!!.owner) }
        step { model.verifySave() }
        assertEquals("PENDING", model.state.error)
        assertEquals(submitted, checked)
        row = row.copy(version = "b".repeat(64), note = "sample")
        receipt = row
        step { model.verifySave() }
        assertEquals(1, submitted.size)
        assertEquals(List(2) { submitted.single() }, checked)
        assertTrue(model.state.open!!.confirmed)
        val key = draftScope(user, DemoRole.Reviewer, row)
        app.waitUntil(8000) { model.vault!!.read(key) == null }
        open()
        assertFalse(model.recovered)
        assertNull(model.state.open?.pending)
        assertEquals("sample", model.state.open?.record?.note)
    }

    @Test fun staleDraftDoesNotOverwriteEvenAfterDismissal() {
        interrupt()
        receipt = row.copy(version = "b".repeat(64), note = "sample")
        row = row.copy(version = "c".repeat(64), note = "elsewhere")
        open()
        assertEquals(submitted.single(), model.state.open?.pending?.id)
        val owner = model.state.open!!.owner
        step { model.dismissError(); model.editNote(owner, TextFieldValue("sample")); model.saveNote(owner) }
        assertEquals("elsewhere", model.state.open?.note)
        step { model.verifySave() }
        assertTrue(model.state.open!!.superseded)
        assertEquals(1, submitted.size)
        assertEquals(submitted, checked)
        assertEquals("elsewhere", model.state.open?.record?.note)
    }

    @Test fun committedResponseLostDoesNotPromptResubmit() {
        interrupt()
        row = row.copy(version = "b".repeat(64), note = "sample")
        open()
        assertFalse(model.recovered)
        assertFalse(model.state.open!!.confirmed)
        step { model.saveNote(model.state.open!!.owner) }
        assertEquals(1, submitted.size)
        receipt = row
        step { model.verifySave() }
        assertEquals(submitted, checked)
        assertTrue(model.state.open!!.confirmed)
        assertNull(model.state.open?.pending)
    }
}
