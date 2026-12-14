"""Records the demo video: the web screens on the left, the simulated iPhone on the right,
and a narration track on top.

    uv run --with playwright python demo/make_demo.py

Needs: the dev server on port 8765 (with the push key, so the phone updates), the app in the
simulator with Follow on, Google Chrome, and ffmpeg.

Voice: ElevenLabs, with the key ELEVENLABS_API_KEY from the environment or from
~/.marketing-toolkit/keys.json (the voice is "Daniel" unless ELEVENLABS_VOICE_ID is set).
Without a key it uses the Mac's built-in voice, as a draft. Each scene lasts as long as
its narration.

When: the story's times are real clock times, ending 20 minutes before "now", so an evening
recording shows racing after dark. Either record between about 11:00 and 16:00, or start the
server and this script with FLAGPOLE_TIME_ZONE set to a zone where it is early afternoon
(for example FLAGPOLE_TIME_ZONE=UTC in the Indian evening).

Intro: put a clip of yourself at demo/intro.mov (or .mp4) and it is joined on the front.
To join a new intro onto the last recording without recording again:

    uv run --with playwright python demo/make_demo.py intro
"""

import base64
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out"
BASE = "http://localhost:8765/e/demo"
VIEW = {"width": 1280, "height": 960}
APP = "rshankar.com.sandbox.Flagpole"
# Set on the server too when recording outside sailing hours (see "When" above).
ZONE = os.environ.get("FLAGPOLE_TIME_ZONE")
KEYS_FILE = Path.home() / ".marketing-toolkit" / "keys.json"
DANIEL = "onwK4e9ZLuTAKqWW03F9"  # An ElevenLabs stock voice.

# What is said, scene by scene. The matching actions are in record().
SCENES = [
    ("pole", "At a sailing event, the race officer's signals go up on a flagpole outside the "
             "race office, and sailors walk over to read them. This is a virtual flagpole: "
             "the same signals, live on every phone, with the day's log underneath."),
    ("hoist", "The race officer works from a tablet. A thunderstorm is on the way, so the "
              "officer taps N over A, adds a short note, and confirms."),
    ("phone", "About two seconds later it is on the iPhone. The app is not open: "
              "the server sent a push, and iOS updated the live view by itself."),
    ("screen", "The big screen in the clubhouse changes as well. It checks every three "
               "seconds, and only redraws when something is new."),
    ("undo", "A wrong tap is easy to fix. Here the officer hoists L over 2 by mistake, and "
             "undoes it within the minute. The earlier signal comes back, and the log keeps "
             "a record of both."),
    ("close", "The server decides and every screen only displays. It is built with Django, "
              "HTMX and a small SwiftUI app. The real flagpole stays the official signal."),
]


def run(*cmd, **kwargs):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, **kwargs)


def speak(text, path):
    """Write the narration for one scene to a WAV file. Kept from the last run if the words
    have not changed, so a re-record does not pay for the same narration twice."""
    said = path.with_suffix(".txt")
    words = hashlib.sha256(text.encode()).hexdigest()
    if path.exists() and said.exists() and said.read_text() == words:
        return
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key and KEYS_FILE.exists():
        key = json.loads(KEYS_FILE.read_text()).get("ELEVENLABS_API_KEY")
    voice = os.environ.get("ELEVENLABS_VOICE_ID", DANIEL)
    raw = path.with_suffix(".mp3" if key else ".aiff")
    if key:
        request = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
            data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                             "voice_settings": {"stability": 0.55, "similarity_boost": 0.75}}).encode(),
            headers={"xi-api-key": key, "content-type": "application/json"},
        )
        raw.write_bytes(urllib.request.urlopen(request, timeout=60).read())
    else:
        run("say", "-r", "175", "-o", raw, text)
    run("ffmpeg", "-y", "-v", "error", "-i", raw, "-ar", "44100", "-ac", "2", path)
    raw.unlink()
    said.write_text(words)


def seconds(path):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "csv=p=0", path).stdout)


