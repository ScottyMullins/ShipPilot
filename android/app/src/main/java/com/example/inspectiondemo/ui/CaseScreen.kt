package com.example.inspectiondemo.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.changedToUp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.inspectiondemo.DemoRole
import com.example.inspectiondemo.DemoState
import com.example.inspectiondemo.DemoViewModel
import com.example.inspectiondemo.LONGEST_NOTE
import com.example.inspectiondemo.OpenCase
import com.example.inspectiondemo.R
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Cell
import com.example.inspectiondemo.domain.PICTURE_COLUMNS
import com.example.inspectiondemo.domain.PICTURE_ROWS
import com.example.inspectiondemo.domain.Portion

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun CaseScreen(open: OpenCase, state: DemoState, model: DemoViewModel, onBack: () -> Unit, reload: () -> Unit) {
    val viewer = state.role
    val record = open.record
    Page(
        bar = { RoleBar(R.drawable.ic_back, stringResource(R.string.back_to_cases), viewer, onBack) },
    ) {
        Column {
            PageTitle(record.parcel.reference, Modifier.testTag("case.title"))
            FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(
                    stringResource(R.string.case_stage, sourceName(state.source), stageName(record.stage)),
                    Modifier.align(Alignment.CenterVertically).testTag("case.stage"),
                    color = viewer.accent,
                    style = MaterialTheme.typography.titleSmall,
                )
                if (open.pending == null) TextButton(reload, Modifier.heightIn(min = 48.dp).testTag("case.reload")) {
                    Text(stringResource(R.string.refresh))
                }
            }
        }
        if (open.pending != null) {
            Panel {
                StatusLine(R.drawable.ic_alert, stringResource(R.string.error_save),
                    Modifier.testTag("save.pending"), color = Palette.Brick, urgent = true)
                Button(model::verifySave, Modifier.testTag("save.verify")) {
                    Text(stringResource(R.string.check_receipt))
                }
            }
            return@Page
        }
        if (open.stale) {
            StatusLine(R.drawable.ic_alert, stringResource(R.string.error_conflict),
                Modifier.testTag("save.stale"), color = Palette.Brick, urgent = true)
        } else if (open.confirmed) {
            StatusLine(R.drawable.ic_check,
                stringResource(if (open.superseded) R.string.saved_newer else R.string.note_saved),
                Modifier.testTag("save.confirmed"), color = MaterialTheme.colorScheme.primary)
        }
        BoxWithConstraints {
            if (maxWidth >= 640.dp) {
                Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    Stack(Modifier.weight(1f)) {
                        WeightPanel(record.parcel)
                        if (viewer == DemoRole.Reviewer) {
                            AdvicePanel(state, model)
                            NotePanel(open, model)
                        }
                    }
                    Stack(Modifier.weight(1f)) {
                        if (viewer == DemoRole.Reviewer || open.stale) ComparePanel(record) else MarkPanel(open, model)
                    }
                }
            } else {
                Stack(Modifier) {
                    WeightPanel(record.parcel)
                    if (viewer == DemoRole.Reviewer) {
                        ComparePanel(record)
                        AdvicePanel(state, model)
                        NotePanel(open, model)
                    } else if (open.stale) {
                        ComparePanel(record)
                    } else {
                        MarkPanel(open, model)
                    }
                }
            }
        }
    }
}

@Composable
private fun Stack(modifier: Modifier, content: @Composable ColumnScope.() -> Unit) =
    Column(modifier, verticalArrangement = Arrangement.spacedBy(16.dp), content = content)

