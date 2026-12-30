package com.example.inspectiondemo

import com.example.inspectiondemo.data.FixtureDecoder
import com.example.inspectiondemo.data.LocalReadException
import com.example.inspectiondemo.domain.ParcelCase
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class FixtureDecoderTest {

    private fun file(
        schema: String = "1",
        synthetic: String = "true",
        unit: String = "\"g\"",
        cases: String = """{"reference": "X", "sent": 1, "returned": 2}""",
    ) = """{"schema": $schema, "synthetic": $synthetic, "weightUnit": $unit, "cases": [$cases]}"""

    private fun refuses(text: String) {
        assertThrows(text, LocalReadException::class.java) { FixtureDecoder.decode(text) }
    }

    @Test
    fun readsACase() = assertEquals(listOf(ParcelCase("X", 1, 2)), FixtureDecoder.decode(file()))

    @Test
    fun keepsNullAndZeroApart() {
        val text = file(
            cases = """{"reference": "N", "sent": 1, "returned": null}, {"reference": "Z", "sent": 1, "returned": 0}""",
        )
        assertEquals(listOf(ParcelCase("N", 1, null), ParcelCase("Z", 1, 0)), FixtureDecoder.decode(text))
    }

    @Test
    fun refusesABrokenFile() {
        refuses("")
        refuses("not json")
        refuses("{}")
        refuses(file(cases = ""))
    }

    @Test
    fun refusesAnotherSchemaUnitOrRealData() {
        refuses(file(schema = "2"))
        refuses(file(unit = "\"kg\""))
        refuses(file(synthetic = "false"))
    }

    @Test
    fun refusesWeightsThatAreNotWholeGrams() {
        refuses(file(cases = """{"reference": "X", "sent": -1, "returned": 2}"""))
        refuses(file(cases = """{"reference": "X", "sent": 1.5, "returned": 2}"""))
        refuses(file(cases = """{"reference": "X", "sent": "1", "returned": 2}"""))
    }

    @Test
    fun refusesACaseWithAMissingFieldInsteadOfGuessing() {
        refuses(file(cases = """{"reference": "X", "sent": 1}"""))
        refuses(file(cases = """{"sent": 1, "returned": 2}"""))
        refuses(file(cases = """{"reference": " ", "sent": 1, "returned": 2}"""))
    }

    @Test
    fun refusesTheSameReferenceTwice() {
        val same = """{"reference": "X", "sent": 1, "returned": 2}"""
        refuses(file(cases = "$same, $same"))
    }
}
