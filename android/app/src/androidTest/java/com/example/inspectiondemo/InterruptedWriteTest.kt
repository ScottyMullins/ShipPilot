package com.example.inspectiondemo
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.*
import java.util.UUID

class InterruptedWriteTest {
    @get:Rule val app = createAndroidComposeRule<MainActivity>()
    private val user = UUID.randomUUID().toString()
    private val submitted = mutableListOf<String>()
    private var row = CaseRecord(ParcelCase("R", null, null),null,"","SIM","1","1","READY","v1")
    private val service = object : MobileService by OnlineApi() {
        override fun login(name: String, password: String) =
            Operator(name,false,setOf(DemoRole.Reviewer),false)
        override fun list(source: String,page: Int,query: String) = Batch(listOf(row),1,page,20)
        override fun detail(item: CaseRecord) = row
        override fun save(item: CaseRecord,action: String,id: String): CaseRecord {
            submitted += id
            if (submitted.size == 1) throw ServiceFailure("TIMEOUT")
            row = item.copy(version="v2")
            return row
        }
    }
    private lateinit var model: DemoViewModel
    private fun step(call: () -> Unit) {
        app.runOnIdle(call)
        app.waitUntil(10000) { !model.state.busy }
    }
    private fun open(who:String=user) {
        model = DemoViewModel(service)
        model.vault = DraftStore(app.activity)
        step { model.login(who,"test") }
        step { model.chooseRole(DemoRole.Reviewer) }
        step { model.openCase("R") }
    }
    private fun interrupt() {
        open()
        step { model.editNote("sample") }
        step { model.saveNote();model.saveNote() }
        assertEquals("TIMEOUT",model.state.error)
        assertEquals(1,submitted.size)
    }
    @Test fun restartReusesIdAndClearsOnSuccess() {
        interrupt()
        open("someone-else")
        assertFalse(model.recovered)
        open()
        assertTrue(model.recovered)
        assertEquals("sample",model.state.open?.noteText)
        step { model.saveNote() }
        assertEquals(2,submitted.size)
        assertEquals(submitted[0],submitted[1])
        open()
        assertFalse(model.recovered)
        assertEquals("sample",model.state.open?.record?.note)
    }
    @Test fun staleDraftDoesNotOverwriteEvenAfterDismissal(){
        interrupt()
        row=row.copy(version="v2",note="elsewhere")
        open()
        assertEquals("CONFLICT",model.state.error)
        step { model.dismissError(); model.saveNote() }
        assertEquals("CONFLICT",model.state.error)
        assertEquals(1,submitted.size)
        assertEquals("elsewhere",row.note)
    }
    @Test fun committedResponseLostDoesNotPromptResubmit() {
        interrupt()
        row=row.copy(version="v2",note="sample")
        open()
        assertFalse(model.recovered)
        step { model.saveNote() }
        assertEquals(1,submitted.size)
    }
}
