"""The JSON the iPhone app reads, and the Live Activity content built from the same data.

Times are Unix seconds (integers), so the Swift side needs no date-decoding setup:
ActivityKit decodes push content with its own decoder.
"""

from django.utils import timezone

from . import services

DISCLAIMER = "For information. The official signals are those displayed at the event's signal station."
GROUP_RANK = {"racing": 0, "notice": 1, "safety": 2}
# Apple caps a Live Activity's content at 4 KB; three signals stay well inside it.
MAX_ACTIVITY_SIGNALS = 3


def _unix(dt):
    return int(dt.timestamp()) if dt else None


def flying_hoists(event):
    return sorted(
        event.hoists.flying().select_related("signal", "event"),
        key=lambda h: (GROUP_RANK.get(h.signal.group, 9), h.signal.order),
    )


def signal_json(hoist):
    return {
        "id": hoist.id,
        "code": hoist.signal.code,
        "title": hoist.title,
        "meaning": hoist.meaning,
        "note": hoist.note,
        "kind": hoist.signal.kind,
        "flags": hoist.signal.flag_list,
        "number": hoist.number,
        "raised_at": _unix(hoist.raised_at),
        # The time as the event's own clock shows it, whatever time zone the phone is in.
        "raised_time": timezone.localtime(hoist.raised_at).strftime("%H:%M"),
    }


def state_json(event):
    version = services.state_version(event)
    log = event.log.select_related("hoist__signal", "hoist__event")[:60]
    return {
        "event": {
            "name": event.name,
            "slug": event.slug,
            "date": event.date.isoformat(),
            "signal_station": event.signal_station,
        },
        "version": version,
        "checked_at": _unix(timezone.now()),
        "flying": [signal_json(h) for h in flying_hoists(event)],
        "log": [
            {
                "id": e.id,
                "at": _unix(e.at),
                "action": e.action,
                "action_text": e.get_action_display().lower(),
                "code": e.hoist.signal.code,
                "title": e.hoist.title,
                "kind": e.hoist.signal.kind,
                "flags": e.hoist.signal.flag_list,
                "number": e.hoist.number,
            }
            for e in log
        ],
        "disclaimer": DISCLAIMER,
    }


def activity_content_state(event):
    """Must match FlagActivityAttributes.ContentState in ios/FlagpoleKit."""
    last = event.log.order_by("-id").first()
    return {
        "signals": [signal_json(h) for h in flying_hoists(event)[:MAX_ACTIVITY_SIGNALS]],
        "updated_at": _unix(last.at if last else timezone.now()),
    }
