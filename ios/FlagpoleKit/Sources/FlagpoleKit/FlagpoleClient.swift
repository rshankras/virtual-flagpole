import Foundation

/// Talks to the Django server: reads the signals, and registers a Live Activity's push token.
public struct FlagpoleClient: Sendable {
    public var server: URL
    public var slug: String

    public init(server: URL, slug: String) {
        self.server = server
        self.slug = slug
    }

    public enum ClientError: Error, LocalizedError {
        case status(Int)
        public var errorDescription: String? {
            switch self {
            case .status(let code): "The server answered \(code)."
            }
        }
    }

    private static let session: URLSession = {
        let config = URLSessionConfiguration.ephemeral
        config.timeoutIntervalForRequest = 8
        config.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: config)
    }()

    var stateURL: URL { server.appending(path: "api/e/\(slug)/") }
    var tokenURL: URL { server.appending(path: "api/e/\(slug)/activity-token/") }

    public func state() async throws -> FlagpoleState {
        let (data, response) = try await Self.session.data(from: stateURL)
        try Self.check(response)
        return try JSONDecoder().decode(FlagpoleState.self, from: data)
    }

    public func register(token: String) async throws {
        try await send(method: "POST", token: token)
    }

    public func unregister(token: String) async throws {
        try await send(method: "DELETE", token: token)
    }

    private func send(method: String, token: String) async throws {
        var request = URLRequest(url: tokenURL)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(["token": token])
        let (_, response) = try await Self.session.data(for: request)
        try Self.check(response)
    }

    private static func check(_ response: URLResponse) throws {
        if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
            throw ClientError.status(http.statusCode)
        }
    }

    /// Apple's push token as the hex string the server expects.
    public static func hex(_ token: Data) -> String {
        token.map { String(format: "%02x", $0) }.joined()
    }
}
