package com.example.inspectiondemo

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.inspectiondemo.data.MobileService
import com.example.inspectiondemo.data.OnlineApi
import com.example.inspectiondemo.data.Operator
import com.example.inspectiondemo.data.ServiceFailure
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Cell
import com.example.inspectiondemo.domain.Portion
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class DemoViewModel(private val service: MobileService = OnlineApi()) : ViewModel() {
    var state by mutableStateOf(DemoState())
        private set
    private var retryAction: (() -> Unit)? = null
    private var attempted: Pair<CaseRecord, String>? = null

    // Every interaction has a single owner, including back and logout.
    private fun <T> request(
        again: (() -> Unit)? = null, saving: Boolean = false,
        call: () -> T, accept: (T) -> Unit,
    ) {
        if (state.busy) return
        retryAction = null
        state = state.copy(busy = true, error = null)
        viewModelScope.launch {
            try {
                val value = withContext(Dispatchers.IO) { call() }
                state = state.copy(busy = false)
                accept(value)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val message = (e as? ServiceFailure)?.code ?: "UNKNOWN"
                if (message == "EXPIRED") {
                    clear()
                    state = DemoState(error = message)
                } else {
                    if (message == "NETWORK") retryAction = again
                    val current = if (saving) state.open?.copy(saveFailed = true) else state.open
                    state = state.copy(busy = false, error = message, open = current)
                }
            }
        }
    }

    private fun signedIn(user: Operator) {
        state = DemoState(username = user.name, mustChange = user.change,
            roles = user.roles, canReadAdvice = user.advice)
    }

    fun checkConnection() {
        if (state.username.isNotEmpty() || state.busy) return
        state = state.copy(connectionChecked = false)
        request(call = { service.checkConnection() }) {
            state = state.copy(connectionChecked = true)
        }
    }

    fun login(username: String, password: String) {
        if (state.username.isNotEmpty()) return
        state = state.copy(connectionChecked = false)
        request(call = { service.login(username.trim(), password) }, accept = ::signedIn)
    }

    fun changePassword(current: String, password: String) {
        if (!state.mustChange) return
        request(call = { service.password(current, password) }, accept = ::signedIn)
    }

    private fun clear() {
        service.forget()
        retryAction = null
        attempted = null
    }

    fun logout() {
        if (state.busy) return
        state = DemoState()
        request(call = {
            try { service.logout(); true } catch (_: Exception) { false }
        }) { ok ->
            clear()
            state = DemoState(error = if (ok) null else "NETWORK")
        }
    }

    fun chooseRole(role: DemoRole) {
        if (state.busy || state.mustChange || role !in state.roles || state.screen != Screen.Start) return
        state = state.copy(screen = Screen.Cases, role = role, query = "", listedQuery = "", cases = emptyList(), total = 0, page = 1)
        refresh()
    }

    fun search(query: String) {
        if (!state.busy) state = state.copy(query = query.take(128))
    }
    fun submitSearch() = load(1, state.query.trim())
    fun clearSearch() { search(""); submitSearch() }
    fun goPage(page: Int) = load(page, state.listedQuery)
    fun refresh() = load(state.page, state.listedQuery)

    fun changeSource(source: String) {
        if (state.busy || source !in setOf("SIM", "DESK") || source == state.source) return
        state = state.copy(source = source, query = "", listedQuery = "", cases = emptyList(), total = 0, page = 1)
        refresh()
    }

    private fun load(page: Int, q: String) {
        if (state.busy || state.screen != Screen.Cases || page !in 1..999999) return
        val source = state.source
        // A failed search is not an empty result or an older page of cases.
        state = state.copy(listReady = false, listedQuery = q, query = q,
            page = page, cases = emptyList(), total = 0)
        request(again = { load(page, q) }, call = { service.list(source, page, q) }) { batch ->
            state = state.copy(listReady = true, cases = batch.rows, page = batch.page, total = batch.total,
                query = q, pageSize = batch.size)
        }
    }

    fun openCase(reference: String) {
        if (state.screen != Screen.Cases) return
        val item = state.cases.singleOrNull { it.parcel.reference == reference } ?: return
        fetch(item)
    }

    fun reloadCase() { state.open?.let { fetch(it.record) } }

    private fun fetch(item: CaseRecord) {
        request(again = { fetch(item) }, call = { service.detail(item) }) { found ->
            attempted = null
            state = state.copy(screen = Screen.Case, open = OpenCase(found), advice = null, adviceMode = null)
            if (state.role == DemoRole.Reviewer && state.canReadAdvice) refreshAdvice()
        }
    }

    fun refreshAdvice() {
        val item = state.open?.record ?: return
        if (state.role != DemoRole.Reviewer || !state.canReadAdvice || state.busy) return
        state = state.copy(advice = null, adviceMode = null)
        request(again = ::refreshAdvice, call = { service.advice(item) }) {
            state = state.copy(advice = it.summary, adviceMode = it.mode)
        }
    }

    fun retry() {
        if (state.busy) return
        val again = retryAction
        dismissError()
        again?.invoke()
    }
    fun dismissError() {
        retryAction = null
        state = state.copy(error = null)
    }
    fun stay() { state = state.copy(question = null) }
    fun discardNote() {
        if (state.busy) return
        attempted = null
        state = state.copy(screen = Screen.Cases, open = null, advice = null, adviceMode = null, question = null)
        refresh()
    }
    fun back() {
        if (state.busy) return
        when (state.screen) {
            Screen.Start -> Unit
            Screen.Cases -> state = state.copy(screen = Screen.Start, role = null, cases = emptyList(), query = "")
            Screen.Case -> if (state.open?.let { it.noteChanged || it.mark != null || it.saveFailed } == true) state = state.copy(question = Question.DiscardNote)
                else discardNote()
        }
    }

    private fun inspection() = state.open?.takeIf { state.role == DemoRole.Inspector && !state.busy }
    private fun mark(value: Mark?) {
        val open = inspection() ?: return
        state = state.copy(open = open.copy(mark = value, saveFailed = false))
    }
    fun startMark(cell: Cell) = mark(Mark(cell, cell))
    fun extendMark(cell: Cell) = mark(Mark(inspection()?.mark?.start ?: cell, cell))
    fun cancelMark() = mark(null)
    fun confirmMark() { inspection()?.mark?.let { savePortion(it.portion) } }
    fun resetMark() = savePortion(null)
    private fun savePortion(portion: Portion?) {
        val record = inspection()?.record ?: return
        save(record.copy(portion = portion), "mark")
    }

    fun editNote(text: String) {
        val open = state.open ?: return
        if (state.role != DemoRole.Reviewer || state.busy) return
        state = state.copy(open = open.copy(noteText = text, saveFailed = false))
    }
    fun saveNote() {
        val open = state.open ?: return
        if (state.role != DemoRole.Reviewer || !open.noteChanged || open.noteTooLong) return
        save(open.record.copy(note = open.note), "note")
    }
    private fun save(record: CaseRecord, action: String) {
        if (state.busy) return
        val id = attempted?.takeIf { it.first == record }?.second ?: UUID.randomUUID().toString()
        attempted = record to id
        request(again = { save(record, action) }, saving = true, call = { service.save(record, action, id) }) {
            attempted = null
            state = state.copy(open = OpenCase(it))
        }
    }
}
