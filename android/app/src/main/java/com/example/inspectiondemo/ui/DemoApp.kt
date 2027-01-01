package com.example.inspectiondemo.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.ContentTransform
import androidx.compose.animation.EnterExitState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.inspectiondemo.DemoState
import com.example.inspectiondemo.DemoViewModel
import com.example.inspectiondemo.Question
import com.example.inspectiondemo.R
import com.example.inspectiondemo.Screen
import com.example.inspectiondemo.data.AppLanguage

/** Start leads to the cases, and the cases lead to one case. Each page has one way in and one way back. */
@Composable
fun DemoApp(model: DemoViewModel, language: AppLanguage, onLanguage: (AppLanguage) -> Unit) {
    val state = model.state
    if (state.locked) {
        DemoTheme(state.role) {
            if (state.resumeFailed) {
                AlertDialog(
                    onDismissRequest = {},
                    title = { Text(stringResource(R.string.resume_title)) },
                    text = { Text(stringResource(R.string.resume_hint)) },
                    confirmButton = { Button(model::foreground) { Text(stringResource(R.string.try_again)) } },
                    dismissButton = { TextButton(model::logout) { Text(stringResource(R.string.discard_logout)) } },
                )
            } else BusyDialog()
        }
        return
    }
    val focus = LocalFocusManager.current
    var confirmReload by rememberSaveable(state.username, state.open?.record?.parcel?.reference) {
        mutableStateOf(false)
    }
    // Keep the inspector at the same row on returning from a detail screen.
    val listScroll = key(state.username, state.role, state.source, state.page) { rememberLazyListState() }
    val reload: () -> Unit = {
        focus.clearFocus()
        if (state.open?.dirty == true) {
            confirmReload = true
        } else {
            model.reloadCase()
        }
    }
    val back: () -> Unit = {
        focus.clearFocus() // otherwise the keyboard could cover the question about an unsaved note
        model.back()
    }
    // A change of user must drop the previous session immediately, even during a transition.
    key(state.username) {
        DemoTheme(state.role) {
            Surface(modifier = Modifier.fillMaxSize(), color = Palette.Paper, contentColor = Palette.Ink) {
                BackHandler(enabled = state.busy || state.screen != Screen.Start) { if (!state.busy) back() }
                Column(Modifier.fillMaxSize()) {
                Box(Modifier.weight(1f)) {
                AnimatedContent(
                    targetState = state,
                    transitionSpec = { slideTo(forward = targetState.screen > initialState.screen) },
                    contentKey = { it.screen },
                    label = "page",
                ) { shown ->
                    // A page that slides away keeps the state and the colours it had
                    DemoTheme(shown.role) {
                        val arrived = transition.currentState == EnterExitState.Visible &&
                            transition.targetState == EnterExitState.Visible
                        Box(if (arrived) Modifier else Modifier.ignoringTaps()) {
                            when (shown.screen) {
                                Screen.Start -> StartScreen(shown, model, language, onLanguage)
                                Screen.Cases -> CaseListScreen(shown, model, back, listScroll)
                                Screen.Case -> shown.open?.let { key(it.owner) { CaseScreen(it, shown, model, back, reload) } }
                            }
                        }
                    }
                }
                }
                val link=model.link
                val indicator=when(link.signal){
                    "CHECKING" -> R.string.link_wait
                    "UP" -> R.string.link_up
                    "SLOW" -> R.string.link_slow
                    "DNS" -> R.string.link_dns
                    "TLS" -> R.string.link_tls
                    "TIMEOUT" -> R.string.link_timeout
                    "NETWORK" -> R.string.link_lost
                    else -> R.string.link_busy
                }
                Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal=16.dp,vertical=4.dp)) {
                    Text(stringResource(indicator)+"  ·  ${link.ok}/${link.sent}  ·  ${link.latency} ms",
                        Modifier.testTag("network.status"), style=MaterialTheme.typography.labelMedium)
                    if(model.draftWarning) Text(stringResource(R.string.link_storage))
                    else if (model.recovered && state.open != null && !state.open.stale && state.open.pending == null)
                        Text(stringResource(R.string.link_recovered))
                }
                }
                when {
                    state.busy -> BusyDialog(if (state.cancellable) model::cancelRead else null)
                    state.error != null -> ErrorDialog(state, model) {
                        model.dismissError()
                        confirmReload = true
                    }
                    confirmReload && state.open != null -> QuestionDialog(
                        title = R.string.reload_title,
                        body = R.string.reload_body,
                        stay = R.string.discard_keep,
                        go = R.string.reload_confirm,
                        onStay = { confirmReload = false },
                        onGo = {
                            confirmReload = false
                            model.reloadCase()
                        },
                    )
                    state.question == Question.DiscardNote -> QuestionDialog(
                        title = R.string.discard_title,
                        body = if (state.open?.pending != null) R.string.pending_leave else R.string.discard_body,
                        stay = R.string.discard_keep,
                        go = R.string.discard_confirm,
                        onStay = model::stay,
                        onGo = model::discardNote,
                    )
                    else -> Unit
                }
            }
        }
    }
}

