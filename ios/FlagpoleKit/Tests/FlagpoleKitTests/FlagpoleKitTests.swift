import Foundation
import Testing
@testable import FlagpoleKit

private func fixture(_ name: String) throws -> Data {
    let url = try #require(Bundle.module.url(forResource: name, withExtension: "json", subdirectory: "Fixtures"))
    return try Data(contentsOf: url)
}

@Test func decodesTheServersState() throws {
    // Captured from the Django server's /api/e/demo/.
    let state = try JSONDecoder().decode(FlagpoleState.self, from: fixture("state"))
    #expect(state.event.slug == "demo")
    #expect(!state.flying.isEmpty)
    #expect(state.disclaimer.contains("official signals"))
    #expect(state.lastChange == state.log.first?.at)
    for item in state.log {
        #expect(!item.code.isEmpty)
        #expect(["raised", "lowered", "withdrawn", "restored"].contains(item.action))
    }
}

@Test func decodesThePushContentState() throws {
    // Captured from the server's push payload: the Live Activity must decode it unchanged.
    let push = try JSONSerialization.jsonObject(with: fixture("push")) as! [String: Any]
    let aps = push["aps"] as! [String: Any]
    let content = try JSONSerialization.data(withJSONObject: aps["content-state"]!)
    let state = try JSONDecoder().decode(FlagActivityState.self, from: content)
    #expect(state.signals.count <= 3)
    #expect(state.updatedAt > 1_700_000_000)
    #expect(aps["event"] as? String == "update")
}

@Test func contentStateRoundTripsWithTheServersKeys() throws {
    let state = FlagActivityState(
        signals: [FlyingSignal(id: 1, code: "AP", title: "AP", meaning: "Racing is postponed.",
                               flags: ["AP"], raisedAt: 1_797_000_000)],
        updatedAt: 1_797_000_100)
    let json = String(data: try JSONEncoder().encode(state), encoding: .utf8)!
    #expect(json.contains("\"updated_at\""))
    #expect(json.contains("\"raised_at\""))
    #expect(try JSONDecoder().decode(FlagActivityState.self, from: Data(json.utf8)) == state)
}

@Test func alsoFlyingListsTheRest() {
    func sig(_ id: Int, _ title: String) -> FlyingSignal {
        FlyingSignal(id: id, code: title, title: title, meaning: "", flags: [title], raisedAt: 0)
    }
    #expect(FlagActivityState(signals: [sig(1, "AP")], updatedAt: 0).alsoFlying == nil)
    #expect(FlagActivityState(signals: [sig(1, "AP"), sig(2, "L"), sig(3, "Y")], updatedAt: 0).alsoFlying
            == "Also flying: L, Y")
}

@Test(arguments: ["AP", "A", "N", "L", "Y"])
func everyFlagHasParts(code: String) {
    #expect(!FlagGeometry.parts(for: code, number: nil).isEmpty)
    #expect(!FlagGeometry.outline(for: code).isEmpty)
}

@Test(arguments: Array(1...9))
func everyNumeralPennantIsDrawn(number: Int) {
    let parts = FlagGeometry.parts(for: "NUM", number: number)
    #expect(parts.count >= 2 || number == 3 || number == 5)
    #expect(FlagGeometry.size(for: "NUM").width == 150)
}

@Test func boardsNameTheirMessage() {
    #expect(SignalFlags.boardText(code: "NEXT_FLIGHT", number: 4) == "Flight 4")
    #expect(SignalFlags.boardText(code: "NEXT_FLIGHT", number: nil) == "Flight n")
    #expect(SignalFlags.boardText(code: "RESUMES", number: nil) == "Racing soon")
}

@Test func linkRoundTrips() {
    let url = FlagpoleLink.url(slug: "demo")
    #expect(url.absoluteString == "flagpole://event/demo")
    #expect(FlagpoleLink.slug(from: url) == "demo")
    #expect(FlagpoleLink.slug(from: URL(string: "https://example.com/event/demo")!) == nil)
}

@Test func clientBuildsTheServersAddresses() {
    let client = FlagpoleClient(server: URL(string: "http://192.168.1.5:8765")!, slug: "demo")
    #expect(client.stateURL.absoluteString == "http://192.168.1.5:8765/api/e/demo/")
    #expect(client.tokenURL.absoluteString == "http://192.168.1.5:8765/api/e/demo/activity-token/")
    #expect(FlagpoleClient.hex(Data([0x0a, 0xff])) == "0aff")
}

@Test func shortTitlesFitTheIsland() {
    func sig(_ code: String, _ title: String, _ n: Int? = nil) -> FlyingSignal {
        FlyingSignal(id: 1, code: code, title: title, meaning: "", flags: [], number: n, raisedAt: 0)
    }
    #expect(sig("AP_NUM", "AP over 4", 4).shortTitle == "AP/4")
    #expect(sig("N_A", "N over A").shortTitle == "N over A")
    #expect(sig("Y", "Y").shortTitle == "Y")
    #expect(sig("NEXT_FLIGHT", "Next flight 12", 12).shortTitle == "Flight 12")
    #expect(sig("RESUMES", "Racing resumes soon").shortTitle == "Soon")
}
