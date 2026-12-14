import Foundation

// The JSON the Django server sends (flagpole/api.py). Times are Unix seconds, so decoding
// needs no date strategy: ActivityKit decodes push content with a decoder we can't configure.

public struct FlyingSignal: Codable, Hashable, Sendable, Identifiable {
    public var id: Int
    public var code: String
    public var title: String
    public var meaning: String
    public var note: String
    /// "flag" or "message"
    public var kind: String
    /// Flags top to bottom, e.g. ["AP", "NUM"]; empty for an event message.
    public var flags: [String]
    public var number: Int?
    public var raisedAt: Int
    /// The time on the event's own clock, e.g. "14:05", as the web screens show it.
    public var raisedTime: String?

    enum CodingKeys: String, CodingKey {
        case id, code, title, meaning, note, kind, flags, number
        case raisedAt = "raised_at"
        case raisedTime = "raised_time"
    }

    public init(id: Int, code: String, title: String, meaning: String, note: String = "",
                kind: String = "flag", flags: [String], number: Int? = nil, raisedAt: Int) {
        self.id = id
        self.code = code
        self.title = title
        self.meaning = meaning
        self.note = note
        self.kind = kind
        self.flags = flags
        self.number = number
        self.raisedAt = raisedAt
    }

    public var isMessage: Bool { kind == "message" }
    public var raisedDate: Date { Date(timeIntervalSince1970: TimeInterval(raisedAt)) }
    public var kindLabel: String { isMessage ? "Event message" : "Flag signal" }

    /// For the Dynamic Island's few characters: "N over A", "Flight 4", "AP/4". A title of
    /// up to 8 characters fits as it is (and "N/A" would read as "not applicable").
    public var shortTitle: String {
        switch code {
        case "NEXT_FLIGHT": "Flight \(number.map(String.init) ?? "")"
        case "RESUMES": "Soon"
        default: title.count <= 8 ? title : title.replacingOccurrences(of: " over ", with: "/")
        }
    }
}

public struct LogItem: Codable, Hashable, Sendable, Identifiable {
    public var id: Int
    public var at: Int
    /// raised, lowered, withdrawn or restored
    public var action: String
    public var actionText: String
    public var code: String
    public var title: String
    public var kind: String
    public var flags: [String]
    public var number: Int?

    enum CodingKeys: String, CodingKey {
        case id, at, action, code, title, kind, flags, number
        case actionText = "action_text"
    }

    public var date: Date { Date(timeIntervalSince1970: TimeInterval(at)) }
    public var isRaise: Bool { action == "raised" || action == "restored" }
}

public struct EventInfo: Codable, Hashable, Sendable {
    public var name: String
    public var slug: String
    public var date: String
    public var signalStation: String

    enum CodingKeys: String, CodingKey {
        case name, slug, date
        case signalStation = "signal_station"
    }
}

public struct FlagpoleState: Codable, Hashable, Sendable {
    public var event: EventInfo
    /// Changes whenever anything is hoisted or lowered.
    public var version: String
    public var checkedAt: Int
    public var flying: [FlyingSignal]
    public var log: [LogItem]
    public var disclaimer: String

    enum CodingKeys: String, CodingKey {
        case event, version, flying, log, disclaimer
        case checkedAt = "checked_at"
    }

    /// When the signals last changed: the newest log entry, or now if nothing happened yet.
    public var lastChange: Int { log.first?.at ?? checkedAt }
}

public enum FlagpoleText {
    public static let noSignals = "No signals"
    public static let onSchedule = "Racing is on schedule."

    public static func time(_ unix: Int) -> String {
        Date(timeIntervalSince1970: TimeInterval(unix)).formatted(date: .omitted, time: .shortened)
    }

    /// The event's clock when the server sent it; otherwise the phone's.
    public static func time(of signal: FlyingSignal) -> String {
        signal.raisedTime ?? time(signal.raisedAt)
    }

    public static func upSince(_ signal: FlyingSignal) -> String {
        "Up since \(time(of: signal))"
    }
}
