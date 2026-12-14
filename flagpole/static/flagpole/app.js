// Small helpers around HTMX: "x min ago", sound and highlight on change,
// screen reader announcements, the offline warning, and the officer's undo countdown.
(function () {
  "use strict";
  let audio = null;
  let soundOn = false;
  let lastOk = new Date();

  function beep() {
    if (!soundOn || !audio) return;
    const now = audio.currentTime;
    [0, 0.25].forEach(function (offset) {
      const osc = audio.createOscillator();
      const gain = audio.createGain();
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, now + offset);
      gain.gain.exponentialRampToValueAtTime(0.4, now + offset + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + offset + 0.2);
      osc.connect(gain).connect(audio.destination);
      osc.start(now + offset);
      osc.stop(now + offset + 0.22);
    });
  }

  function ago(iso) {
    const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
    if (mins < 1) return "(just now)";
    if (mins < 60) return "(" + mins + " min ago)";
    const h = Math.floor(mins / 60);
    return "(" + h + " h " + (mins % 60) + " min ago)";
  }

  function hhmmss(d) {
    return d.toTimeString().slice(0, 8);
  }

  function tick() {
    document.querySelectorAll("[data-ago]").forEach(function (el) {
      el.textContent = ago(el.dataset.ago);
    });
    document.querySelectorAll("[data-clock]").forEach(function (el) {
      el.textContent = hhmmss(new Date()).slice(0, 5);
    });
    document.querySelectorAll("[data-undo-until]").forEach(function (el) {
      const left = Math.ceil((new Date(el.dataset.undoUntil).getTime() - Date.now()) / 1000);
      if (left <= 0) { el.remove(); return; }
      const c = el.querySelector("[data-countdown]");
      if (c) c.textContent = left;
    });
  }

  document.addEventListener("click", function (e) {
    const toggle = e.target.closest("[data-sound-toggle]");
    if (toggle) {
      soundOn = !soundOn;
      if (soundOn && !audio) audio = new (window.AudioContext || window.webkitAudioContext)();
      if (audio && audio.state === "suspended") audio.resume();
      toggle.setAttribute("aria-pressed", String(soundOn));
      toggle.querySelector("[data-sound-label]").textContent = soundOn ? "Sound on" : "Sound off";
      if (soundOn) beep();
    }
    if (e.target.closest("[data-close-sheet]")) {
      document.getElementById("sheet").innerHTML = "";
    }
  });

  document.addEventListener("keydown", function (e) {
    const sheet = document.getElementById("sheet");
    if (e.key === "Escape" && sheet) sheet.innerHTML = "";
  });

  document.addEventListener("htmx:afterSwap", function (e) {
    const target = e.detail.target;
    tick();
    if (!target.matches("[data-live]")) return;
    // The public screens only receive a response when the signals changed.
    target.querySelectorAll("[data-highlight]").forEach(function (el) {
      el.classList.add("signal-changed");
    });
    const announce = target.querySelector("[data-announce]");
    const announcer = document.getElementById("announcer");
    if (announce && announcer) announcer.textContent = "Signal change. " + announce.dataset.announce;
    beep();
  });

  document.addEventListener("htmx:afterRequest", function (e) {
    const banner = document.getElementById("connection");
    if (!banner) return;
    if (e.detail.successful) {
      lastOk = new Date();
      banner.hidden = true;
      document.querySelectorAll("[data-live], #officer-main").forEach(function (el) { el.classList.remove("stale"); });
    } else {
      banner.querySelector("[data-last-ok]").textContent = hhmmss(lastOk);
      banner.hidden = false;
      document.querySelectorAll("[data-live], #officer-main").forEach(function (el) { el.classList.add("stale"); });
    }
  });

  document.addEventListener("DOMContentLoaded", function () {
    if (window.htmx) htmx.config.timeout = 8000;
    tick();
    setInterval(tick, 1000);
  });
})();
