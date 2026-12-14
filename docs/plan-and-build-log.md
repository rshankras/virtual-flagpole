# Virtual flagpole: plan and build log

This is the working record of the experiment, kept as it was written on 13 and 14 December 2026: the plan first, then what was built, reviewed and changed. Notes addressed to "Ravi" are the author's notes to himself. For what the project is and how to run it, see the [README](../README.md).

## What it is

The race officer hoists a signal on a tablet. Every sailor's phone and the clubhouse screen show the flag, what it means in plain words, and when it went up. It repeats the real flagpole so nobody ashore misses a signal; it does not replace the flags the racing rules require.

Two parts, built in this order:

| Part | What it adds | Time box |
|---|---|---|
| A. Web flagpole | Race officer panel, public phone page, wall-screen mode, user guide | One morning. Complete and showable on its own |
| B. iPhone app | The current signal on a locked iPhone, without the page being open | Half a day. If it is not working by then, Part A is shown alone and the app is described as the next step |

## Where it is used

Ashore, not on the water (Ravi, 13 Dec 2026). Sailors mostly leave their phones ashore, and on the water the real flags and sound signals are what count. The people this serves are the ones waiting ashore with a phone: crews between flights, coaches, parents, spectators and volunteers, who miss the shore flagpole because they are out of sight of it.

So the shore signals carry the demo: postponed and stay ashore, go to the boats, no more racing today, notice posted. On-water signals such as "abandoned, return to the start area" appear for information only. The recording shows someone waiting ashore, not someone sailing.

## Who uses it

| Person | Device | What they need |
|---|---|---|
| Sailor, coach, parent | Phone | What is the signal now, what does it mean for me, since when |
| Race officer | Tablet on shore or on the committee boat | Hoist or lower a signal in two taps, with no way to do it by accident |
| Clubhouse | Large wall screen | The current signal readable across the room |

## Part A: web flagpole

### Screens

1. **Flagpole (phone first, public).**
   - The current signal, large: the flag drawn in its real colours, its name, and one plain sentence ("Racing is postponed. Stay ashore.").
   - "Up since 10:42" and how long ago.
   - If nothing is flying: "No signals. Racing is on schedule."
   - Below: today's log, newest first (time, signal, raised or lowered).
   - Updates by itself; a short sound and a highlight when the signal changes.
2. **Race officer panel.**
   - A grid of large signal buttons. Tap one, confirm, and it is flying.
   - The flying signal shows a "Lower" button.
   - An optional short note with a signal ("First flight to the boats at 11:15").
   - Undo for one minute after a hoist, in case of a wrong tap.
3. **Display mode.** The flagpole screen with very large type and no log, for a wall screen.
4. **User guide.** One page for race officers and one paragraph for sailors.

### Signals in the demo

Checked against the rule book and real event documents on 13 Dec 2026: see [signals-research.md](../signals-research.md). Two kinds, kept visibly apart.

