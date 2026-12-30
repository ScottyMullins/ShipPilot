package com.example.inspectiondemo.ui

import androidx.annotation.DrawableRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.inspectiondemo.DemoState
import com.example.inspectiondemo.DemoViewModel
import com.example.inspectiondemo.R
import com.example.inspectiondemo.domain.CaseRecord

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CaseListScreen(state: DemoState, model: DemoViewModel, onBack: () -> Unit, scroll: LazyListState) {
    val focus = LocalFocusManager.current
    val clear: () -> Unit = {
        focus.clearFocus()
        model.clearSearch()
    }
    val submit: () -> Unit = {
        focus.clearFocus()
        model.submitSearch()
    }
    val refresh: () -> Unit = {
        focus.clearFocus()
        model.refresh()
    }
    PageFrame(
        bar = { RoleBar(R.drawable.ic_swap, stringResource(R.string.change_role), state.role, onBack) },
    ) {
        LazyColumn(
            modifier = Modifier.weight(1f).widthIn(max = PageWidth + 32.dp).fillMaxWidth().testTag("cases.list"),
            state = scroll,
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    PageTitle(stringResource(R.string.cases_title), Modifier.align(Alignment.CenterVertically))
                    TextButton(refresh, Modifier.heightIn(min = 48.dp).testTag("cases.refresh")) {
                        Text(stringResource(R.string.refresh))
                    }
                }
            }
            item {
                SourcePicker(state.source) {
                    focus.clearFocus()
                    if (it != state.source) model.changeSource(it)
                }
            }
            item { SearchField(state.query, model::search, clear, submit) }
            item {
                FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    if (state.listReady) Text(
                        stringResource(R.string.search_total, state.total),
                        Modifier.align(Alignment.CenterVertically),
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Button(submit, Modifier.heightIn(min = 48.dp).testTag("search.submit")) {
                        Text(stringResource(R.string.search_submit))
                    }
                }
            }
            if (!state.listReady && !state.busy && state.error == null) {
                item {
                    Panel(Modifier.testTag("cases.failed")) {
                        Text(stringResource(R.string.list_failed))
                        OutlinedButton(refresh, Modifier.testTag("cases.retry")) {
                            Text(stringResource(R.string.refresh))
                        }
                    }
                }
            } else if (state.listReady && state.visibleCases.isEmpty()) {
                item { EmptySearch(state.listedQuery, clear) }
            }
            items(state.visibleCases) { record ->
                CaseCard(record) {
                    focus.clearFocus()
                    model.openCase(record.parcel.reference)
                }
            }
            if (state.listReady && (state.total > state.pageSize || state.page > 1)) {
                item {
                    Pager(state) {
                        focus.clearFocus()
                        model.goPage(it)
                    }
                }
            }
        }
    }
}