/** A separate modal window also blocks keyboard input and accessibility actions behind it. */
@Composable
private fun BusyDialog(cancel: (() -> Unit)? = null) {
    Dialog(
        onDismissRequest = {},
        properties = DialogProperties(dismissOnBackPress = false, dismissOnClickOutside = false),
    ) {
        Surface(Modifier.testTag("busy"), shape = MaterialTheme.shapes.large) {
            Row(
                Modifier.padding(24.dp),
                horizontalArrangement = Arrangement.spacedBy(16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                CircularProgressIndicator(Modifier.size(28.dp))
                Text(stringResource(R.string.busy))
                if (cancel != null) TextButton(cancel) { Text(stringResource(R.string.cancel_read)) }
            }
        }
    }
}

@Composable
private fun ErrorDialog(state: DemoState, model: DemoViewModel, requestReload: () -> Unit) {
    val message = when (state.error) {
        "NO_RECEIPTS" -> R.string.no_receipts
        "HOLD" -> R.string.error_hold
        "STORAGE" -> R.string.link_storage
        "DNS" -> R.string.link_dns
        "TLS" -> R.string.link_tls
        "TIMEOUT" -> R.string.link_timeout
        "TEMPORARY" -> R.string.link_busy
        "NETWORK" -> R.string.error_network
        "PENDING" -> R.string.error_save
        "JOURNAL" -> R.string.journal_error
        "LOGIN" -> R.string.error_login
        "DENIED" -> R.string.error_denied
        "LOCKED" -> R.string.error_locked
        "EXPIRED" -> R.string.error_expired
        "PASSWORD" -> R.string.error_password
        "CONFLICT" -> R.string.error_conflict
        "UNAVAILABLE" -> R.string.error_unavailable
        "INVALID" -> R.string.error_invalid
        else -> R.string.error_unknown
    }
    AlertDialog(
        onDismissRequest = model::dismissError,
        title = { Text(stringResource(R.string.error_title)) },
        text = { Text(stringResource(message), Modifier.testTag("error.message")) },
        confirmButton = {
            when {
                state.error == "PENDING" && state.open?.pending != null ->
                    Button(model::verifySave, Modifier.testTag("error.verify")) {
                        Text(stringResource(R.string.check_receipt))
                    }
                state.error == "CONFLICT" && state.open != null ->
                    Button(requestReload, Modifier.testTag("error.reload")) {
                        Text(stringResource(R.string.reload))
                    }
                state.error in setOf("NETWORK","TIMEOUT","TEMPORARY","DNS") && state.screen != Screen.Start ->
                    Button(model::retry, Modifier.testTag("error.retry")) {
                        Text(stringResource(R.string.try_again))
                    }
                else -> Unit
            }
        },
        dismissButton = {
            TextButton(model::dismissError, Modifier.testTag("error.dismiss")) {
                Text(stringResource(R.string.dismiss))
            }
        },
    )
}

/** A short slide in the direction of reading. The old page is gone before the new one is fully there. */
private fun slideTo(forward: Boolean): ContentTransform {
    val way = if (forward) 1 else -1
    val enter = slideInHorizontally(tween(260)) { way * it / 10 } + fadeIn(tween(200, delayMillis = 60))
    val exit = slideOutHorizontally(tween(260)) { -way * it / 10 } + fadeOut(tween(90))
    return enter togetherWith exit
}

/** While a page moves, the next tap was still meant for the page before. A fast double tap opens one page, not two. */
private fun Modifier.ignoringTaps() = pointerInput(Unit) {
    awaitPointerEventScope {
        while (true) awaitPointerEvent(PointerEventPass.Initial).changes.forEach { it.consume() }
    }
}

/** Asks before something is lost. The safe answer stands out, and tapping outside means "stay". */
@Composable
private fun QuestionDialog(title: Int, body: Int, stay: Int, go: Int, onStay: () -> Unit, onGo: () -> Unit) {
    AlertDialog(
        onDismissRequest = onStay,
        title = { Text(stringResource(title)) },
        text = { Text(stringResource(body)) },
        confirmButton = {
            Button(onClick = onStay, modifier = Modifier.testTag("question.stay")) {
                Text(stringResource(stay))
            }
        },
        dismissButton = {
            TextButton(
                onClick = onGo,
                modifier = Modifier.testTag("question.go"),
                colors = ButtonDefaults.textButtonColors(contentColor = Palette.Brick),
            ) {
                Text(stringResource(go))
            }
        },
    )
}
