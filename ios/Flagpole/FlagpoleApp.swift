import FlagpoleKit
import SwiftUI

@main
struct FlagpoleApp: App {
    @State private var model = FlagpoleModel()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            ContentView(model: model)
                .task { await model.launch() }
                .onChange(of: scenePhase) { _, phase in
                    // Poll only while on screen; the Lock Screen gets its updates by push.
                    if phase == .active { model.startPolling() } else { model.stopPolling() }
                }
        }
    }
}
