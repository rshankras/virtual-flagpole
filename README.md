# Virtual flagpole

Race signals from a sailing event, live on every phone, on a clubhouse screen and on a locked iPhone.

![The race officer hoists N over A on the tablet panel, and the iPhone's Dynamic Island shows it two seconds later](demo/preview.gif)

Above: the race officer hoists "N over A", and the iPhone shows it about two seconds later with the app closed. The full demo with narration (76 seconds) is [demo/demo.mp4](demo/demo.mp4); GitHub does not play video files in the browser, so use the download button on that page.

This is a one-day experiment, not a product. It set out to answer one question: can one person build a virtual flagpole well, with the web side in Django templates, Tailwind CSS and HTMX, and a small native iPhone app beside it? The answer is yes, with the limits listed at the end. Everything runs on a laptop with made-up data.

## What it does

At a sailing event the race officer hoists flags on a pole outside the race office, and people ashore have to be in sight of it to know what is happening. Here the officer hoists the signal on a tablet instead, and within a few seconds it appears everywhere, with the flag drawn in its real colours and its meaning in plain words.

| Who | Screen | What they get |
|---|---|---|
| Sailors, coaches, parents | Phone web page | The signals flying now, what each means, since when, and today's log |
| Race officer | Tablet panel | Hoist or lower in two taps, with a confirm step and a one-minute undo |
| Clubhouse | Wall screen | The current signals in very large type |
| Anyone following on an iPhone | Lock Screen and Dynamic Island | The current signal with the app closed and the phone locked |

It repeats the real flagpole; it does not replace it. Every screen says: "For information. The official signals are those displayed at the event's signal station."

## How it works

The server decides, and every screen only displays.

1. **Rules** (`flagpole/services.py`): three functions, `hoist`, `lower` and `undo`. Each runs one at a time and all-or-nothing, writes the log, and asks for a push.
2. **Web screens** (`flagpole/views.py`): every screen asks the server every 3 seconds "anything new since version N?" and gets an empty reply unless the log has grown.
3. **Officer panel**: a tap opens a confirm sheet, the confirm button does it, and the response redraws the panel and the log.
4. **Push** (`flagpole/push.py`): one background thread sends everything to Apple's push service, a change as soon as it is saved and a silent heartbeat every 4 minutes.
5. **App** (`ios/Flagpole/FlagpoleModel.swift`): refreshes every 3 seconds while open, and after each refresh one function, `syncLockScreen`, keeps the Lock Screen view current and its push token registered. The app has no rules of its own.
6. **Lock Screen** (`ios/FlagpoleActivity/FlagLiveActivity.swift`): draws what the last push said, and turns grey with a "may be out of date" warning if pushes stop arriving.

The rules of the flagpole:

- Signals in the same group cannot fly together: hoisting one lowers the others in its group and logs both.
- The same signal cannot fly twice.
- Undo works for one minute on the latest hoist, and puts back whatever that hoist lowered.
- The log only grows. An undo adds "withdrawn" and "restored" lines; nothing is edited or deleted.

## The signals

Nine signals, checked against the Racing Rules of Sailing and real event documents: see [signals-research.md](signals-research.md).

| Signal | Plain meaning shown |
|---|---|
| AP | Racing is postponed. |
| AP over a numeral | Racing is postponed by that many hours. |
| AP over A, N over A | No more racing today. |
| L | A notice to competitors has been posted. |
| L over a numeral | That amendment to the sailing instructions has been posted. |
| Y | Wear a personal flotation device at all times afloat. |
| Next flight (event message) | Flight N is next. Crews to the changeover point now. |
| Racing resumes soon (event message) | Racing will begin soon. |

Flags are drawn in code, as inline SVG on the web and as SwiftUI shapes in the app. Event messages are drawn as dashed boards so they are not mistaken for flags.

## What is in the repo

| Path | What |
|---|---|
| `flagpole/` | The Django app: models, rules, views, templates, push sender, tests |
| `config/` | Django project settings |
| `ios/Flagpole/` | The iPhone app (SwiftUI) |
| `ios/FlagpoleActivity/` | The Lock Screen and Dynamic Island view (Live Activity) |
| `ios/FlagpoleKit/` | Shared Swift package: data types, network client, flag drawings, tests |
| `demo/` | Scripts that record the demo video and draw the thumbnail |
| `docs/plan-and-build-log.md` | The original plan and a dated log of what was built, reviewed and changed |

## Run it

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node.js for the Tailwind build.

```
uv run python manage.py migrate
uv run python manage.py seed_demo --story    # a made-up race day, ending 20 minutes ago
npm install && npm run css                   # build the CSS
uv run python manage.py runserver 0.0.0.0:8765
```

Then open:

- http://localhost:8765/e/demo/ for the public page
- http://localhost:8765/e/demo/officer/ for the race officer panel
- http://localhost:8765/e/demo/display/ for the wall screen
- http://localhost:8765/guide/ for the user guide

A phone on the same Wi-Fi can open the computer's address on port 8765.

Tests:

```
uv run python manage.py test flagpole        # 36 tests
cd ios/FlagpoleKit && swift test             # 10 tests
```

### iPhone app

Open `ios/Flagpole.xcodeproj` in Xcode (built with Xcode 27, for iOS 18 and later), set your own development team, choose the Flagpole scheme and run. In the simulator the default server, `http://localhost:8765`, works as it is; on a real iPhone use the gear button to enter the computer's address. Turn on "Follow on Lock Screen".

### Push to the Lock Screen

Without a push key everything still works, but the Lock Screen view only updates while the app is open. To turn push on:

1. In your Apple developer account, create a key with Apple Push Notifications service. Keep the `.p8` file outside the repo.
2. Start the server with the key in the environment. Nothing goes in a file here.
   ```
   APNS_KEY_PATH=~/Keys/AuthKey_XXXXXXXXXX.p8 APNS_KEY_ID=XXXXXXXXXX APNS_TEAM_ID=<team id> \
     uv run python manage.py runserver 0.0.0.0:8765
   ```
3. If you changed the app's bundle ID, set `APNS_BUNDLE_ID` to match.

Other settings: `FLAGPOLE_TIME_ZONE` (the event's time zone; the computer's by default) and `FLAGPOLE_HEARTBEAT_SECONDS` (default 240).

### Recording the demo video

One script records the video: it drives Chrome through the scenes, films the simulator, adds the narration and joins them.

```
uv run --with playwright python demo/make_demo.py
```

It needs the server running with the push key, the app installed in the simulator, Google Chrome and ffmpeg. The narration text and the voice settings are at the top of the script. `demo/make_thumbnail.py` draws the thumbnail.

## What was learned

- **Polling was enough.** A 3-second check that returns nothing when unchanged is simple, survives poor Wi-Fi without reconnect logic, and is fast enough for a flag.
- **HTMX kept the logic in one place.** The server draws every screen, so there is no second copy of the rules in JavaScript. The web side has about 100 lines of plain JavaScript, for sound, the countdown and the connection banner.
- **The Lock Screen depends on push.** A Live Activity stops updating a few seconds after the app leaves the screen, so the server must push every change.
- **An old signal must never look current.** Every push carries an expiry time and a silent heartbeat renews it. If the server goes quiet, the Lock Screen says so after about 10 minutes.
- **Heartbeats must go at normal priority.** At low priority they were held back until another push arrived, which would have marked a healthy view as out of date.
- **The simulator receives Live Activity pushes** (Xcode 27.2), so most of this could be tried without a phone.
- **The first version was over-built.** A later pass removed a no-JavaScript fallback, duplicate locking and extra background tasks, until each part could be explained in a sentence.

## Limits

- No login on the race officer panel. A real version would need one.
- The heartbeat runs inside Django's development server, and the one-at-a-time lock assumes a single server process.
- A Live Activity lasts at most 8 hours before iOS ends it.
- Not tried: a real tablet for the officer, a screen reader, or many phones at once.
- Nothing is hosted. There is no Android app.

## How it was built

Built in a day with an AI coding agent (Claude Code). The author wrote the plan, set the constraints, reviewed and tested what it produced, and had it simplified until every part could be explained. The plan and the dated record of that work are in [docs/plan-and-build-log.md](docs/plan-and-build-log.md), and `CLAUDE.md` holds the ground rules the agent worked to.
