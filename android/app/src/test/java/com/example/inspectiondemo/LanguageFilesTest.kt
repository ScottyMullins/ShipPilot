package com.example.inspectiondemo

import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.w3c.dom.Element

/** English is the default language. Chinese must have the same texts with the same placeholders. */
class LanguageFilesTest {

    private data class Entry(val text: String, val shared: Boolean)

    private fun strings(folder: String): Map<String, Entry> {
        val file = File("src/main/res/$folder/strings.xml")
        val nodes = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file).getElementsByTagName("string")
        return List(nodes.length) { nodes.item(it) as Element }.associate {
            it.getAttribute("name") to Entry(it.textContent, it.getAttribute("translatable") == "false")
        }
    }

    private val english = strings("values")
    private val chinese = strings("values-zh")
    private val han = Regex("\\p{IsHan}")
    private val placeholder = Regex("%\\d\\$[ds]")

    @Test
    fun everyTextExistsInBothLanguages() {
        assertEquals(english.filterValues { !it.shared }.keys, chinese.keys)
        assertTrue(chinese.values.all { it.text.isNotBlank() })
    }

    @Test
    fun theDefaultTextsAreEnglish() {
        val withHan = english.filterValues { han.containsMatchIn(it.text) }.keys
        assertEquals(setOf("language_chinese"), withHan)
    }

    @Test
    fun placeholdersMatch() {
        for ((name, entry) in chinese) {
            val expected = placeholder.findAll(english.getValue(name).text).map { it.value }.toSortedSet()
            assertEquals(name, expected, placeholder.findAll(entry.text).map { it.value }.toSortedSet())
        }
    }
}