@Composable
private fun SourcePicker(source: String, choose: (String) -> Unit) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        color = Color.White,
        border = BorderStroke(1.dp, Palette.Line),
    ) {
        Row(Modifier.selectableGroup().padding(4.dp), verticalAlignment = Alignment.CenterVertically) {
            listOf("SIM", "DESK").forEach { key ->
                val selected = source == key
                Text(
                    text = sourceName(key),
                    color = if (selected) Color.White else Palette.Ink,
                    textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.labelLarge,
                    modifier = Modifier.weight(1f).testTag("source.$key")
                        .clip(MaterialTheme.shapes.small)
                        .background(if (selected) MaterialTheme.colorScheme.primary else Color.Transparent)
                        .selectable(selected, role = Role.RadioButton, onClick = { choose(key) })
                        .heightIn(min = 48.dp).wrapContentHeight().padding(6.dp),
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Pager(state: DemoState, go: (Int) -> Unit) {
    val pages = ((state.total - 1) / state.pageSize.coerceAtLeast(1) + 1).coerceAtLeast(1)
    FlowRow(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        OutlinedButton(
            { go(state.page - 1) },
            Modifier.heightIn(min = 48.dp).testTag("page.previous"),
            enabled = state.page > 1,
        ) { Text(stringResource(R.string.previous_page)) }
        Text(
            stringResource(R.string.current_page, state.page, pages),
            Modifier.align(Alignment.CenterVertically).testTag("page.current"),
            style = MaterialTheme.typography.labelLarge,
        )
        OutlinedButton(
            { go(state.page + 1) },
            Modifier.heightIn(min = 48.dp).testTag("page.next"),
            enabled = state.page < pages,
        ) { Text(stringResource(R.string.next_page)) }
    }
}

@Composable
private fun SearchField(query: String, onSearch: (String) -> Unit, onClear: () -> Unit, submit: () -> Unit) {
    OutlinedTextField(
        value = query,
        onValueChange = onSearch,
        modifier = Modifier.fillMaxWidth().testTag("search.field").named(R.string.search_label),
        label = { FieldLabel(R.string.search_label) },
        leadingIcon = { Icon(painterResource(R.drawable.ic_search), contentDescription = null) },
        trailingIcon = {
            if (query.isNotEmpty()) {
                IconButton(onClick = onClear, modifier = Modifier.testTag("search.clear")) {
                    Icon(painterResource(R.drawable.ic_clear), stringResource(R.string.search_clear))
                }
            }
        },
        singleLine = true,
        shape = MaterialTheme.shapes.medium,
        keyboardOptions = KeyboardOptions(
            capitalization = KeyboardCapitalization.Characters,
            autoCorrectEnabled = false,
            imeAction = ImeAction.Search,
        ),
        keyboardActions = KeyboardActions(onSearch = { submit() }),
    )
}

/** A pasted page of text would push the button out of sight, so only its start is repeated. */
private const val SHOWN_QUERY = 40

private fun String.startOf(length: Int): String =
    if (codePointCount(0, this.length) <= length) this else substring(0, offsetByCodePoints(0, length)) + "…"

@Composable
private fun EmptySearch(query: String, onClear: () -> Unit) {
    Panel(Modifier.testTag("search.empty")) {
        Box(
            modifier = Modifier
                .align(Alignment.CenterHorizontally)
                .size(88.dp)
                .background(MaterialTheme.colorScheme.primaryContainer, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                painter = painterResource(R.drawable.ic_search),
                contentDescription = null,
                modifier = Modifier.size(44.dp),
                tint = MaterialTheme.colorScheme.primary,
            )
        }
        Text(
            text = if (query.isBlank()) stringResource(R.string.no_cases)
                else stringResource(R.string.search_empty, query.startOf(SHOWN_QUERY)),
            modifier = Modifier.fillMaxWidth(),
            textAlign = TextAlign.Center,
            style = MaterialTheme.typography.titleMedium,
        )
        if (query.isNotBlank()) Button(
            onClick = onClear,
            modifier = Modifier
                .align(Alignment.CenterHorizontally)
                .heightIn(min = 48.dp)
                .testTag("search.empty.clear"),
        ) {
            Text(stringResource(R.string.search_clear))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CaseCard(record: CaseRecord, onOpen: () -> Unit) {
    val parcel = record.parcel
    val roomForPicture = LocalDensity.current.fontScale <= 1.5f
    val spoken = listOfNotNull(
        parcel.reference,
        stageName(record.stage),
        resultText(parcel.comparison),
        if (record.portion != null) stringResource(R.string.marker_preview) else null,
        if (record.note.isNotEmpty()) stringResource(R.string.marker_note) else null,
    ).joinToString()
    Surface(
        onClick = onOpen,
        modifier = Modifier
            .fillMaxWidth()
            .testTag("case.${parcel.reference}")
            .semantics { contentDescription = spoken },
        shape = MaterialTheme.shapes.large,
        color = Color.White,
        contentColor = Palette.Ink,
        border = BorderStroke(1.dp, Palette.Line),
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (roomForPicture) ParcelPicture(parcel.reference, Modifier.width(76.dp), marked = record.portion, fades = false)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(parcel.reference, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
                    if (record.portion != null) Marker(R.drawable.ic_frame, stringResource(R.string.marker_preview))
                    if (record.note.isNotEmpty()) Marker(R.drawable.ic_note, stringResource(R.string.marker_note))
                }
                Text(
                    text = stageName(record.stage),
                    color = Palette.InkSoft,
                    style = MaterialTheme.typography.bodySmall,
                )
                WeightBar(parcel.sentGrams, parcel.returnedGrams, false, Modifier.fillMaxWidth().height(8.dp))
                WeightBar(parcel.returnedGrams, parcel.sentGrams, true, Modifier.fillMaxWidth().height(8.dp))
            }
            ResultBadge(parcel.comparison, size = 40.dp, spoken = resultText(parcel.comparison))
        }
    }
}

@Composable
private fun Marker(@DrawableRes icon: Int, spoken: String) = Icon(
    painter = painterResource(icon),
    contentDescription = spoken,
    modifier = Modifier.size(22.dp),
    tint = MaterialTheme.colorScheme.primary,
)
