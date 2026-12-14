"""Draws demo/thumbnail.png (1920x1080): the picture for YouTube, and for the laptop screen
behind you while you record the intro.

    uv run --with playwright python demo/make_thumbnail.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.template import Context, Template
from playwright.sync_api import sync_playwright

from flagpole.models import Signal

# The project's own flag drawing, so the thumbnail matches the screens in the video.
flags = Template('{% load flags %}{% signal_flags signal None "lg" %}').render(
    Context({"signal": Signal.objects.get(code="N_A")}))

PAGE = f"""<!doctype html>
<link rel="stylesheet" href="file://{ROOT}/flagpole/static/flagpole/app.css">
<style>
  body {{ margin: 0; width: 1920px; height: 1080px; background: #0f172a; color: white;
         font-family: -apple-system, 'SF Pro Display', Inter, sans-serif; display: flex; align-items: center; }}
  .flags {{ width: 760px; display: flex; justify-content: center; }}
  .flags > * {{ zoom: 3.4; filter: drop-shadow(0 6px 16px rgba(0,0,0,.5)); }}
  h1 {{ font-size: 150px; line-height: 1; font-weight: 900; letter-spacing: -4px; margin: 0; }}
  h1 span {{ color: #facc15; }}
  p {{ font-size: 58px; line-height: 1.2; font-weight: 600; margin: 40px 0 0; color: #cbd5e1; max-width: 1000px; }}
  small {{ display: block; font-size: 36px; font-weight: 600; margin-top: 56px; color: #94a3b8; }}
</style>
<div class="flags">{flags}</div>
<div>
  <h1>Virtual<br><span>Flagpole</span></h1>
  <p>Race signals, live on every phone and the Lock Screen</p>
  <small>Django · HTMX · SwiftUI Live Activity</small>
</div>
"""

html = ROOT / "demo" / "out" / "thumbnail.html"
html.parent.mkdir(parents=True, exist_ok=True)
html.write_text(PAGE)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(f"file://{html}")
    page.screenshot(path=str(ROOT / "demo" / "thumbnail.png"))
    browser.close()
print("Made", ROOT / "demo" / "thumbnail.png")
