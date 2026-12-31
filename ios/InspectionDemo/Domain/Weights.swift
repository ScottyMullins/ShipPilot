/// What two readings say about each other. It never says why they differ.
enum WeightComparison: Equatable {
    /// At least one weight was not measured, so there is nothing to compare.
    case missing
    case equal
    case less(grams: Int)
    case more(grams: Int)
}

/// 0 g is a reading like any other. Only nil means that nobody measured.
func compareWeights(sent: Int?, returned: Int?) -> WeightComparison {
    guard let sent, let returned else { return .missing }
    if returned < sent { return .less(grams: sent - returned) }
    if returned > sent { return .more(grams: returned - sent) }
    return .equal
}