// Inspector

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun MarkPanel(open: OpenCase, model: DemoViewModel) {
    val reference = open.record.parcel.reference
    val confirmed = open.record.portion
    val mark = open.mark
    Panel {
        PanelTitle(stringResource(R.string.parcel_title))
        IllustrationNotice()
        MarkingPicture(
            reference = reference,
            shown = mark?.portion ?: confirmed,
            marking = mark != null,
            onStart = { model.startMark(open.owner, it) },
            onExtend = { model.extendMark(open.owner, it) },
            modifier = Modifier.align(Alignment.CenterHorizontally),
        )
        StatusLine(
            icon = R.drawable.ic_frame,
            text = if (mark == null) stringResource(R.string.mark_hint) else rangeText(mark.portion),
            modifier = Modifier.testTag("mark.status"),
        )
        if (open.saveFailed) SaveFailed()
        if (mark != null) {
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedButton({ model.cancelMark(open.owner) }, Modifier.heightIn(min = 48.dp).testTag("mark.cancel")) {
                    Text(stringResource(R.string.mark_cancel))
                }
                Button({ model.confirmMark(open.owner) }, Modifier.heightIn(min = 48.dp).testTag("mark.confirm")) {
                    Text(stringResource(R.string.mark_confirm))
                }
            }
        }
        if (confirmed != null) {
            PanelTitle(stringResource(R.string.picture_preview))
            PartPicture(reference, confirmed, Modifier.align(Alignment.CenterHorizontally).heightIn(max = 260.dp))
            if (mark == null) {
                OutlinedButton({ model.resetMark(open.owner) }, Modifier.heightIn(min = 48.dp).testTag("mark.reset")) {
                    Text(stringResource(R.string.mark_reset))
                }
            }
        }
        if (mark != null) Text(stringResource(R.string.draft_notice), style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun rangeText(portion: Portion) = stringResource(
    R.string.mark_range,
    portion.top + 1,
    portion.bottom + 1,
    portion.left + 1,
    portion.right + 1,
)

/**
 * The drawing the inspector marks. A tap marks one cell and a drag marks a rectangle.
 * A screen reader gets every cell as a button of its own, so nobody has to drag.
 */
@Composable
private fun MarkingPicture(
    reference: String,
    shown: Portion?,
    marking: Boolean,
    onStart: (Cell) -> Unit,
    onExtend: (Cell) -> Unit,
    modifier: Modifier,
) {
    val start by rememberUpdatedState(onStart)
    val extend by rememberUpdatedState(onExtend)
    // Leaves room to scroll past the picture, even on a phone held sideways
    val maxHeight = with(LocalDensity.current) { (LocalWindowInfo.current.containerSize.height * 0.55f).toDp() }
    Box(
        modifier
            .testTag("picture.marking")
            .heightIn(max = maxHeight.coerceAtLeast(168.dp))
            .aspectRatio(PICTURE_COLUMNS.toFloat() / PICTURE_ROWS)
            .pointerInput(Unit) {
                fun cellAt(point: Offset) = Cell.at(point.x / size.width, point.y / size.height)
                awaitEachGesture {
                    val down = awaitFirstDown()
                    var dragging = false
                    // Follows the first finger until it leaves. Other fingers change nothing.
                    while (true) {
                        val finger = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        if (finger.isConsumed) break
                        val moved = (finger.position - down.position).getDistance() > viewConfiguration.touchSlop
                        if (!dragging && (moved || finger.changedToUp())) {
                            dragging = true
                            start(cellAt(down.position))
                        }
                        val lifted = finger.changedToUp()
                        if (dragging && moved) extend(cellAt(finger.position))
                        if (dragging) finger.consume()
                        if (lifted) break
                    }
                }
            }
            // After the touch area, so that a finger may start in the round corners too
            .clip(MaterialTheme.shapes.medium)
            .background(Palette.Paper),
    ) {
        ParcelPicture(reference, Modifier.fillMaxSize(), marked = shown, showCells = true)
        CellTargets(shown, marking, onStart, onExtend)
    }
}

@Composable
private fun CellTargets(
    shown: Portion?,
    marking: Boolean,
    onStart: (Cell) -> Unit,
    onExtend: (Cell) -> Unit,
) {
    val markLabel = stringResource(R.string.spoken_cell_mark)
    val extendLabel = stringResource(R.string.spoken_cell_extend)
    Column(Modifier.fillMaxSize()) {
        repeat(PICTURE_ROWS) { row ->
            Row(Modifier.weight(1f).fillMaxWidth()) {
                repeat(PICTURE_COLUMNS) { column ->
                    val cell = Cell(column, row)
                    val name = stringResource(R.string.spoken_cell, row + 1, column + 1)
                    Box(
                        Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .testTag("cell.${row + 1}.${column + 1}")
                            .semantics {
                                contentDescription = name
                                role = Role.Button
                                selected = shown != null && cell in shown
                                onClick(markLabel) {
                                    onStart(cell)
                                    true
                                }
                                if (marking) {
                                    customActions = listOf(
                                        CustomAccessibilityAction(extendLabel) {
                                            onExtend(cell)
                                            true
                                        },
                                    )
                                }
                            },
                    )
                }
            }
        }
    }
}

// Reviewer

@Composable
private fun IllustrationNotice() {
    Text(
        text = stringResource(R.string.illustration_notice),
        color = Palette.InkSoft,
        style = MaterialTheme.typography.bodyMedium,
        modifier = Modifier.testTag("picture.notice"),
    )
}

/** Read the last available server advice. This screen never initiates an analysis or a decision. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AdvicePanel(state: DemoState, model: DemoViewModel) {
    if (!state.canReadAdvice || state.advice == null) return
    Panel(Modifier.testTag("advice.panel"), color = Palette.PlumSoft, border = Palette.PlumSoft) {
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PanelTitle(
                stringResource(
                    when (state.adviceMode) {
                        "SIM" -> R.string.advice_sim
                        "CLOUD" -> R.string.advice_cloud
                        else -> R.string.advice_title
                    },
                ),
                Modifier.align(Alignment.CenterVertically),
            )
            OutlinedButton(
                model::refreshAdvice, Modifier.heightIn(min = 48.dp).testTag("advice.refresh"),
            ) {
                Text(stringResource(R.string.advice_refresh))
            }
        }
        Text(
            text = state.advice.ifBlank { stringResource(R.string.advice_empty) },
            modifier = Modifier.testTag("advice.text"),
            style = MaterialTheme.typography.bodyLarge,
        )
        Text(
            stringResource(R.string.advice_hint),
            color = Palette.Plum,
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

/** Both pictures next to each other, or below each other when the space is narrow or the text is large. */
@Composable
private fun ComparePanel(record: CaseRecord) {
    val reference = record.parcel.reference
    val original = @Composable {
        PanelTitle(stringResource(R.string.picture_original))
        ParcelPicture(
            reference = reference,
            modifier = Modifier
                .testTag("picture.original")
                .fillMaxWidth()
                .clip(MaterialTheme.shapes.medium)
                .background(Palette.Paper),
            marked = record.portion,
            fades = false, // the original stays as it is; only the frame shows where the preview comes from
            spoken = stringResource(
                if (record.portion == null) R.string.spoken_drawing else R.string.spoken_drawing_marked,
                reference,
            ),
        )
    }
    val preview = @Composable {
        PanelTitle(stringResource(R.string.picture_preview))
        if (record.portion == null) {
            NoPreview()
        } else {
            PartPicture(reference, record.portion, Modifier.heightIn(max = 260.dp))
        }
    }
    Panel {
        IllustrationNotice()
        BoxWithConstraints {
            if (maxWidth >= 250.dp && LocalDensity.current.fontScale <= 1.5f) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Column(Modifier.weight(1f), Arrangement.spacedBy(8.dp)) { original() }
                    Column(Modifier.weight(1f), Arrangement.spacedBy(8.dp)) { preview() }
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    original()
                    preview()
                }
            }
        }
    }
}

