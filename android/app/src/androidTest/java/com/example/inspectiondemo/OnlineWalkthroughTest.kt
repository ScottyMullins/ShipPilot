package com.example.inspectiondemo

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.Assume.assumeTrue
import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.ParcelCase
import com.example.inspectiondemo.domain.Portion
import java.util.UUID

/** Only a loopback, disposable installation may receive the synthetic test sign-ins. */
class OnlineWalkthroughTest {
    @get:Rule val app = createAndroidComposeRule<MainActivity>()
    private fun node(tag: String) = app.onNodeWithTag(tag)
    private fun present(tag: String) = app.onAllNodesWithTag(tag).fetchSemanticsNodes().isNotEmpty()
    private fun waitFor(tag: String) {
        app.waitUntil(25000) { !present("busy") && (present(tag) || present("error.message")) }
        node("error.message").assertDoesNotExist()
        node(tag).assertExists()
        app.waitForIdle()
    }
    private fun tap(tag: String) {
        waitFor(tag)
        node(tag).performScrollTo().performClick()
    }
    private fun login(who: String) {
        waitFor("login.username")
        node("login.username").performTextReplacement(who)
        node("login.password").performTextReplacement("Android-Test-97531!")
        tap("login.submit")
        waitFor("account.name")
    }
    private fun open(role: String) {
        tap("role." + role)
        waitFor("search.field")
        node("search.field").performTextReplacement("MA-00000001")
        node("search.submit").performClick()
        waitFor("cases.list")
        val tag = "case.MO-00000001 / MA-00000001"
        node("cases.list").performScrollToNode(hasTestTag(tag))
        node(tag).performClick()
        // An interrupted loopback run can leave a protected note. The new inspector mark
        // changes its base version. Resolve that conflict through the same UI a reviewer sees.
        if (role == "reviewer") {
            app.waitUntil(25000) { !present("busy") && (present("case.title") || present("error.message")) }
            if (present("error.reload") && present("save.stale")) {
                node("error.reload").performClick()
                waitFor("question.go")
                node("question.go").performClick()
            }
        }
        waitFor("case.title")
    }
    private fun leave() {
        waitFor("nav.back")
        node("nav.back").performClick()
        waitFor("cases.list")
        node("nav.back").performClick()
        tap("account.logout")
        waitFor("login.username")
    }

    @Test fun failedSearchClearsOldDataAndRetriesTheSameQuery() {
        val fixture = object : MobileService by OnlineApi() {
            var failOnce = true
            override fun login(name: String, password: String) =
                Operator(name, false, setOf(DemoRole.Inspector), false)
            override fun list(source: String, page: Int, query: String): Batch {
                if (query == "NEW" && failOnce) {
                    failOnce = false
                    throw ServiceFailure("NETWORK")
                }
                return Batch(listOf(CaseRecord(ParcelCase(query.ifBlank { "OLD" }, null, null))), 1, page, 20)
            }
        }
        val model = DemoViewModel(fixture)
        fun step(call: () -> Unit) {
            app.runOnIdle(call)
            app.waitUntil(8000) { app.runOnUiThread { !model.state.busy } }
        }
        step { model.login("operator", "test") }
        step { model.chooseRole(DemoRole.Inspector) }
        assertEquals("OLD", model.state.cases.single().parcel.reference)
        step { model.search("NEW"); model.submitSearch() }
        assertEquals("NETWORK", model.state.error)
        step { model.dismissError() }
        assertFalse(model.state.listReady)
        assertTrue(model.state.cases.isEmpty())
        step { model.refresh() }
        assertTrue(model.state.listReady)
        assertEquals("NEW", model.state.cases.single().parcel.reference)
    }

    @Test fun launchAndLanguage() {
        waitFor("login.username")
        node("role.reviewer").assertDoesNotExist()
        node("language.zh").performClick()
        waitFor("login.submit")
        node("language.en").performClick()
        waitFor("login.submit")
    }

    @Test fun twoOperatorsAndServerPersistence() {
        assumeTrue(BuildConfig.API_ORIGIN == "https://localhost:16443")
        tap("login.check")
        waitFor("login.connected")
        login("tradereturns")
        node("role.reviewer").assertDoesNotExist()
        open("inspector")
        node("cell.1.1").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.OnClick)
        tap("mark.confirm")
        waitFor("mark.reset")
        leave()
        login("traderisk")
        node("role.inspector").assertDoesNotExist()
        open("reviewer")
        waitFor("picture.preview")
        val note = UUID.randomUUID().toString()
        // Bring the field into the viewport first, so the keyboard and the network
        // footer cannot cover the save button while the editor is scrolling.
        node("note.field").performScrollTo().performTextReplacement(note)
        waitFor("note.status")
        node("note.save").assertIsEnabled().performScrollTo()
        app.waitForIdle()
        node("note.save").assertIsDisplayed().performTouchInput { click() }
        waitFor("save.confirmed")
        waitFor("note.saved")
        node("note.save").assertIsNotEnabled()
        leave()
        val service = OnlineApi()
        service.login("traderisk","Android-Test-97531!")
        try {
            val found = service.list("SIM",1,"MA-00000001").rows.single()
            assertEquals(Portion(0,0,0,0),found.portion)
            assertEquals(note, service.detail(found).note)
        } finally { service.logout() }
    }
}