# A dot that follows the mouse, so taps can be seen in the recording.
CURSOR = """
addEventListener('DOMContentLoaded', () => {
  const dot = document.createElement('div');
  dot.style.cssText = 'position:fixed;z-index:99999;width:28px;height:28px;margin:-14px 0 0 -14px;' +
    'border-radius:50%;background:rgba(37,99,235,.45);border:2px solid #fff;pointer-events:none;' +
    'transition:transform .12s;left:-50px;top:-50px';
  document.documentElement.appendChild(dot);
  addEventListener('mousemove', e => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; });
  addEventListener('mousedown', () => dot.style.transform = 'scale(.6)');
  addEventListener('mouseup', () => dot.style.transform = '');
});
"""


def record(lengths):
    """Act the scenes out in Chrome while the simulator is filmed. Returns the two videos,
    how much earlier the phone recording started, and when each scene began."""
    phone_file = OUT / "phone.mov"
    phone = subprocess.Popen(["xcrun", "simctl", "io", "booted", "recordVideo", "--codec=h264",
                              "--force", str(phone_file)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    phone_started = time.time()
    time.sleep(2)
    starts = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        context = browser.new_context(viewport=VIEW, timezone_id=ZONE)
        context.add_init_script(CURSOR)
        page = context.new_page()
        # Chrome hands over a picture each time the page changes; ffmpeg joins them later.
        frames = []
        chrome = context.new_cdp_session(page)

        def keep(frame):
            (OUT / "frames" / f"{len(frames):05d}.jpg").write_bytes(base64.b64decode(frame["data"]))
            frames.append(frame["metadata"]["timestamp"])
            chrome.send("Page.screencastFrameAck", {"sessionId": frame["sessionId"]})

        chrome.on("Page.screencastFrame", keep)
        chrome.send("Page.startScreencast", {"format": "jpeg", "quality": 92})
        web_started = time.time()

        def tap(selector):
            box = page.locator(selector).first.bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=30)
            page.wait_for_timeout(350)
            page.mouse.down(); page.wait_for_timeout(120); page.mouse.up()
            page.wait_for_timeout(700)

        def scene(name, actions):
            starts[name] = time.time() - web_started
            actions()
            left = lengths[name] + 0.7 - (time.time() - web_started - starts[name])
            page.wait_for_timeout(max(0, left) * 1000)

        def hoist(code, note, number=None):
            tap(f'button[hx-get$="/hoist/{code}/"]')
            if number:
                tap(f'#sheet label:has(input[value="{number}"])')
            page.locator('#sheet input[name="note"]').click()
            page.keyboard.type(note, delay=40)
            page.wait_for_timeout(500)
            tap('#sheet button[type="submit"]')

        def pole():
            page.goto(BASE + "/")
            page.wait_for_timeout(6000)
            page.mouse.move(640, 500)
            for _ in range(30):
                page.mouse.wheel(0, 20); page.wait_for_timeout(60)

        def officer_hoist():
            page.goto(BASE + "/officer/")
            page.wait_for_timeout(4500)
            hoist("N_A", "Thunderstorm approaching. All boats ashore.")

        def undo():
            page.goto(BASE + "/officer/")
            page.wait_for_timeout(2500)
            hoist("L_NUM", "Protest time limit extended", number=2)
            page.wait_for_timeout(2500)
            tap('button:has-text("Undo")')

        scene("pole", pole)
        scene("hoist", officer_hoist)
        scene("phone", lambda: None)
        scene("screen", lambda: page.goto(BASE + "/display/"))
        scene("undo", undo)
        scene("close", lambda: page.goto(BASE + "/"))
        total = time.time() - web_started
        browser.close()
    # Each picture stays up until the next one arrives.
    ends = frames[1:] + [web_started + total]
    web_file = OUT / "web.txt"
    web_file.write_text("".join(
        f"file 'frames/{n:05d}.jpg'\nduration {max(0.01, end - max(at, web_started)):.3f}\n"
        for n, (at, end) in enumerate(zip(frames, ends))) + f"file 'frames/{len(frames) - 1:05d}.jpg'\n")
    phone.send_signal(signal.SIGINT)
    phone.wait(timeout=20)
    return web_file, phone_file, web_started - phone_started, starts, total


def assemble(web_file, phone_file, phone_lead, starts, total):
    """Web on the left, phone on the right, narration placed at the start of each scene."""
    inputs = ["-f", "concat", "-safe", "0", "-i", web_file, "-i", phone_file]
    voices = []
    for n, (name, _) in enumerate(SCENES):
        inputs += ["-i", OUT / f"{name}.wav"]
        ms = int((starts[name] + 0.4) * 1000)
        voices.append(f"[{n + 2}:a]adelay={ms}|{ms}[a{n}]")
    mix = "".join(f"[a{n}]" for n in range(len(SCENES)))
    graph = ";".join([
        f"color=c=0x0f172a:s=1920x1080:r=30:d={total:.2f}[bg]",
        "[0:v]fps=30,scale=1360:1020[web]",
        # The simulator only records a frame when its screen changes: hold the last one.
        f"[1:v]fps=30,scale=-2:1020,tpad=stop_mode=clone:stop_duration={total + 30:.0f},"
        f"trim=start={phone_lead:.2f},setpts=PTS-STARTPTS[phone]",
        "[bg][web]overlay=20:30[left]",
        "[left][phone]overlay=1420:30:shortest=0[v]",
        *voices,
        f"{mix}amix=inputs={len(SCENES)}:normalize=0[a]",
    ])
    demo = OUT / "demo.mp4"
    run("ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-t", f"{total:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "160k", demo)
    return demo


def spoken_seconds(clip):
    """The clip's length without the quiet stretch at the end, before Stop was pressed."""
    log = subprocess.run(["ffmpeg", "-i", str(clip), "-map", "0:a:0", "-af", "silencedetect=noise=-42dB:d=0.6",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = re.findall(r"silence_start: ([0-9.]+)", log)
    ends = re.findall(r"silence_end: ([0-9.]+)", log)
    total = seconds(clip)
    if starts and (len(ends) < len(starts) or total - float(ends[-1]) < 0.3):
        return min(total, float(starts[-1]) + 0.7)
    return total


def add_intro(demo):
    """Join demo/intro.mov or .mp4 (you, to camera) on the front, if it exists. The picture
    is fitted to 1920x1080 and both voices are brought to the same loudness."""
    intro = next((f for f in (ROOT / "demo").glob("intro.*") if f.suffix.lower() in (".mov", ".mp4")), None)
    if not intro:
        return demo
    final = OUT / "demo-with-intro.mp4"
    fit = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,setsar=1"
    level = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100"
    run("ffmpeg", "-y", "-v", "error", "-t", f"{spoken_seconds(intro):.2f}", "-i", intro, "-i", demo,
        "-filter_complex",
        f"[0:v:0]{fit}[v0];[0:a:0]{level}[a0];[1:a]{level}[a1];[v0][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "160k", final)
    return final


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["intro"]:             # Only join the intro onto the last recording.
        print("Made", add_intro(OUT / "demo.mp4"))
        return
    (OUT / "frames").mkdir(exist_ok=True)
    for old in (OUT / "frames").glob("*.jpg"):
        old.unlink()
    lengths = {}
    for name, text in SCENES:
        speak(text, OUT / f"{name}.wav")
        lengths[name] = seconds(OUT / f"{name}.wav")
    story = ["uv", "run", "python", "manage.py", "seed_demo", "--story"]
    run(*story, cwd=ROOT)                     # The morning's log, before the camera rolls.
    # The phone's clock matches the times on the web screens.
    clock = datetime.now(ZoneInfo(ZONE) if ZONE else None).strftime("%H:%M")
    run("xcrun", "simctl", "status_bar", "booted", "override", "--time", clock)
    # Make sure the phone is following, then leave the app: Settings first, so the home
    # screen comes back on its first page.
    # (The app is opened twice: straight after an install, the first launch does not follow.)
    for app, wait in ((APP, 6), (APP, 8), ("com.apple.Preferences", 2), ("com.apple.springboard", 3)):
        mine = ["--terminate-running-process", "booted", APP, "-server", "http://localhost:8765", "--follow"]
        run("xcrun", "simctl", "launch", *(mine if app == APP else ["booted", app]))
        time.sleep(wait)
    demo = assemble(*record(lengths))
    run(*story, cwd=ROOT)                     # Put the demo data back.
    print("Made", add_intro(demo))


if __name__ == "__main__":
    main()
