/// The parcel drawing is divided into equal cells, so a marked part is easy to repeat and to describe.
enum PictureGrid {
    static let columns = 4
    static let rows = 3
}

struct Cell: Hashable {
    let column: Int
    let row: Int

    /// The cell under a point, given as fractions of the picture. A point outside counts as the nearest cell.
    static func at(x: Double, y: Double) -> Cell {
        func index(_ fraction: Double, of count: Int) -> Int {
            guard fraction > 0 else { return 0 }
            return min(Int(min(fraction, 1) * Double(count)), count - 1)
        }
        return Cell(column: index(x, of: PictureGrid.columns), row: index(y, of: PictureGrid.rows))
    }
}

/// A rectangular part of the picture. All four edges name cells that belong to it.
struct Portion: Equatable {
    let left: Int
    let top: Int
    let right: Int
    let bottom: Int

    static let whole = Portion(left: 0, top: 0, right: PictureGrid.columns - 1, bottom: PictureGrid.rows - 1)

    static func between(_ a: Cell, _ b: Cell) -> Portion {
        Portion(
            left: min(a.column, b.column),
            top: min(a.row, b.row),
            right: max(a.column, b.column),
            bottom: max(a.row, b.row)
        )
    }

    var columns: Int { right - left + 1 }
    var rows: Int { bottom - top + 1 }

    func contains(_ cell: Cell) -> Bool {
        (left...right).contains(cell.column) && (top...bottom).contains(cell.row)
    }
}
