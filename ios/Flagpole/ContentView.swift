import FlagpoleKit
import SwiftUI

/// The app's one screen: what is flying, the Follow switch, and today's log.
struct ContentView: View {
    @Bindable var model: FlagpoleModel
    @State private var showingServer = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if model.connectionLost { ConnectionBanner(model: model) }
                    if let state = model.state {
                        FollowCard(model: model)
                        signals(state)
                            .opacity(model.connectionLost ? 0.45 : 1)
                            .saturation(model.connectionLost ? 0 : 1)
                        LogSection(log: state.log)
                        Text("\(state.disclaimer) Here: \(state.event.signalStation).")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    } else if !model.connectionLost {
                        ProgressView("Loading signals…").frame(maxWidth: .infinity).padding(.top, 60)
                    }
                }
                .padding()
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle(model.state?.event.name ?? "Flagpole")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                Button("Server", systemImage: "gearshape") { showingServer = true }
            }
            .refreshable { await model.refresh() }
            .sheet(isPresented: $showingServer) { ServerSheet(model: model) }
        }
    }

    @ViewBuilder
    private func signals(_ state: FlagpoleState) -> some View {
        VStack(spacing: 12) {
            if state.flying.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Text(FlagpoleText.noSignals).font(.title.bold())
                    Text(FlagpoleText.onSchedule).font(.title3)
                }
                .foregroundStyle(Color.green.mix(with: .black, by: 0.45))
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
                .background(Color.green.opacity(0.12), in: .rect(cornerRadius: 16))
                .overlay(RoundedRectangle(cornerRadius: 16).stroke(.green, lineWidth: 2))
            }
            ForEach(Array(state.flying.enumerated()), id: \.element.id) { index, signal in
                SignalCard(signal: signal, big: index == 0)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel("Signals flying now")
    }
}

private struct SignalCard: View {
    let signal: FlyingSignal
    let big: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 14) {
                SignalFlags(signal, height: big ? 56 : 36)
                VStack(alignment: .leading, spacing: 2) {
                    Text(signal.kindLabel.uppercased())
                        .font(.caption2.weight(.semibold))
                        .foregroundStyle(.secondary)
                    Text(signal.title)
                        .font(big ? .largeTitle.weight(.black) : .title2.weight(.black))
                        .minimumScaleFactor(0.6)
                }
            }
            Text(signal.meaning)
                .font(big ? .title3.weight(.medium) : .body.weight(.medium))
                .fixedSize(horizontal: false, vertical: true)
            if !signal.note.isEmpty {
                Text(signal.note)
                    .padding(8)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color(.secondarySystemFill), in: .rect(cornerRadius: 8))
            }
            HStack(spacing: 4) {
                Text(FlagpoleText.upSince(signal))
                Text("(\(signal.raisedDate, format: .relative(presentation: .named)))")
                    .foregroundStyle(.secondary)
            }
            .font(.subheadline)
        }
        .padding(big ? 18 : 14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(.systemBackground), in: .rect(cornerRadius: 16))
        .overlay(RoundedRectangle(cornerRadius: 16)
            .stroke(signal.isMessage ? Color.gray : Color.primary, lineWidth: 2))
        .accessibilityElement(children: .combine)
    }
}

private struct FollowCard: View {
    @Bindable var model: FlagpoleModel
    @State private var busy = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Toggle(isOn: Binding(
                get: { model.following },
                set: { on in
                    busy = true
                    Task { await model.setFollowing(on); busy = false }
                }
            )) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Follow on Lock Screen").font(.headline)
                    Text(subtitle).font(.subheadline).foregroundStyle(.secondary)
                }
            }
            .disabled(busy)
            if let problem = model.followProblem {
                Text(problem).font(.footnote).foregroundStyle(.orange)
            }
        }
        .padding(14)
        .background(Color(.systemBackground), in: .rect(cornerRadius: 16))
    }

    private var subtitle: String {
        if !model.following { return "Shows the current signal on the Lock Screen while the phone is locked." }
        return model.pushReady
            ? "On. Signal changes reach the Lock Screen with the app closed."
            : "On. Updates while this app is open."
    }
}

private struct ConnectionBanner: View {
    let model: FlagpoleModel

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("Connection lost").font(.headline)
            if let last = model.lastOK {
                Text("Last updated at \(last.formatted(date: .omitted, time: .standard)). The signals below may have changed since. Check the flagpole.")
            } else {
                Text("Can't reach the flagpole at \(model.serverText). Check the server address (gear button).")
            }
            if let problem = model.problem {
                Text(problem).font(.caption).foregroundStyle(.secondary)
            }
        }
        .font(.subheadline)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(Color.yellow.opacity(0.25), in: .rect(cornerRadius: 12))
        .overlay(RoundedRectangle(cornerRadius: 12).stroke(.orange, lineWidth: 2))
        .accessibilityElement(children: .combine)
    }
}

private struct LogSection: View {
    let log: [LogItem]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Today's log").font(.headline)
            VStack(spacing: 0) {
                if log.isEmpty {
                    Text("Nothing hoisted yet today.")
                        .foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(12)
                }
                ForEach(log) { item in
                    HStack(spacing: 10) {
                        Text(FlagpoleText.time(item.at))
                            .font(.subheadline.monospacedDigit())
                            .frame(width: 64, alignment: .leading)
                        SignalFlags(item, height: 12).frame(width: 34, alignment: .leading)
                        Text(item.title).fontWeight(.semibold)
                        Text(item.actionText).foregroundStyle(item.isRaise ? Color.blue : Color.secondary)
                        Spacer(minLength: 0)
                    }
                    .font(.subheadline)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .accessibilityElement(children: .combine)
                    if item.id != log.last?.id { Divider().padding(.leading, 12) }
                }
            }
            .background(Color(.systemBackground), in: .rect(cornerRadius: 12))
        }
    }
}

private struct ServerSheet: View {
    @Bindable var model: FlagpoleModel
    @Environment(\.dismiss) private var dismiss
    @State private var server = ""
    @State private var slug = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("http://192.168.1.5:8765", text: $server)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("demo", text: $slug)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                } header: {
                    Text("Server and event")
                } footer: {
                    Text("The address of the Mac running the flagpole server, and the event's short name from its web address (/e/demo/ is \"demo\").")
                }
            }
            .navigationTitle("Server")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        let newServer = server.trimmingCharacters(in: .whitespaces)
                        let newSlug = slug.trimmingCharacters(in: .whitespaces)
                        Task { await model.changeServer(to: newServer, slug: newSlug) }
                        dismiss()
                    }
                    .disabled(server.isEmpty || slug.isEmpty)
                }
            }
            .onAppear {
                server = model.serverText
                slug = model.slug
            }
        }
    }
}
