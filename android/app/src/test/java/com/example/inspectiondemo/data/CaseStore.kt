package com.example.inspectiondemo.data

import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Portion

/** Everything the app can do with cases. All of it happens on this phone. */
interface CaseStore {
    /** @throws LocalReadException if the bundled cases cannot be read */
    fun listCases(): List<CaseRecord>

    /** @throws LocalReadException if the case cannot be read */
    fun openCase(reference: String): CaseRecord

    /** Keeps the part the inspector marked, or removes it when [portion] is null. @throws LocalSaveException */
    fun savePortion(reference: String, portion: Portion?)

    /** @throws LocalSaveException if the note cannot be kept */
    fun saveNote(reference: String, note: String)

    /** Goes back to the bundled cases and forgets every note and marked part. */
    fun reset()
}

class LocalReadException(cause: Throwable? = null) : Exception("Local read failed", cause)

class LocalSaveException : Exception("Local save failed")
