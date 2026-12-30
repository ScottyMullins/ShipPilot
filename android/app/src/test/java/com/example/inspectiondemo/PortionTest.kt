package com.example.inspectiondemo

import com.example.inspectiondemo.domain.Cell
import com.example.inspectiondemo.domain.Portion
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PortionTest {

    @Test
    fun findsTheCellUnderAPoint() {
        assertEquals(Cell(0, 0), Cell.at(0f, 0f))
        assertEquals(Cell(1, 1), Cell.at(0.3f, 0.5f))
        assertEquals(Cell(3, 2), Cell.at(0.99f, 0.99f))
    }

    @Test
    fun aPointOutsideCountsAsTheNearestCell() {
        assertEquals(Cell(0, 0), Cell.at(-0.4f, -2f))
        assertEquals(Cell(3, 2), Cell.at(1f, 1f))
        assertEquals(Cell(3, 0), Cell.at(7f, -1f))
    }

    @Test
    fun draggingInAnyDirectionGivesTheSamePart() {
        val expected = Portion(left = 1, top = 0, right = 3, bottom = 2)
        assertEquals(expected, Portion.between(Cell(1, 0), Cell(3, 2)))
        assertEquals(expected, Portion.between(Cell(3, 2), Cell(1, 0)))
        assertEquals(expected, Portion.between(Cell(3, 0), Cell(1, 2)))
        assertEquals(3, expected.columns)
        assertEquals(3, expected.rows)
    }

    @Test
    fun knowsWhichCellsBelongToIt() {
        val part = Portion(left = 1, top = 0, right = 2, bottom = 1)
        assertTrue(Cell(1, 0) in part)
        assertTrue(Cell(2, 1) in part)
        assertFalse(Cell(0, 0) in part)
        assertFalse(Cell(2, 2) in part)
    }
}
