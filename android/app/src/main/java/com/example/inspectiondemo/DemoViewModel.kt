package com.example.inspectiondemo

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.TextFieldValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.inspectiondemo.data.MobileService
import com.example.inspectiondemo.data.AnnotationSession
import com.example.inspectiondemo.data.Pending
import com.example.inspectiondemo.data.ReceiptStore
import com.example.inspectiondemo.data.OnlineApi
import com.example.inspectiondemo.data.Operator
import com.example.inspectiondemo.data.ServiceFailure
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Cell
import com.example.inspectiondemo.domain.Portion
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class DemoViewModel(
    private val service: MobileService = OnlineApi(),
    receipts: ReceiptStore = ShipPilotApp.receipts(),
) : ViewModel() {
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
            if (problem==null && wasDown && !state.busy && !state.locked && state.screen==Screen.Cases &&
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
        val open = state.open ?: return
        if (open.composing) return
        keep(if (open.noteChanged || open.mark != null) Draft(open.record.version, null,
            if (open.noteChanged) open.editor.text else "", open.mark?.portion) else null)
    }

    private fun restore(open: OpenCase, draft: Draft?) {
        if (draft == null || open.pending != null) return
        val row = open.record
        val inspect = state.role == DemoRole.Inspector
        val area = draft.portion
        val saved = if (inspect) row.portion == area else row.note == draft.note.trim()
        if (saved) {
            keep(null)
            return
        }
        val stale = row.version != draft.version
        recovered = true
        state = state.copy(open = open.copy(
            mark = if (inspect && area != null) Mark(Cell(area.left, area.top), Cell(area.right, area.bottom)) else null,
            editor = if (inspect) open.editor else TextFieldValue(draft.note),
            stale = stale,
        ), error = if (stale) "CONFLICT" else null)
    }
    private var retryAction: (() -> Unit)? = null
    private val annotations = AnnotationSession(service, receipts)
    private var visible = true
    private var activeRead: Job? = null
    private val action get() = if (state.role == DemoRole.Inspector) "mark" else "note"

    // Every interaction has a single owner, including back and logout.
    private fun <T> request(
        again: (() -> Unit)? = null, saving: Pending? = null, checking: Boolean = false,
        reading: Boolean = again != null,
        call: () -> T, accept: (T) -> Unit,
    ) {
        if (state.busy || state.locked) return
        retryAction = null
        state = state.copy(busy = true, error = null, cancellable = reading)
        val job = viewModelScope.launch {
            try {
                if (saving != null || state.screen == Screen.Cases) saveJob?.join()
                if (saving != null && draftWarning) throw ServiceFailure("STORAGE")
                val value = withContext(Dispatchers.IO) { call() }
                state = state.copy(busy = false, cancellable = false)
                accept(value)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val message = (e as? ServiceFailure)?.code ?: "UNKNOWN"
                if (message == "EXPIRED" || message == "DENIED") {
                    clear()
                    state = DemoState(error = message)
                } else {
                    val uncertain = saving != null && message !in setOf(
                        "INVALID", "CONFLICT", "LOCKED", "HOLD", "STORAGE", "NO_RECEIPTS",
                    )
                    if (transient(message) && !uncertain) retryAction = again
                    val current = if (saving != null) state.open?.copy(
                        saveFailed = true, pending = if (uncertain) saving else null,
                        stale = message == "CONFLICT",
                    ) else state.open
                    state = state.copy(busy = false, cancellable = false, open = current,
                        error = if ((uncertain || checking) && message != "JOURNAL") "PENDING" else message)
                }
            } finally {
                if (visible && state.locked && !state.busy) foreground()
            }
        }
        if (reading && job.isActive) activeRead = job
    }

    fun cancelRead() {
        if (!state.cancellable || state.locked) return
        activeRead?.cancel()
        activeRead = null
        state = state.copy(busy = false, cancellable = false)
    }

    fun background() {
        visible = false
        if (state.username.isNotEmpty()) state = state.copy(locked = true)
    }

    fun foreground() {
        visible = true
        if (!state.locked || state.busy) return
        val before = state
        state = before.copy(busy = true, resumeFailed = false)
        viewModelScope.launch {
            try {
                val current = withContext(Dispatchers.IO) {
                    val user = service.resume()
                    if (user.name != before.username || user.change || user.roles != before.roles ||
                        user.advice != before.canReadAdvice) throw ServiceFailure("EXPIRED")
                    before.open?.let { service.detail(it.record) }
                }
                val old = before.open
                val changed = old != null && old.record != current
                state = before.copy(locked = !visible, resumeFailed = false,
                    open = if (changed) old?.copy(stale = true) else old,
                    error = if (changed && old?.pending == null) "CONFLICT" else before.error)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if ((e as? ServiceFailure)?.code in setOf("EXPIRED", "DENIED")) {
                    clear()
                    state = DemoState(error = "EXPIRED")
                } else {
                    // Keep the draft masked while offline. Only explicit discard or revocation clears it.
                    state = before.copy(locked = true, resumeFailed = true)
                }
            }
        }
    }

    private fun signedIn(user: Operator) {
        state = DemoState(username = user.name, mustChange = user.change, locked = !visible,
            roles = user.roles, canReadAdvice = user.advice)
    }

    fun checkConnection() {
        if (state.username.isNotEmpty() || state.busy) return
        state = state.copy(connectionChecked = false)
        request(reading = true, call = { service.checkConnection() }) {
            state = state.copy(connectionChecked = true)
        }
    }

    fun login(username: String, password: String) {
        if (state.username.isNotEmpty() || state.busy) return
        state = state.copy(connectionChecked = false)
        request(call = { service.login(username.trim(), password) }, accept = ::signedIn)
    }

    fun changePassword(current: String, password: String) {
        if (!state.mustChange) return
        request(call = { service.password(current, password) }, accept = ::signedIn)
    }

    private fun clear() {
        keep(null)
        service.forget()
        recovered=false
        draftWarning=false
        retryAction = null
        activeRead = null
    }

    fun logout() {
        if (state.busy) return
        keep(null)
        state = DemoState()
        request(call = {
            try { service.logout(); true } catch (_: Exception) { false }
        }) { ok ->
            clear()
            state = DemoState(error = if (ok) null else "NETWORK")
        }
    }

    fun chooseRole(role: DemoRole) {
        if (state.busy || state.locked || state.mustChange || role !in state.roles || state.screen != Screen.Start) return
        state = state.copy(screen = Screen.Cases, role = role, query = "", listedQuery = "", cases = emptyList(), total = 0, page = 1)
        refresh()
    }

    fun search(query: String) {
        if (!state.busy && !state.locked && state.screen == Screen.Cases) state = state.copy(query = query)
    }
    fun submitSearch() = load(1, state.query.trim())
    fun clearSearch() { search(""); submitSearch() }
    fun goPage(page: Int) = load(page, state.listedQuery)
    fun refresh() = load(state.page, state.listedQuery)

    fun changeSource(source: String) {
        if (state.busy || state.locked || state.screen != Screen.Cases ||
            source !in setOf("SIM", "DESK") || source == state.source) return
        state = state.copy(source = source, query = "", listedQuery = "", cases = emptyList(), total = 0, page = 1)
        refresh()
    }

    private fun load(page: Int, q: String) {
        if (state.busy || state.locked || state.screen != Screen.Cases || page !in 1..999999) return
        if (q.codePointCount(0, q.length) > 128 || q.toByteArray().toString(Charsets.UTF_8) != q) {
            state = state.copy(error = "INVALID")
            return
        }
        val source = state.source
        // A failed search is not an empty result or an older page of cases.
        state = state.copy(listReady = false, listedQuery = q, query = q,
            page = page, cases = emptyList(), total = 0)
        request(again = { load(page, q) }, call = { service.list(source, page, q) }) { batch ->
            state = state.copy(listReady = true, cases = batch.rows, page = batch.page, total = batch.total,
                query = q, pageSize = batch.size)
        }
    }

    fun openCase(item: CaseRecord) {
        if (state.screen != Screen.Cases || state.cases.none { it === item } || item.source != state.source) return
        fetch(item)
    }

    fun reloadCase() { state.open?.takeIf { it.pending == null }?.let { fetch(it.record, discard = true) } }

    private fun fetch(item: CaseRecord, discard: Boolean = false) {
        val actor = state.username
        val kind = action
        val scope = draftScope(actor, state.role ?: return, item)
        request(again = { fetch(item, discard) }, call = {
            val row = service.detail(item)
            val pending = annotations.open(actor, row, kind)
            val read = runCatching { if (discard || pending != null) null else vault?.read(scope) }
            val draft = read.getOrNull()
            val original = if (draft?.id != null) {
                val change = row.copy(version = draft.version, portion = draft.portion, note = draft.note.trim())
                annotations.recover(actor, change, kind, draft.id)
            } else pending
            OpenCase(row, pending = original) to read
        }) { (found, read) ->
            recovered = false
            draftWarning = read.isFailure
            state = state.copy(screen = Screen.Case, open = found, advice = null, adviceMode = null)
            if (discard) keep(null)
            restore(found, read.getOrNull())
            if (state.role == DemoRole.Reviewer && state.canReadAdvice && found.pending == null &&
                state.error == null) refreshAdvice()
        }
    }

    fun refreshAdvice() {
        val item = state.open?.record ?: return
        if (state.role != DemoRole.Reviewer || !state.canReadAdvice || state.busy || state.locked ||
            state.open?.pending != null || state.open?.stale == true) return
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
        if (state.busy || state.locked) return
        keep(null)
        recovered = false
        retryAction = null
        state = state.copy(screen = Screen.Cases, open = null, advice = null, adviceMode = null, question = null)
        refresh()
    }
    fun back() {
        if (state.busy || state.locked) return
        when (state.screen) {
            Screen.Start -> Unit
            Screen.Cases -> state = state.copy(screen = Screen.Start, role = null, cases = emptyList(), query = "")
            Screen.Case -> if (state.open?.dirty == true) state = state.copy(question = Question.DiscardNote)
                else discardNote()
        }
    }

    private fun inspection() = state.open?.takeIf {
        state.role == DemoRole.Inspector && !state.busy && !state.locked && !it.stale && it.pending == null
    }
    private fun mark(value: Mark?) {
        val open = inspection() ?: return
        state = state.copy(open = open.copy(mark = value, saveFailed = false, confirmed = false, superseded = false))
        rememberEdit()
    }
    fun startMark(owner: Any, cell: Cell) {
        if (inspection()?.owner === owner) mark(Mark(cell, cell))
    }
    fun extendMark(owner: Any, cell: Cell) {
        val open = inspection()?.takeIf { it.owner === owner } ?: return
        mark(Mark(open.mark?.start ?: cell, cell))
    }
    fun cancelMark(owner: Any) { if (inspection()?.owner === owner) mark(null) }
    fun confirmMark(owner: Any) {
        inspection()?.takeIf { it.owner === owner }?.mark?.let { savePortion(it.portion) }
    }
    fun resetMark(owner: Any) {
        if (inspection()?.takeIf { it.owner === owner }?.record?.portion != null) savePortion(null)
    }
    private fun savePortion(portion: Portion?) {
        val record = inspection()?.record ?: return
        save(record.copy(portion = portion), "mark")
    }

    fun editNote(owner: Any, value: TextFieldValue) {
        val open = state.open ?: return
        if (open.owner !== owner || state.role != DemoRole.Reviewer || state.busy || state.locked ||
            open.pending != null || open.stale) return
        state = state.copy(open = open.copy(editor = value, saveFailed = false, confirmed = false, superseded = false))
        if (open.editor.text != value.text || open.composing != (value.composition != null)) rememberEdit()
    }
    fun saveNote(owner: Any) {
        val open = state.open ?: return
        if (open.owner !== owner || state.role != DemoRole.Reviewer || !open.canSave) return
        save(open.record.copy(note = open.note), "note")
    }
    private fun save(record: CaseRecord, action: String) {
        if (state.busy || state.locked || state.open?.pending != null || state.open?.stale == true) return
        // The journal owns submitted IDs. A draft alone is an edit, never evidence of a write.
        keep(Draft(record.version, null, if (action == "note") record.note else "",
            if (action == "mark") record.portion else null))
        val pending = Pending.create(record, action)
        val actor = state.username
        request(saving = pending, call = { annotations.submit(actor, record, action, pending) }) {
            keep(null)
            recovered = false
            state = state.copy(open = OpenCase(it, confirmed = true))
        }
    }

    fun verifySave() {
        val open = state.open ?: return
        val pending = open.pending ?: return
        val actor = state.username
        val kind = action
        request(checking = true, call = { annotations.verify(actor, open.record, kind, pending) }) {
            if (it == null) state = state.copy(error = "PENDING")
            else {
                keep(null)
                recovered = false
                state = state.copy(open = OpenCase(it.current, confirmed = true, superseded = it.current != it.saved),
                    advice = null, adviceMode = null)
            }
        }
    }
}