@Composable
private fun PartPicture(reference: String, portion: Portion, modifier: Modifier) = ParcelPicture(
    reference = reference,
    modifier = modifier
        .testTag("picture.preview")
        .clip(MaterialTheme.shapes.medium)
        .background(Palette.Paper)
        .border(2.dp, MaterialTheme.colorScheme.primary, MaterialTheme.shapes.medium),
    part = portion,
    spoken = stringResource(R.string.spoken_enlarged, reference),
)

@Composable
private fun NoPreview() {
    Column(
        modifier = Modifier
            .testTag("preview.none")
            .fillMaxWidth()
            .clip(MaterialTheme.shapes.medium)
            .background(MaterialTheme.colorScheme.primaryContainer)
            .padding(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(
            painter = painterResource(R.drawable.ic_frame),
            contentDescription = null,
            modifier = Modifier.size(36.dp),
            tint = MaterialTheme.colorScheme.primary,
        )
        Text(
            text = stringResource(R.string.preview_none),
            color = MaterialTheme.colorScheme.primary,
            textAlign = TextAlign.Center,
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun NotePanel(open: OpenCase, model: DemoViewModel) {
    val focus = LocalFocusManager.current
    Panel {
        // Above the field, so that the keyboard never covers them
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PanelTitle(stringResource(R.string.note_title), Modifier.align(Alignment.CenterVertically))
            Button(
                onClick = {
                    focus.clearFocus()
                    model.saveNote(open.owner)
                },
                modifier = Modifier.heightIn(min = 48.dp).testTag("note.save"),
                enabled = open.canSave,
            ) {
                Text(stringResource(R.string.note_save))
            }
        }
        when {
            open.noteTooLong -> StatusLine(
                icon = R.drawable.ic_alert,
                text = stringResource(R.string.note_too_long, open.noteLength, LONGEST_NOTE),
                modifier = Modifier.testTag("note.tooLong"),
                color = Palette.Brick,
            )
            open.composing -> StatusLine(
                icon = R.drawable.ic_note,
                text = stringResource(R.string.finish_input),
                modifier = Modifier.testTag("note.composing"),
            )
            open.invalidNote -> StatusLine(icon = R.drawable.ic_alert,
                text = stringResource(R.string.error_invalid), color = Palette.Brick)
            open.saveFailed -> SaveFailed()
            open.noteChanged -> StatusLine(
                icon = R.drawable.ic_note,
                text = stringResource(R.string.note_unsaved),
                modifier = Modifier.testTag("note.status"),
            )
            open.record.note.isNotEmpty() -> StatusLine(
                icon = R.drawable.ic_check,
                text = stringResource(R.string.note_saved),
                modifier = Modifier.testTag("note.saved"),
                color = MaterialTheme.colorScheme.primary,
            )
        }
        OutlinedTextField(
            value = open.editor,
            onValueChange = { model.editNote(open.owner, it) },
            readOnly = open.stale,
            modifier = Modifier.fillMaxWidth().testTag("note.field").named(R.string.note_placeholder),
            label = { FieldLabel(R.string.note_placeholder) },
            isError = open.saveFailed || open.noteTooLong || open.invalidNote,
            minLines = 3,
            maxLines = 8,
            shape = MaterialTheme.shapes.medium,
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        )
        Text(stringResource(R.string.draft_notice), style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun SaveFailed() = StatusLine(
    icon = R.drawable.ic_alert,
    text = stringResource(R.string.save_failed),
    modifier = Modifier.testTag("save.failed"),
    color = Palette.Brick,
    urgent = true,
)
