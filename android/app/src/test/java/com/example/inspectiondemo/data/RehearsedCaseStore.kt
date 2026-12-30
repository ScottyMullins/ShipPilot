package com.example.inspectiondemo.data

import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Portion

/** The two switches under "Demo tools". Each one makes a single later read or save fail. */
class RehearsedFailures {
    var nextRead = false
    var nextSave = false

    fun clear() {
        nextRead = false
        nextSave = false
    }
}

/** Passes everything on to [store], except for the one read or save that was asked to fail. */
class RehearsedCaseStore(
    private val store: CaseStore,
    private val failures: RehearsedFailures,
) : CaseStore {
    override fun listCases(): List<CaseRecord> {
        read()
        return store.listCases()
    }

    override fun openCase(reference: String): CaseRecord {
        read()
        return store.openCase(reference)
    }

    override fun savePortion(reference: String, portion: Portion?) {
        save()
        store.savePortion(reference, portion)
    }

    override fun saveNote(reference: String, note: String) {
        save()
        store.saveNote(reference, note)
    }

    override fun reset() {
        failures.clear()
        store.reset()
    }

    private fun read() {
        if (failures.nextRead) {
            failures.nextRead = false
            throw LocalReadException()
        }
    }

    private fun save() {
        if (failures.nextSave) {
            failures.nextSave = false
            throw LocalSaveException()
        }
    }
}
