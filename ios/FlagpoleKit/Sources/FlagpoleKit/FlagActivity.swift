import Foundation

/// What a followed event's Live Activity shows. The server sends this same JSON as the
/// push's content-state (flagpole/api.py, activity_content_state), so the keys must match.
public struct FlagActivityState: Codable, Hashable, Sendable {
    /// Up to three flying signals, the one about racing first.
    public var signals: [FlyingSignal]
    /// When the signals last changed (Unix seconds).
    public var updatedAt: Int

    enum CodingKeys: String, CodingKey {
        case signals
        case updatedAt = "updated_at"
    }

    public init(signals: [FlyingSignal], updatedAt: Int) {
        self.signals = signals
        self.updatedAt = updatedAt
    }

    public init(_ state: FlagpoleState) {
        self.init(signals: Array(state.flying.prefix(3)), updatedAt: state.lastChange)
    }

    /// How long an update counts as current. The server's heartbeat pushes renew it
    /// (flagpole/push.py); when they stop arriving the view shows itself as out of date.
    public static let staleAfter: TimeInterval = 600
    /// How often the app itself renews it while it is open.
    public static let renewEvery: TimeInterval = 240

    public static let staleWarning = "May be out of date: no updates are arriving."
    public static let staleAdvice = "Check the event's flagpole."

    /// "Also flying: L, Y" for the signals after the first.
    public var alsoFlying: String? {
        let rest = signals.dropFirst().map(\.title)
        return rest.isEmpty ? nil : "Also flying: " + rest.joined(separator: ", ")
    }
}

#if canImport(ActivityKit) && os(iOS)
import ActivityKit

public struct FlagActivityAttributes: ActivityAttributes {
    public typealias ContentState = FlagActivityState

    public var eventSlug: String
    public var eventName: String

    public init(eventSlug: String, eventName: String) {
        self.eventSlug = eventSlug
        self.eventName = eventName
    }
}
#endif

/// The link a tap on the Live Activity opens: flagpole://event/<slug>
public enum FlagpoleLink {
    public static let scheme = "flagpole"

    public static func url(slug: String) -> URL {
        URL(string: "\(scheme)://event/\(slug)")!
    }

    public static func slug(from url: URL) -> String? {
        guard url.scheme == scheme, url.host() == "event" else { return nil }
        let slug = url.lastPathComponent
        return slug.isEmpty || slug == "/" ? nil : slug
    }
}
