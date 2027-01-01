package com.example.inspectiondemo

import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.data.Pending
import androidx.compose.ui.text.input.TextFieldValue
import com.example.inspectiondemo.domain.Cell
import com.example.inspectiondemo.domain.Portion
import com.example.inspectiondemo.domain.matching

enum class DemoRole { Inspector, Reviewer }

enum class Screen { Start, Cases, Case }

/** Something the app must not do without asking first. */
enum class Question { DiscardNote }

/** A part being marked: from the first cell touched to the latest one. */
data class Mark(val start: Cell, val end: Cell) {
    val portion get() = Portion.between(start, end)
}

/** Longer notes stay in the field, but have to be shortened before they can be saved. */
const val LONGEST_NOTE = 500

/** The case on screen, with input that has not been saved yet. */
data class OpenCase(
    val record: CaseRecord,
    val mark: Mark? = null,
    val editor: TextFieldValue = TextFieldValue(record.note),
    val saveFailed: Boolean = false,
    val pending: Pending? = null,
    val confirmed: Boolean = false,
    val superseded: Boolean = false,
    val stale: Boolean = false,
    val owner: Any = Any(),
) {
    /** What would be saved. Spaces and empty lines around a note do not belong to it. */
    val note get() = editor.text.trim()
    val noteChanged get() = note != record.note
    val composing get() = editor.composition != null
    val dirty get() = editor.text != record.note || mark != null || saveFailed || pending != null
    val invalidNote get() = note.toByteArray().toString(Charsets.UTF_8) != note ||
        note.any { it.isISOControl() && it != '\n' }
    val canSave get() = !composing && !stale && pending == null && noteChanged && !noteTooLong && !invalidNote

    /** Counted the way people count: an emoji outside the basic characters is one, not two. */
    val noteLength get() = note.codePointCount(0, note.length)
    val noteTooLong get() = noteLength > LONGEST_NOTE
}

/** Everything the screens show. It holds plain values only: no JSON and no files. */
data class DemoState(
    val screen: Screen = Screen.Start,
    val role: DemoRole? = null,
    val cases: List<CaseRecord> = emptyList(),
    val query: String = "",
    val listedQuery: String = "",
    val listReady: Boolean = false,
    val open: OpenCase? = null,
    val question: Question? = null,
    val username: String = "",
    val mustChange: Boolean = false,
    val connectionChecked: Boolean = false,
    val roles: Set<DemoRole> = emptySet(),
    val busy: Boolean = false,
    val error: String? = null,
    val page: Int = 1,
    val total: Int = 0,
    val pageSize: Int = 20,
    val source: String = "SIM",
    val advice: String? = null,
    val adviceMode: String? = null,
    val canReadAdvice: Boolean = false,
    val locked: Boolean = false,
    val cancellable: Boolean = false,
    val resumeFailed: Boolean = false,
) {
    val visibleCases get() = cases
}