**Flag signals (meaning fixed by the Racing Rules of Sailing, or by the event's sailing instructions where marked):**

| Signal | Flags | Plain meaning shown |
|---|---|---|
| AP | Red and white striped pennant | Racing is postponed. The next start is not less than N minutes after this comes down. (N is set per event: 10 to 60 in the documents read.) With supplied boats: do not take a boat. |
| AP over numeral 1 to 9 | AP above a numeral pennant | Racing is postponed by that many hours from the scheduled start. |
| AP over A, or N over A | AP or the blue and white chequered flag, above the white and blue swallow-tail | No more racing today. |
| L | Yellow and black quarters | A notice to competitors has been posted. |
| L over a numeral (event's own) | L above a numeral pennant | Amendment number N to the sailing instructions has been posted. |
| Y | Red and yellow diagonal stripes | Wear a personal flotation device at all times afloat today. |

**Event messages (not flags; today given by briefing, notice board, schedule or word of mouth):**

| Message | Plain meaning shown |
|---|---|
| Next flight | Flight N is next. Crews for flight N to the changeover point now. |
| Racing resumes soon | Racing will begin soon. (One event read uses an orange flag for this after a long postponement.) |

Dropped after the research: "AP over H" and "N over H" are shown afloat to send boats to look at the shore station, so they are not shore signals; "N" alone is an on-water signal and appears in the log only. Flag D (boats may leave the shore) is optional standard wording that none of the team, match or league documents read used.

**Label on every screen:** "For information. The official signals are those displayed at the event's signal station." None of the documents read treats a digital repeat of a flag as official.

### Rules the app enforces

- Hoisting needs a confirm tap; lowering needs one too.
- Signals that contradict each other cannot fly together (for example AP and a "Next flight" call); hoisting one lowers the other and logs both.
- Every hoist and lower is logged with the time. The log cannot be edited.
- The public screen never shows a signal the server has not saved.

### Data

- `Event`: name, date.
- `Signal`: code, name, plain meaning, flag design (stripes, colours), group (for the cannot-fly-together rule).
- `Hoist`: event, signal, note, raised at, lowered at.

No logins in the demo: the race officer panel is a separate address. A real version would put it behind a login.

### How each piece of the stack is used

- **Django templates:** one base layout; partials for the current signal, the log and each officer button, so the same partial serves the first load and each update.
- **HTMX:** the public screen asks for the current signal every few seconds and swaps it in only when it has changed; officer actions swap the panel and the log in one response.
- **Tailwind CSS:** phone-first layout, large touch targets on the officer panel, display mode for the wall screen. Flags are drawn in CSS or inline SVG, not image files.

### Checks for Part A

- Automated tests for the rules above (hoist, lower, undo window, contradictory signals, log).
- Tried at phone, tablet and wall-screen widths.
- Every signal has its name and meaning as text, so it works without seeing colour, and changes are announced to screen readers.
- Two browsers side by side: a hoist on one shows on the other within a few seconds.

## Part B: iPhone app

### Why

A web page only updates while it is open. A sailor's phone is usually locked and in a pocket. The app puts the current signal on the Lock Screen.

### What it does

1. **One screen in the app:** the current signal (same flag, name and plain sentence as the web page), the time it went up, and today's log. A "Follow this event" switch.
2. **Lock Screen:** while an event is followed, the current signal stays on the Lock Screen (and in the Dynamic Island on phones that have one): flag, name, "up since".
3. **Alert on change:** when a signal is hoisted or lowered, the phone shows it and the Lock Screen view updates, with the app closed.

### What the server needs for it

- A small read-only JSON address for the current signal and the log (the web pages do not need it; the app does).
- A place to register a phone for an event, and a sender that tells Apple's push service when a signal changes.

### Open risks (from the 10 Dec lock-screen experiment, `../2026-12-10 live-score-lock-screen`)

- That experiment found the Lock Screen view stops updating a few seconds after the app leaves the screen, and its push updates were never started. So Part B depends on push working; without it there is nothing to show.
- Push needs things only Ravi can provide: the Apple developer account, a push key, and a real iPhone to run on. Whether the simulator can stand in for the recording is not checked yet.
- SwiftUI and the Lock Screen view are Ravi's home ground; the sender on the Django side is the new part.

### Checks for Part B

- App closed and phone locked: a hoist on the officer panel shows on the Lock Screen. Time it.
- Lowering the signal clears it.
- Phone offline, then back: the app shows the right signal, not a stale one.
- If push fails, the app says "last updated at ..." and never shows an old signal as current.

## How it will be shown

| What | For | Needs |
|---|---|---|
| Screen recording, about a minute, one take | A first look with no effort from the viewer | Part A at least; Part B if it works. Goes on YouTube (Ravi's decision); Ravi uploads it |
| Live web demo at a public address | Trying the web half on their own phone | A small hosting account (Ravi's call) |
| Code on GitHub | Anyone who wants to read it | A public repo (Ravi's call) |
| TestFlight install of the app | Only if someone asks to try it | Apple's beta review, a day or more |

Recording script: see "Recording the demo" below.

Capture (Ravi, 13 Dec 2026):
- Lock Screen shot: QuickTime with the iPhone on a cable (New Movie Recording, iPhone as the source). It shows the real Lock Screen and keeps recording when the phone locks.
- Web and app segments: iPhone Mirroring or the same QuickTime capture, recorded beside the officer panel on the Mac.
- Do a 30-second test capture of the locked phone before building Part B.

Nothing is uploaded, hosted or made public without Ravi's go-ahead.

## Left out on purpose

- Text messages, email and web push as other ways to reach a locked phone.
- An Android app.
- Start sequences and countdown timers.
- Logins, several events at once, messaging.

## Build order

Part A (one morning):

1. Data, the signal set, and the rules with tests.
2. Public flagpole screen with live refresh.
3. Race officer panel.
4. Display mode and the user guide.
5. Device and accessibility pass.

Stop here and check with Ravi: is Part A good enough to show on its own?

Part B (half a day):

6. JSON address and phone registration on the server.
7. The app screen, reading from the server.
8. Lock Screen view.
9. Push sender on the server; test on a real iPhone with Ravi.

Then:

10. Recording, and the write-up here of what worked and what did not.

## Needed from Ravi

- Signal set and wording: approved by Ravi for now (13 Dec 2026).
- Push key and a real iPhone: Ravi will provide later (before step 9).
- Video: on YouTube (Ravi, 13 Dec 2026). Hosting and a public repo: still open (before step 10).

## Part A: what was built (13 Dec 2026)

- `flagpole/services.py` has the rules: hoist, lower, undo within a minute (puts back what the wrong hoist lowered, with its original "up since"), and signals in one group cannot fly together. Groups: `racing` (AP, AP over N, AP over A, N over A, Next flight, Racing resumes soon), `notice` (L, L over N), `safety` (Y).
- The signal set is a data migration (`0002_signal_set.py`). The log is its own table that only ever grows: saving or deleting a row fails.
- The public page and wall screen poll every 3 s with the last version they saw. The server answers 204 (nothing to swap) until a hoist or lower changes it. The officer panel polls too, so two tablets stay in step.
- Flags are inline SVG drawn in code (`templatetags/flags.py`). Event messages are drawn as dashed boards so they don't look like flags.
- Tried in Chrome: hoist with a number and a note, the undo bar, a change made elsewhere showing on the public page within 4 s, and wall-screen mode. Not yet tried: a real phone, a real tablet, a screen reader, and the offline warning.
- Times are shown in this Mac's time zone (Asia/Kolkata here). Set `FLAGPOLE_TIME_ZONE` for a venue.

## Part B: what was built (13 Dec 2026)

- Server: `GET /api/e/<slug>/` (signals and log as JSON) and `POST`/`DELETE /api/e/<slug>/activity-token/` (a Live Activity's push token). `flagpole/push.py` sends every hoist, lower and undo to the registered Live Activities through Apple's push service, in the background after the change is saved. It is off, and does nothing, until the key is set (below).
- `ios/FlagpoleKit`: the data, the flags drawn as SwiftUI paths (same shapes and colours as the web SVG), and the Live Activity's content. Its tests decode JSON captured from the real server, including a real push payload.
- `ios/Flagpole`: one screen with the signals, the log, a "Follow on Lock Screen" switch, a "Connection lost, last updated at…" banner, and a gear button for the server address. Polls every 3 s while open and updates the Lock Screen itself while open.
- `ios/FlagpoleActivity`: the Lock Screen view (flags, name, meaning, up since, "also flying", disclaimer) and the Dynamic Island (compact, minimal, expanded).
- Tried in the simulator: the app loads the signals, Follow starts the Live Activity, the extension draws it without errors, and the push token reaches the server.
- Lock Screen view checked by Ravi in the simulator (13 Dec): flags, title, meaning, "Up since" and "Also flying" read well. The footer was cut off, so it is now two short lines. Dynamic Island checked by Ravi (13 Dec): expanded view reads well. Compact view now shows only the top flag (two stacked flags were too small) and a short title on the right ("AP/4", "Flight 4"), because "AP over 4" was cut off. (Changed 14 Dec: titles of up to 8 characters stay whole, so "N over A" is no longer shortened to "N/A".)
- App icon and launch screen: a white mast flying the AP pennant on navy, drawn by `ios/Tools/make-icons.swift` (run `swift Tools/make-icons.swift` from `ios/` to redraw).
- Finding: this simulator (Xcode 27.2) receives Live Activity pushes, unlike what the 10 Dec experiment saw. Tried 13 Dec with an existing team push key (Ravi's choice; a new one could not be made, the team is at its limit): hoisting AP with Flagpole behind Settings showed the alert in about 2 s.
- Fixed on the way: a cancelled request when the app left the screen showed "Connection lost"; and when the Live Activity ended without the app (reinstall, dismissed from the Lock Screen) the app still thought it was following and the server kept pushing to the dead token. Apple's sandbox accepts pushes to dead tokens, so the app now removes its token itself. And the Lock Screen panel changed height when "Also flying" came and went, which during the update's cross-fade read as a blank flash; that line now always keeps its place.
- Alerts: a Live Activity alert is not a notification banner and does not go to Notification Center. Locked, it lights the screen, plays a sound (not always in the simulator) and gives the panel a short pulse; unlocked, it expands the Dynamic Island for a few seconds (seen in the simulator, 13 Dec).

### Turning on push (step 9, needs Ravi)

1. In the Apple developer account: Keys, create a key with Apple Push Notifications service. Download the `.p8` once and keep it outside this folder (for example `~/Keys/`). Note its Key ID.
2. Start the server with the key in the environment (nothing goes in a file here):
   ```
   APNS_KEY_PATH=~/Keys/AuthKey_XXXXXXXXXX.p8 APNS_KEY_ID=XXXXXXXXXX APNS_TEAM_ID=<team id> \
     uv run python manage.py runserver 0.0.0.0:8765
   ```
3. In Xcode, run the Flagpole scheme on the iPhone (automatic signing adds the push capability to the app ID). In the app, gear button: `http://<Mac's address>:8765`. Turn on Follow.
4. Lock the phone and hoist from the officer panel. Time how long the Lock Screen takes.

## Code review (13 Dec 2026)

Fixed after a review of the web and iOS code:

- Changes run one at a time, the database refuses a second flying copy of a signal, and lower and undo only succeed if the signal is still flying. A double tap or two tablets can no longer write the log twice. The confirm and Undo buttons also switch off while their request is in flight.
- Pushes go out through one background thread, in order, so an older push cannot land after a newer one.
- Apple's "BadDeviceToken" no longer deletes tokens (a wrong `APNS_PRODUCTION` setting would have wiped every follower); only "gone" (410) does.
- The token address answers 400, not 500, when the token is not text.
- App: the token is removed from the server when the Lock Screen view is dismissed (the request used to cancel itself) and when the server address changes (it used to go to the new address); a failed registration is retried on the next refresh, and the app only says push is on once the server has the token.
- `.gitignore` covers SwiftPM build folders and `.DS_Store`.

### Lock Screen "may be out of date" (added 13 Dec 2026)

- Every push carries a stale date. The server sends a silent heartbeat push every 4 minutes (`FLAGPOLE_HEARTBEAT_SECONDS`, default 240) that renews it; the first goes 10 seconds after the server starts. The view goes stale 2.5 heartbeats after the last push (10 minutes by default; iOS adds about a minute).
- When stale: the Lock Screen greys the signal and its footer reads "May be out of date: no updates are arriving. Check the event's flagpole."; the compact Dynamic Island turns yellow with a question mark ("Flight 4?"); the expanded view carries the same warning.
- While the app is open it renews the stale date itself every 4 minutes.
- Tried in the simulator with a 20-second heartbeat: heartbeats arrived and moved the stale time on; with the server stopped the island went to "Flight 4?" after about 100 seconds; with the server back it cleared within seconds. The Lock Screen's stale look has not been seen by eye yet.
- Finding: heartbeats must go at priority 10. At priority 5 the simulator held them until another push arrived, which would mark a healthy view stale. The app declares `NSSupportsLiveActivitiesFrequentUpdates` to allow for them.
- The heartbeat runs inside `runserver` (started in `flagpole/apps.py`). A production server would need to start it from its own entry point.

## How it works, in six sentences

Written after a simplification pass (13 Dec 2026), so each part of the demo can be explained in one sentence.

1. **Rules** (`flagpole/services.py`): three functions, `hoist`, `lower` and `undo`. Each runs one at a time and all-or-nothing, writes the log, and asks for a push.
2. **Web screens** (`flagpole/views.py`): every screen asks the server every 3 seconds "anything new since version N?" and gets nothing back unless the log has grown.
3. **Officer panel**: a tap opens a confirm sheet (GET), the confirm button does it (POST), and the response redraws the panel and log.
4. **Push** (`flagpole/push.py`): one background thread sends everything to Apple, a change as soon as it is saved and a silent heartbeat every 4 minutes.
5. **App** (`ios/Flagpole/FlagpoleModel.swift`): the app refreshes every 3 seconds, and after each refresh one function, `syncLockScreen`, keeps the Lock Screen view current and its push token registered.
6. **Lock Screen** (`ios/FlagpoleActivity/FlagLiveActivity.swift`): draws what the last push said, and turns grey with a warning if pushes stop arriving.

What the simplification pass removed: the officer panel's no-JavaScript fallback, the row-level database checks that duplicated the one-at-a-time lock (the database constraint stays as a backstop), a second push thread, the app's two background watcher tasks and its "follow without push" fallback, and the story's table of steps (now ten plain lines). Tests: 36 Django, 10 Swift.

Running it and recording the demo: see the [README](../README.md).
