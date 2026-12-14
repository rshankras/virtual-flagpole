import ActivityKit
import FlagpoleKit
import SwiftUI
import WidgetKit

/// The followed event's signals on the Lock Screen and in the Dynamic Island.
/// Same flags and words as the app and the web page, all from the server.
struct FlagLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: FlagActivityAttributes.self) { context in
            LockScreenView(eventName: context.attributes.eventName, state: context.state, isStale: context.isStale)
                .activityBackgroundTint(Color.black.opacity(0.8))
                .activitySystemActionForegroundColor(.white)
                .widgetURL(FlagpoleLink.url(slug: context.attributes.eventSlug))
        } dynamicIsland: { context in
            let top = context.state.signals.first
            return DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    if let top {
                        SignalFlags(top, height: 22).padding(.leading, 4)
                    } else {
                        Image(systemName: "checkmark.circle.fill").font(.title).foregroundStyle(.green)
                    }
                }
                DynamicIslandExpandedRegion(.trailing) {
                    if let top {
                        Text(FlagpoleText.time(of: top))
                            .font(.title3.monospacedDigit())
                            .foregroundStyle(.secondary)
                            .padding(.trailing, 4)
                    }
                }
                DynamicIslandExpandedRegion(.center) {
                    Text(top?.title ?? FlagpoleText.noSignals)
                        .font(.title2.weight(.black))
                        .lineLimit(1)
                        .minimumScaleFactor(0.6)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(top?.meaning ?? FlagpoleText.onSchedule)
                            .font(.subheadline)
                            .lineLimit(3)
                        if context.isStale {
                            Text("\(FlagActivityState.staleWarning) \(FlagActivityState.staleAdvice)")
                                .font(.caption.weight(.semibold))
                                .foregroundStyle(.yellow)
                        } else if let also = context.state.alsoFlying {
                            Text(also).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 4)
                }
            } compactLeading: {
                // Only the top flag: two stacked flags are too small to read here,
                // and the title beside it names the whole signal.
                if let top, top.isMessage {
                    SignalFlags(top, height: 16)
                } else if let top, let first = top.flags.first {
                    FlagView(code: first, number: top.number).frame(height: 16)
                } else {
                    Image(systemName: "flag.fill").foregroundStyle(.green)
                }
            } compactTrailing: {
                // A question mark, in yellow, once updates have stopped arriving.
                Text((top?.shortTitle ?? "Clear") + (context.isStale ? "?" : ""))
                    .font(.caption.bold())
                    .foregroundStyle(context.isStale ? .yellow : .white)
                    .lineLimit(1)
                    .fixedSize()
            } minimal: {
                if let top, let first = top.flags.first {
                    FlagView(code: first, number: top.number).frame(height: 12)
                } else {
                    Image(systemName: "flag.fill").foregroundStyle(top == nil ? .green : .orange)
                }
            }
            .widgetURL(FlagpoleLink.url(slug: context.attributes.eventSlug))
        }
    }
}

private struct LockScreenView: View {
    let eventName: String
    let state: FlagActivityState
    /// True once the stale date has passed: no push or heartbeat has renewed it.
    let isStale: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            signals
                .opacity(isStale ? 0.45 : 1)
                .saturation(isStale ? 0 : 1)
            // Same two lines either way, so the panel keeps its height.
            VStack(alignment: .leading, spacing: 1) {
                if isStale {
                    Text(FlagActivityState.staleWarning).lineLimit(1)
                    Text(FlagActivityState.staleAdvice).lineLimit(1)
                } else {
                    Text(eventName).lineLimit(1)
                    Text("For information. The event's flagpole is official.").lineLimit(1)
                }
            }
            .font(isStale ? .caption2.weight(.semibold) : .caption2)
            .foregroundStyle(isStale ? AnyShapeStyle(.yellow) : AnyShapeStyle(.secondary))
            .minimumScaleFactor(0.8)
        }
        .foregroundStyle(.white)
        .padding()
    }

    @ViewBuilder
    private var signals: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let top = state.signals.first {
                HStack(alignment: .top, spacing: 12) {
                    SignalFlags(top, height: 30)
                    VStack(alignment: .leading, spacing: 3) {
                        HStack(alignment: .firstTextBaseline) {
                            Text(top.title)
                                .font(.title2.weight(.black))
                                .lineLimit(1)
                                .minimumScaleFactor(0.6)
                            Spacer(minLength: 4)
                            Text(FlagpoleText.upSince(top))
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        Text(top.meaning)
                            .font(.subheadline.weight(.medium))
                            .lineLimit(3)
                            .fixedSize(horizontal: false, vertical: true)
                        if !top.note.isEmpty {
                            Text(top.note).font(.caption).foregroundStyle(.yellow).lineLimit(1)
                        }
                    }
                }
                // Always takes its line, so the panel keeps its height when signals come and go:
                // a resizing panel during the update's cross-fade reads as a flash.
                Text(state.alsoFlying ?? " ")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            } else {
                HStack(spacing: 10) {
                    Image(systemName: "checkmark.circle.fill").font(.title).foregroundStyle(.green)
                    VStack(alignment: .leading) {
                        Text(FlagpoleText.noSignals).font(.title2.weight(.black))
                        Text(FlagpoleText.onSchedule).font(.subheadline)
                    }
                }
            }
        }
    }
}

#Preview("Lock Screen", as: .content, using: FlagActivityAttributes(eventSlug: "demo", eventName: "Harbour Team Racing Trophy")) {
    FlagLiveActivity()
} contentStates: {
    FlagActivityState(signals: [
        FlyingSignal(id: 1, code: "AP_NUM", title: "AP over 2",
                     meaning: "Racing is postponed by 2 hours from the scheduled starting time.",
                     note: "Waiting for the sea breeze", flags: ["AP", "NUM"], number: 2, raisedAt: 1_797_150_000),
        FlyingSignal(id: 2, code: "Y", title: "Y", meaning: "Wear a lifejacket.", flags: ["Y"], raisedAt: 1_797_150_000),
    ], updatedAt: 1_797_150_000)
    FlagActivityState(signals: [], updatedAt: 1_797_150_000)
}
