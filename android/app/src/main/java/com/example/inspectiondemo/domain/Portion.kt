package com.example.inspectiondemo.domain

import kotlin.math.max
import kotlin.math.min

/** The parcel drawing is divided into equal cells, so a marked part is easy to repeat and to describe. */
const val PICTURE_COLUMNS = 4
const val PICTURE_ROWS = 3

data class Cell(val column: Int, val row: Int) {
    companion object {
        /** The cell under a point, given as fractions of the picture. A point outside counts as the nearest cell. */
        fun at(x: Float, y: Float) = Cell(
            column = (x * PICTURE_COLUMNS).toInt().coerceIn(0, PICTURE_COLUMNS - 1),
            row = (y * PICTURE_ROWS).toInt().coerceIn(0, PICTURE_ROWS - 1),
        )
    }
}

/** A rectangular part of the picture. All four edges name cells that belong to it. */
data class Portion(val left: Int, val top: Int, val right: Int, val bottom: Int) {
    val columns get() = right - left + 1
    val rows get() = bottom - top + 1

    operator fun contains(cell: Cell) = cell.column in left..right && cell.row in top..bottom

    companion object {
        fun between(a: Cell, b: Cell) = Portion(
            left = min(a.column, b.column),
            top = min(a.row, b.row),
            right = max(a.column, b.column),
            bottom = max(a.row, b.row),
        )
    }
}
