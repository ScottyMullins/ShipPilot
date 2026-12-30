package com.example.inspectiondemo

import com.example.inspectiondemo.data.InMemoryCaseStore
import com.example.inspectiondemo.data.LocalReadException
import com.example.inspectiondemo.data.LocalSaveException
import com.example.inspectiondemo.data.RehearsedCaseStore
import com.example.inspectiondemo.data.RehearsedFailures
import com.example.inspectiondemo.domain.Portion
import com.example.inspectiondemo.domain.matching
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class CaseStoreTest {

    private val store = InMemoryCaseStore(::bundledFixtures)
    private val all = listOf("DEMO-A", "DEMO-B", "DEMO-C", "DEMO-D", "DEMO-E")

    private fun references(query: String) = store.listCases().matching(query).map { it.parcel.reference }

    @Test
    fun listsTheBundledCasesInOrder() = assertEquals(all, references(""))

    @Test
    fun findsCasesByReference() {
        assertEquals(listOf("DEMO-C"), references("DEMO-C"))
        assertEquals(listOf("DEMO-C"), references("demo c"))
        assertEquals(listOf("DEMO-C"), references("  c "))
        assertEquals(emptyList<String>(), references("DEMO-X"))
        assertEquals(all, references("demo"))
        assertEquals(all, references("   "))
    }

    @Test
    fun keepsNotesAndPartsWithTheirCaseAndKeepsTheOrder() {
        store.listCases()
        store.saveNote("DEMO-B", "Tape is loose")
        store.savePortion("DEMO-B", Portion(0, 0, 1, 1))

        assertEquals("Tape is loose", store.openCase("DEMO-B").note)
        assertEquals(Portion(0, 0, 1, 1), store.openCase("DEMO-B").portion)
        assertEquals("", store.openCase("DEMO-A").note)
        assertNull(store.openCase("DEMO-A").portion)
        assertEquals(all, references(""))
    }

    @Test
    fun resetForgetsNotesAndParts() {
        store.listCases()
        store.saveNote("DEMO-A", "Note")
        store.savePortion("DEMO-A", Portion(0, 0, 0, 0))
        store.reset()

        assertEquals("", store.openCase("DEMO-A").note)
        assertNull(store.openCase("DEMO-A").portion)
        assertEquals(all, references(""))
    }

    @Test
    fun aNewStoreStartsFromTheBundledCases() {
        store.listCases()
        store.saveNote("DEMO-A", "Note")
        assertEquals("", InMemoryCaseStore(::bundledFixtures).openCase("DEMO-A").note)
    }

    @Test
    fun anUnknownCaseIsAnErrorAndNothingIsInvented() {
        assertThrows(LocalReadException::class.java) { store.openCase("DEMO-X") }
        assertThrows(LocalSaveException::class.java) { store.saveNote("DEMO-X", "Note") }
        assertEquals(all, references(""))
    }

    @Test
    fun aFileThatCannotBeReadIsALocalReadFailure() {
        val broken = InMemoryCaseStore { throw IOException("gone") }
        assertThrows(LocalReadException::class.java) { broken.listCases() }
    }

    @Test
    fun aRehearsedReadFailureHappensOnce() {
        val failures = RehearsedFailures().apply { nextRead = true }
        val rehearsed = RehearsedCaseStore(store, failures)
        assertThrows(LocalReadException::class.java) { rehearsed.listCases() }
        assertFalse(failures.nextRead)
        assertEquals(5, rehearsed.listCases().size)
    }

    @Test
    fun aRehearsedSaveFailureHappensOnceAndKeepsTheOldNote() {
        val failures = RehearsedFailures()
        val rehearsed = RehearsedCaseStore(store, failures)
        rehearsed.listCases()
        rehearsed.saveNote("DEMO-A", "First")
        failures.nextSave = true

        assertThrows(LocalSaveException::class.java) { rehearsed.saveNote("DEMO-A", "Second") }
        assertEquals("First", rehearsed.openCase("DEMO-A").note)
        rehearsed.saveNote("DEMO-A", "Second")
        assertEquals("Second", rehearsed.openCase("DEMO-A").note)
    }
}
