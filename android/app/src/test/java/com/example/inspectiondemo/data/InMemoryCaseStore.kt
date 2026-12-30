package com.example.inspectiondemo.data

import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Portion
import java.io.IOException

/**
 * Reads the bundled cases once and keeps them, with all notes and marked parts, in memory.
 * Nothing is written to the phone, so closing the app forgets everything.
 */
class InMemoryCaseStore(private val readFixtures: () -> String) : CaseStore {
    private var records: Map<String, CaseRecord>? = null

    override fun listCases(): List<CaseRecord> = loaded().values.toList()

    override fun openCase(reference: String): CaseRecord =
        loaded()[reference] ?: throw LocalReadException()

    override fun savePortion(reference: String, portion: Portion?) =
        change(reference) { it.copy(portion = portion) }

    override fun saveNote(reference: String, note: String) =
        change(reference) { it.copy(note = note) }

    override fun reset() {
        records = null
    }

    private fun loaded(): Map<String, CaseRecord> =
        records ?: FixtureDecoder.decode(fixtures())
            .associate { it.reference to CaseRecord(it) }
            .also { records = it }

    private fun fixtures(): String = try {
        readFixtures()
    } catch (error: IOException) {
        throw LocalReadException(error)
    }

    private fun change(reference: String, edit: (CaseRecord) -> CaseRecord) {
        val current = records?.get(reference) ?: throw LocalSaveException()
        records = records.orEmpty() + (reference to edit(current))
    }
}
