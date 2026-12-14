import ActivityKit
import FlagpoleKit
import Foundation
import Observation

/// The app's state: the event's signals from the server, and the Live Activity that
/// follows the event on the Lock Screen.
@MainActor
@Observable
final class FlagpoleModel {
    /// Change with the server sheet, or at launch with `-server http://192.168.1.5:8765`.
    var serverText: String {
        didSet { UserDefaults.standard.set(serverText, forKey: "server") }
    }
    var slug: String {
        didSet { UserDefaults.standard.set(slug, forKey: "slug") }
    }

    private(set) var state: FlagpoleState?
    private(set) var lastOK: Date?
    private(set) var connectionLost = false
    private(set) var problem: String?

    /// The Live Activity on the Lock Screen, while the event is followed.
    private var activity: Activity<FlagActivityAttributes>?
    private(set) var followProblem: String?
    /// The push token the server has accepted. Until it has one, the Lock Screen only
    /// updates while the app is open.
    private var registeredToken: String?
    private var lastActivityUpdate = Date.distantPast
    private var pollTask: Task<Void, Never>?

    var following: Bool { activity != nil }
    var pushReady: Bool { registeredToken != nil }

    init() {
        let defaults = UserDefaults.standard
        serverText = defaults.string(forKey: "server") ?? "http://localhost:8765"
        slug = defaults.string(forKey: "slug") ?? "demo"
    }

    var client: FlagpoleClient? {
        guard let url = URL(string: serverText.trimmingCharacters(in: .whitespaces)),
              url.scheme == "http" || url.scheme == "https", url.host() != nil else { return nil }
        return FlagpoleClient(server: url, slug: slug)
    }

    var activitiesAllowed: Bool { ActivityAuthorizationInfo().areActivitiesEnabled }

    // MARK: Launch and polling

    func launch() async {
        // A Live Activity started earlier keeps running after the app quits: pick it up again.
        activity = Activity<FlagActivityAttributes>.activities.first { $0.activityState == .active }
        await refresh()
        if ProcessInfo.processInfo.arguments.contains("--follow"), !following {
            await setFollowing(true)
        }
        startPolling()
    }

    func startPolling() {
        guard pollTask == nil else { return }
        pollTask = Task { [weak self] in
            // Check straight away on coming back to the screen, then every 3 s.
            while !Task.isCancelled {
                await self?.refresh()
                try? await Task.sleep(for: .seconds(3))
            }
        }
    }

    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
    }

    func refresh() async {
        guard let client else {
            problem = "The server address is not valid."
            connectionLost = true
            return
        }
        do {
            let new = try await client.state()
            let changed = new.version != state?.version
            state = new
            lastOK = .now
            connectionLost = false
            problem = nil
            await syncLockScreen(changed: changed)
        } catch {
            // Leaving the screen cancels the request in flight: that is not a lost connection.
            if error is CancellationError || (error as? URLError)?.code == .cancelled { return }
            connectionLost = true
            problem = error.localizedDescription
        }
    }

    /// A new server or event from settings. Stops following first, while the old address is
    /// still set, so the push token is removed from the server that actually holds it.
    func changeServer(to server: String, slug newSlug: String) async {
        if following { await setFollowing(false) }
        serverText = server
        slug = newSlug
        state = nil
        lastOK = nil
        await refresh()
    }

    // MARK: Following on the Lock Screen

    func setFollowing(_ on: Bool) async {
        followProblem = nil
        if on { await follow() } else { await unfollow() }
    }

    private func follow() async {
        guard let state else {
            followProblem = "Can't follow until the signals have loaded."
            return
        }
        guard activitiesAllowed else {
            followProblem = "Live Activities are off for Flagpole. Turn them on in Settings, Flagpole."
            return
        }
        do {
            activity = try Activity.request(
                attributes: FlagActivityAttributes(eventSlug: state.event.slug, eventName: state.event.name),
                content: ActivityContent(state: FlagActivityState(state),
                                         staleDate: .now + FlagActivityState.staleAfter),
                pushType: .token)
            lastActivityUpdate = .now
            await syncLockScreen(changed: false)
        } catch {
            followProblem = "Couldn't start the Lock Screen view: \(error.localizedDescription)"
        }
    }

    /// Runs after every successful refresh (every 3 s while the app is open) and keeps three
    /// things true: the app notices when the Lock Screen view has gone, the view shows the
    /// current signals, and the server has the view's push token.
    private func syncLockScreen(changed: Bool) async {
        guard let activity else { return }

        // Swiped away on the Lock Screen, or ended by iOS after its 8-hour limit.
        if activity.activityState == .ended || activity.activityState == .dismissed {
            await unfollow()
            followProblem = "The Lock Screen view was closed. Turn Follow on again to bring it back."
            return
        }

        // Show a change at once; otherwise renew the "still current" date now and then.
        // (When the app is closed, the server's pushes and heartbeats do both.)
        let renewDue = Date.now.timeIntervalSince(lastActivityUpdate) > FlagActivityState.renewEvery
        if let state, changed || renewDue {
            lastActivityUpdate = .now
            await Self.update(activityID: activity.id, with: FlagActivityState(state))
        }

        // iOS hands out the push token a moment after the view starts, and may replace it.
        // A registration that fails is simply tried again on the next refresh.
        if let token = activity.pushToken.map(FlagpoleClient.hex), token != registeredToken, let client {
            do {
                try await client.register(token: token)
                registeredToken = token
            } catch {
                followProblem = "Couldn't register for push updates: \(error.localizedDescription)"
                return
            }
            if followProblem?.hasPrefix("Couldn't register") == true { followProblem = nil }
        }
    }

    private func unfollow() async {
        if let registeredToken, let client {
            try? await client.unregister(token: registeredToken)
        }
        registeredToken = nil
        for activity in Activity<FlagActivityAttributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
        activity = nil
    }

    /// Activity isn't Sendable, so it is looked up again off the main actor rather than passed.
    private nonisolated static func update(activityID: String, with state: FlagActivityState) async {
        guard let activity = Activity<FlagActivityAttributes>.activities.first(where: { $0.id == activityID }) else { return }
        await activity.update(ActivityContent(state: state, staleDate: .now + FlagActivityState.staleAfter))
    }
}
