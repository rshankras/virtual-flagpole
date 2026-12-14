"""The flagpole's rules. Views call these; nothing else changes hoists or the log."""

import functools
import threading
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import push
from .models import Hoist, LogEntry

UNDO_WINDOW = timedelta(minutes=1)


class FlagpoleError(Exception):
    """A request the rules refuse. The message is shown to the race officer."""


_lock = threading.Lock()


def _change(fn):
    """Every change to the flagpole runs one at a time and all-or-nothing, so two taps at
    the same moment (a double tap, two officer tablets) are handled one after the other."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with _lock, transaction.atomic():
            return fn(*args, **kwargs)

    return wrapper


@_change
def hoist(event, signal, number=None, note="", now=None):
    now = now or timezone.now()
    if signal.takes_number:
        if number is None or not signal.number_min <= number <= signal.number_max:
            raise FlagpoleError(
                f"{signal.name}: choose a number from {signal.number_min} to {signal.number_max}."
            )
    else:
        number = None

    flying = event.hoists.flying()
    if flying.filter(signal=signal, number=number).exists():
        raise FlagpoleError(f"{signal.name} is already flying.")

    # Signals in the same group cannot fly together: the new one lowers the others.
    replaced = list(flying.filter(signal__group=signal.group))
    new = Hoist.objects.create(
        event=event, signal=signal, number=number, note=note.strip(), raised_at=now
    )
    for other in replaced:
        other.lowered_at = now
        other.lowered_by = new
        other.save(update_fields=["lowered_at", "lowered_by"])
        LogEntry.objects.create(event=event, hoist=other, action=LogEntry.LOWERED, at=now)
    LogEntry.objects.create(event=event, hoist=new, action=LogEntry.RAISED, at=now)
    push.notify_after_commit(event)
    return new


@_change
def lower(hoist_obj, now=None):
    now = now or timezone.now()
    hoist_obj.refresh_from_db()
    if hoist_obj.lowered_at is not None:
        raise FlagpoleError(f"{hoist_obj.title} is not flying.")
    hoist_obj.lowered_at = now
    hoist_obj.save(update_fields=["lowered_at"])
    LogEntry.objects.create(event=hoist_obj.event, hoist=hoist_obj, action=LogEntry.LOWERED, at=now)
    push.notify_after_commit(hoist_obj.event)
    return hoist_obj


def undo_deadline(hoist_obj):
    return hoist_obj.raised_at + UNDO_WINDOW


def undoable(event, now=None):
    """The hoist that can still be undone: the latest one, if flying and under a minute old."""
    now = now or timezone.now()
    latest = event.hoists.order_by("-raised_at", "-id").first()
    if latest and latest.lowered_at is None and now < undo_deadline(latest):
        return latest
    return None


@_change
def undo(hoist_obj, now=None):
    """Withdraw a wrong hoist and put back whatever it lowered."""
    now = now or timezone.now()
    if undoable(hoist_obj.event, now) != hoist_obj:
        raise FlagpoleError("Too late to undo. Lower the signal instead.")
    hoist_obj.lowered_at = now
    hoist_obj.withdrawn = True
    hoist_obj.save(update_fields=["lowered_at", "withdrawn"])
    LogEntry.objects.create(
        event=hoist_obj.event, hoist=hoist_obj, action=LogEntry.WITHDRAWN, at=now
    )
    for old in hoist_obj.replaced.all():
        old.lowered_at = None
        old.lowered_by = None
        old.save(update_fields=["lowered_at", "lowered_by"])
        LogEntry.objects.create(event=old.event, hoist=old, action=LogEntry.RESTORED, at=now)
    push.notify_after_commit(hoist_obj.event)
    return hoist_obj


def state_version(event):
    """Changes whenever anything is hoisted or lowered; the public screen polls against it."""
    last = event.log.order_by("-id").values_list("id", flat=True).first()
    return str(last or 0)
