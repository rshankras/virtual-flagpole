"""Sends signal changes to the Live Activities following an event, through Apple's push service.

Off until the Apple push key is set in the environment (nothing is sent and nothing fails):

    APNS_KEY_PATH   path to the AuthKey_XXXXXXXXXX.p8 file (kept outside the repo)
    APNS_KEY_ID     the key's 10-character ID
    APNS_TEAM_ID    the Apple developer team ID
    APNS_BUNDLE_ID  the app's bundle ID (default rshankar.com.sandbox.Flagpole)
    APNS_PRODUCTION set to 1 for TestFlight or App Store builds; Xcode builds use the sandbox

Every push carries a stale date. A quiet heartbeat push renews it every few minutes; if the
heartbeats stop reaching a phone (server down, no network), its Lock Screen view marks itself
"may be out of date" instead of showing an old signal as current.

    FLAGPOLE_HEARTBEAT_SECONDS  seconds between heartbeats (default 240; stale after 2.5x)
"""

import logging
import os
import queue
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from django.db import close_old_connections, transaction
from django.utils import timezone

from . import api
from .models import ActivityToken, Event

log = logging.getLogger(__name__)

SANDBOX_HOST = "https://api.sandbox.push.apple.com"
PRODUCTION_HOST = "https://api.push.apple.com"
# Apple wants the signing token reused, and refreshed between 20 and 60 minutes.
JWT_LIFETIME = 40 * 60


def heartbeat_seconds():
    return max(5, int(os.environ.get("FLAGPOLE_HEARTBEAT_SECONDS", "240")))


def stale_after_seconds():
    """Long enough to miss one heartbeat without crying wolf."""
    return int(heartbeat_seconds() * 2.5)


class Config:
    def __init__(self, env=os.environ):
        self.key_path = env.get("APNS_KEY_PATH", "")
        self.key_id = env.get("APNS_KEY_ID", "")
        self.team_id = env.get("APNS_TEAM_ID", "")
        self.bundle_id = env.get("APNS_BUNDLE_ID", "rshankar.com.sandbox.Flagpole")
        self.host = PRODUCTION_HOST if env.get("APNS_PRODUCTION") == "1" else SANDBOX_HOST

    @property
    def ready(self):
        return bool(self.key_path and self.key_id and self.team_id and Path(self.key_path).is_file())

    @property
    def topic(self):
        return f"{self.bundle_id}.push-type.liveactivity"


_jwt_cache = {"token": None, "made_at": 0.0, "for": None}


def _signing_token(config):
    import jwt  # Only needed once a key is configured.

    now = time.time()
    signer = (config.key_path, config.key_id, config.team_id)
    if _jwt_cache["for"] != signer or now - _jwt_cache["made_at"] > JWT_LIFETIME:
        _jwt_cache["for"] = signer
        key = Path(config.key_path).read_text()
        _jwt_cache["token"] = jwt.encode(
            {"iss": config.team_id, "iat": int(now)},
            key,
            algorithm="ES256",
            headers={"kid": config.key_id},
        )
        _jwt_cache["made_at"] = now
    return _jwt_cache["token"]


def payload(event, now=None, heartbeat=False):
    """The Live Activity update for the event's current signals. A change carries an alert so
    the locked phone lights up; a heartbeat is silent and only renews the stale date."""
    now = int(now or time.time())
    content = api.activity_content_state(event)
    signals = content["signals"]
    if signals:
        top = signals[0]
        title = f"{top['title']} is flying"
        body = top["meaning"]
    else:
        title = "No signals"
        body = "Racing is on schedule."
    aps = {
        "timestamp": now,
        "event": "update",
        "content-state": content,
        "stale-date": now + stale_after_seconds(),
    }
    if not heartbeat:
        aps["alert"] = {"title": title, "body": body, "sound": "default"}
    return {"aps": aps}


def send(event_id, config=None, client=None, heartbeat=False):
    """Push the event's current state to every Live Activity following it."""
    config = config or Config()
    if not config.ready:
        log.info("Push not configured: skipping Live Activity update for event %s", event_id)
        return 0
    import httpx

    event = Event.objects.get(pk=event_id)
    body = payload(event, heartbeat=heartbeat)
    headers = {
        "authorization": f"bearer {_signing_token(config)}",
        "apns-push-type": "liveactivity",
        "apns-topic": config.topic,
        # Heartbeats too: at priority 5 Apple holds a push until the phone next wakes (seen in
        # the simulator, 13 Dec 2026), and a late heartbeat would wrongly mark the view stale.
        "apns-priority": "10",
    }
    sent = 0
    own_client = client is None
    client = client or httpx.Client(http2=True, timeout=10)
    try:
        for token in event.activity_tokens.all():
            try:
                r = client.post(f"{config.host}/3/device/{token.token}", json=body, headers=headers)
            except httpx.HTTPError as exc:
                token.last_error = f"network: {exc}"[:200]
                token.save(update_fields=["last_error"])
                continue
            if r.status_code == 200:
                token.last_sent_at = timezone.now()
                token.last_error = ""
                token.save(update_fields=["last_sent_at", "last_error"])
                sent += 1
            elif r.status_code == 410:
                token.delete()  # The activity has ended.
            else:
                # BadDeviceToken usually means the wrong push environment (APNS_PRODUCTION),
                # which would hit every phone at once: keep the tokens and say so.
                token.last_error = f"{r.status_code} {r.text}"[:200]
                token.save(update_fields=["last_error"])
                log.warning("APNs %s for token %s: %s", r.status_code, token.token[:12], r.text)
    finally:
        if own_client:
            client.close()
    return sent


# One background thread sends every push, in order: changes as they happen, and a heartbeat
# whenever the heartbeat time comes round. Each send reads the signals as they are at that
# moment, so a slow push can never arrive after a newer one with older content.
_changes = queue.SimpleQueue()
_sender = None
_paused = False


def start():
    """Start the sender thread, once. Called when the server starts (flagpole/apps.py) and
    again before every push, in case the server was started some other way."""
    global _sender
    if _sender is None or not _sender.is_alive():
        _sender = threading.Thread(target=_run, daemon=True)
        _sender.start()


def _run():
    # The first heartbeat goes soon after the server starts, so phones that went stale
    # while it was down recover quickly.
    next_heartbeat = time.monotonic() + 10
    while True:
        try:
            event_id = _changes.get(timeout=max(0, next_heartbeat - time.monotonic()))
            _send_safely(event_id)
        except queue.Empty:
            next_heartbeat = time.monotonic() + heartbeat_seconds()
            if Config().ready:
                for event_id in set(ActivityToken.objects.values_list("event_id", flat=True)):
                    _send_safely(event_id, heartbeat=True)
        close_old_connections()


def _send_safely(event_id, heartbeat=False):
    try:
        send(event_id, heartbeat=heartbeat)
    except Exception:  # A push failure must never affect the flagpole itself.
        log.exception("Live Activity push failed for event %s", event_id)


def notify_after_commit(event):
    """Called by the rules after any hoist, lower or undo. The push goes out in the
    background once the change is saved, so the officer's tap never waits on Apple."""
    if _paused:
        return
    event_id = event.pk

    def queue_push():
        start()
        _changes.put(event_id)

    transaction.on_commit(queue_push)


@contextmanager
def paused():
    """No pushes while inside: the demo story writes a whole morning at once."""
    global _paused
    _paused = True
    try:
        yield
    finally:
        _paused = False
