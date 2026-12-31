import Foundation
import CryptoKit

struct Connectivity {
    var label: TextKey = .linkWait
    var attempted = 0
    var successful = 0
    var failures = 0
    var latency = 0
    var pause: UInt64 { UInt64(failures == 0 ? 45 : min(60, 1 << failures)) * 1_000_000_000 }

    static func diagnosis(_ error: Error) -> TextKey {
        guard let code = (error as? URLError)?.code else { return .linkBusy }
        switch code {
        case .cannotFindHost, .dnsLookupFailed: return .linkDNS
        case .secureConnectionFailed, .serverCertificateHasBadDate, .serverCertificateUntrusted,
             .serverCertificateHasUnknownRoot, .serverCertificateNotYetValid,
             .appTransportSecurityRequiresSecureConnection, .clientCertificateRequired: return .linkTLS
        case .timedOut: return .linkTimeout
        default: return .linkLost
        }
    }

    static func transient(_ error: Error) -> Bool {
        guard let code = (error as? URLError)?.code else { return false }
        return [.timedOut, .networkConnectionLost, .cannotConnectToHost, .cannotFindHost,
                .dnsLookupFailed, .notConnectedToInternet].contains(code)
    }

    mutating func observe(_ problem: TextKey?, ms: Int) {
        latency = max(0, ms)
        attempted += 1
        if let problem {
            label = problem
            failures = min(failures + 1, 6)
        } else {
            label = latency >= 2000 ? .linkSlow : .linkUp
            successful += 1
            failures = 0
        }
    }
}

struct LocalEdit: Codable {
    var created = Date()
    let version: String
    let command: String?
    let note: String
    let area: [Int]?

    init(version: String, command: String?, note: String, portion: Portion?) {
        self.version = version
        self.command = command
        self.note = note
        area = portion.map { [$0.left,$0.top,$0.right,$0.bottom] }
    }

    var portion: Portion? {
        guard let a = area, a.count == 4, a[0] >= 0, a[0] <= a[2], a[2] < 4,
              a[1] >= 0, a[1] <= a[3], a[3] < 3 else { return nil }
        return Portion(left: a[0], top: a[1], right: a[2], bottom: a[3])
    }
}

/// Only the current operator's unsaved edit, never a session, original note or attachment.
struct DraftVault {
    let root: URL
    static let lifetime: TimeInterval = 7 * 86400
    init(root: URL) { self.root = root }
    static var application: DraftVault {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return DraftVault(root: base.appendingPathComponent("drafts-v1", isDirectory: true))
    }
    func file(_ scope: [String]) throws -> URL {
        let name = SHA256.hash(data: try JSONEncoder().encode(scope)).map { String(format: "%02x", $0) }.joined()
        return root.appendingPathComponent(name)
    }
    func save(_ edit: LocalEdit?, scope: [String]) throws {
        let fm = FileManager.default
        let target = try file(scope)
        guard let edit else {
            if fm.fileExists(atPath: target.path) { try fm.removeItem(at: target) }
            return
        }
        guard edit.note.utf8.count <= 65536 else { throw ServiceError.invalid }
        var dir = root
        try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        var options = URLResourceValues()
        options.isExcludedFromBackup = true
        try dir.setResourceValues(options)
        try JSONEncoder().encode(edit).write(to: target, options: [.atomic,.completeFileProtection])
    }
    func load(scope: [String]) throws -> LocalEdit? {
        let target = try file(scope)
        guard FileManager.default.fileExists(atPath: target.path) else { return nil }
        let value = try JSONDecoder().decode(LocalEdit.self, from: Data(contentsOf: target))
        guard (0...Self.lifetime).contains(-value.created.timeIntervalSinceNow) else {
            try save(nil, scope: scope)
            return nil
        }
        guard value.area == nil || value.portion != nil else { throw ServiceError.invalid }
        return value
    }
    func prune() {
        let fm = FileManager.default
        guard let files = try? fm.contentsOfDirectory(at: root, includingPropertiesForKeys: [.contentModificationDateKey]) else { return }
        for file in files where file.lastPathComponent.count == 64 {
            if let stamp = try? file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate,
               stamp.timeIntervalSinceNow < -Self.lifetime { try? fm.removeItem(at: file) }
        }
    }
}
