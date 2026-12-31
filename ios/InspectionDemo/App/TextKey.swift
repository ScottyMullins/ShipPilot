/// The name of every text in the app. The words are in Localizable.strings, in English and in Chinese.
enum TextKey: String, CaseIterable {
    // Same in every language, so the launcher always shows the English name
    case appName = "app_name"
    case languageEnglish = "language_english"
    case languageChinese = "language_chinese"

    // Start
    case demoLabel = "demo_label"
    case demoPromise = "demo_promise"
    case startTitle = "start_title"
    case roleInspector = "role_inspector"
    case roleInspectorHint = "role_inspector_hint"
    case roleReviewer = "role_reviewer"
    case roleReviewerHint = "role_reviewer_hint"
    case toolsTitle = "tools_title"
    case toolsFailRead = "tools_fail_read"
    case toolsFailSave = "tools_fail_save"
    case resetDemo = "reset_demo"
    case resetDone = "reset_done"

    // Cases
    case casesTitle = "cases_title"
    case changeRole = "change_role"
    case searchLabel = "search_label"
    case searchClear = "search_clear"
    case searchEmpty = "search_empty"
    case readFailed = "read_failed"
    case openFailed = "open_failed"
    case readFailedHint = "read_failed_hint"
    case tryAgain = "try_again"
    case markerPreview = "marker_preview"
    case markerNote = "marker_note"

    // Weight
    case backToCases = "back_to_cases"
    case weightTitle = "weight_title"
    case weightSent = "weight_sent"
    case weightReturned = "weight_returned"
    case weightGrams = "weight_grams"
    case weightNoReading = "weight_no_reading"
    case resultLess = "result_less"
    case resultMore = "result_more"
    case resultEqual = "result_equal"
    case resultMissing = "result_missing"
    case detailLess = "detail_less"
    case detailMore = "detail_more"
    case detailEqual = "detail_equal"
    case detailMissing = "detail_missing"
    case detailZero = "detail_zero"
    case detailNeutral = "detail_neutral"

    // Parcel
    case parcelTitle = "parcel_title"
    case markHint = "mark_hint"
    case markRange = "mark_range"
    case markCancel = "mark_cancel"
    case markConfirm = "mark_confirm"
    case markReset = "mark_reset"
    case pictureOriginal = "picture_original"
    case picturePreview = "picture_preview"
    case previewNone = "preview_none"

    // Note
    case noteTitle = "note_title"
    case notePlaceholder = "note_placeholder"
    case noteSave = "note_save"
    case noteUnsaved = "note_unsaved"
    case noteSaved = "note_saved"
    case noteTooLong = "note_too_long"
    case saveFailed = "save_failed"

    // Questions
    case discardTitle = "discard_title"
    case discardBody = "discard_body"
    case discardKeep = "discard_keep"
    case discardConfirm = "discard_confirm"
    case resetTitle = "reset_title"
    case resetBody = "reset_body"
    case resetCancel = "reset_cancel"
    case resetConfirm = "reset_confirm"

    // Screen reader
    case spokenDrawing = "spoken_drawing"
    case spokenDrawingMarked = "spoken_drawing_marked"
    case spokenEnlarged = "spoken_enlarged"
    case spokenCell = "spoken_cell"
    case spokenCellMark = "spoken_cell_mark"
    case spokenCellExtend = "spoken_cell_extend"

    // Hosted service
    case onlineHint
    case account
    case passcode
    case newPass
    case confirmPass
    case signIn
    case signOut
    case testSite
    case connected
    case changePass
    case noRole
    case simulation
    case desk
    case source
    case findCases
    case noneFound
    case previous
    case next
    case sharedSaved
    case readAI
    case noAI
    case assistOnly
    case wrongSite
    case noService
    case loginError
    case lockError
    case passwordError
    case expiredError
    case noAccess
    case staleError
    case invalidError
    case uncertain
    case logoutError
    case working
    case linkUp
    case linkWait
    case linkSlow
    case linkLost
    case linkTLS
    case linkDNS
    case linkTimeout
    case linkBusy
    case linkRecovered
    case linkStorage
}
