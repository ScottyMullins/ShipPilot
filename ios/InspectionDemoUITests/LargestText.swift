import UIKit

/// Tells from the size of a text whether all of its words can be seen. Works on every iOS, but only with the
/// largest text size. Apple's own check for text that is cut off begins with iOS 17.
enum LargestText {
    private struct Style {
        let size: CGFloat
        /// From one line to the next, as Apple lists it for the largest setting.
        let distance: CGFloat
        let weight: UIFont.Weight
    }

    /// The styles of this app: the large titles, the headlines and buttons, and the explanations.
    private static let styles = [
        Style(size: 56, distance: 66, weight: .bold),
        Style(size: 53, distance: 62, weight: .semibold),
        Style(size: 49, distance: 58, weight: .regular),
    ]
    /// These have the size of a headline without being bold.
    private static let plain: Set = ["Sent", "Returned", "Next read fails", "Next save fails"]

    /// The height gives away the style and the number of lines. Those lines have to be enough for the words.
    static func showsAll(of words: String, in place: CGSize) -> Bool {
        for style in styles {
            let font = UIFont.systemFont(ofSize: style.size, weight: plain.contains(words) ? .regular : style.weight)
            let lines = 1 + (place.height - font.lineHeight) / style.distance
            guard lines > 0.9, abs(lines - lines.rounded()) * style.distance <= 1 else { continue }
            let needed = (words as NSString).boundingRect(
                with: CGSize(width: place.width + 0.5, height: .greatestFiniteMagnitude),
                options: .usesLineFragmentOrigin, attributes: [.font: font], context: nil
            )
            return (needed.height / font.lineHeight).rounded() <= lines.rounded()
        }
        return false // no style of this app has lines like these
    }
}
