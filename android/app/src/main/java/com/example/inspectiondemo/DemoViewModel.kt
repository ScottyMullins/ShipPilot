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
import kotlinx.coroutines.delay
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext

class DemoViewModel(private val service: MobileService = OnlineApi()) : ViewModel() {
    var state by mutableStateOf(DemoState())
        private set
    internal var vault: DraftStore? = null
    private var saveJob: Job? = null
    var link by mutableStateOf(Link())
        private set
    var draftWarning by mutableStateOf(false)
        private set
    var recovered by mutableStateOf(false)
        private set

    suspend fun observeLink() {
        if (service !is OnlineApi) return
        while (kotlin.coroutines.coroutineContext.isActive) {
            val start=android.os.SystemClock.elapsedRealtime()
            val problem = try {
                withContext(Dispatchers.IO) { OnlineApi().checkConnection() }
                null
            } catch (e: CancellationException) { throw e }
              catch (e: Exception) { failureCode(e) }
            val wasDown=link.failures>0
            link=link.next(problem,android.os.SystemClock.elapsedRealtime()-start)
            if (problem==null && wasDown && !state.busy && state.screen==Screen.Cases &&
                !state.listReady && state.query==state.listedQuery && state.error?.let(::transient)!=false) refresh()
            delay(link.delayMs()+kotlin.random.Random.nextLong(350))
        }
    }

    private fun keep(draft: Draft?) {
        val store=vault ?: return
        val who=state.username
        val scope=draftScope(who,state.role ?: return,state.open?.record ?: return)
        val before=saveJob
        saveJob=viewModelScope.launch {
            before?.join()
            val failed=withContext(Dispatchers.IO) { runCatching { store.save(scope,draft) }.isFailure }
            if (who==state.username) draftWarning=failed
        }
    }
    private fun rememberEdit() {
        val open=state.open ?: return
        keep(if(open.noteChanged || open.mark!=null) Draft(open.record.version,null,
            if(open.noteChanged) open.noteText else "",open.mark?.portion) else null)
    }
    private var staleDraft = false
    private fun restore(row: CaseRecord, draft: Draft?) {
        staleDraft = false
        val inspect=state.role==DemoRole.Inspector
        if (draft==null) return
        val area=draft.portion
        val saved=if(inspect) row.portion==area else row.note==draft.note.trim()
        if(saved){ keep(null);return }
        val change=if(inspect) row.copy(portion=area) else row.copy(note=draft.note.trim())
        val stale=row.version!=draft.version
        staleDraft = stale
        if (!stale && draft.id!=null) attempted=change to draft.id
        recovered=true
        state=state.copy(open=OpenCase(row,
            if(inspect && area!=null) Mark(Cell(area.left,area.top),Cell(area.right,area.bottom)) else null,
            if(inspect) row.note else draft.note, draft.id!=null),
            error=if(stale) "CONFLICT" else null)
    }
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
                if (saving || state.screen==Screen.Cases) saveJob?.join()
                if (saving && draftWarning) throw ServiceFailure("STORAGE")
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
                    if (transient(message)) retryAction = again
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
        recovered=false
        draftWarning=false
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

    fun reloadCase() { state.open?.let { fetch(it.record,true) } }

    private fun fetch(item: CaseRecord, discard: Boolean=false) {
        val scope=draftScope(state.username,state.role ?: return,item)
        request(again = { fetch(item, discard) }, call = {
            val row=service.detail(item)
            val read=runCatching { if(discard) null else vault?.read(scope) }
            row to read
        }) { (found, read) ->
            recovered=false
            draftWarning=read.isFailure
            if(discard)keep(null)
            attempted = null
            state = state.copy(screen = Screen.Case, open = OpenCase(found), advice = null, adviceMode = null)
            restore(found,read.getOrNull())
            if (state.role == DemoRole.Reviewer && state.canReadAdvice && state.error==null) refreshAdvice()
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
        keep(null)
        recovered=false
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
        if (staleDraft) { state = state.copy(error = "CONFLICT"); return }
        val open = inspection() ?: return
        state = state.copy(open = open.copy(mark = value, saveFailed = false))
        rememberEdit()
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
        if (staleDraft) { state = state.copy(error = "CONFLICT"); return }
        state = state.copy(open = open.copy(noteText = text, saveFailed = false))
        rememberEdit()
    }
    fun saveNote() {
        val open = state.open ?: return
        if (state.role != DemoRole.Reviewer || !open.noteChanged || open.noteTooLong) return
        save(open.record.copy(note = open.note), "note")
    }
    private fun save(record: CaseRecord, action: String) {
        if (state.busy) return
        if (staleDraft) { state = state.copy(error = "CONFLICT"); return }
        val id = attempted?.takeIf { it.first == record }?.second ?: UUID.randomUUID().toString()
        attempted = record to id
        keep(Draft(record.version,id,if(action=="note") record.note else "",if(action=="mark") record.portion else null))
        request(again = { save(record, action) }, saving = true, call = { service.save(record, action, id) }) {
            keep(null)
            recovered=false
            attempted = null
            state = state.copy(open = OpenCase(it))
        }
    }
}
