import json
import re

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from . import api, services
from .models import ActivityToken, Event, Hoist, Signal

# On every screen the signal that says whether racing is on comes first, biggest.
DISCLAIMER = api.DISCLAIMER


def _event(slug):
    return get_object_or_404(Event, slug=slug)


def _public_context(event):
    # Version first: if something changes while the page is built, the next poll catches it.
    version = services.state_version(event)
    return {
        "event": event,
        "version": version,
        "flying": api.flying_hoists(event),
        "log": event.log.select_related("hoist__signal", "hoist__event")[:60],
        "disclaimer": DISCLAIMER,
        "checked_at": timezone.now(),
    }


def home(request):
    return render(request, "flagpole/home.html", {"events": Event.objects.order_by("-date")})


def guide(request):
    event = Event.objects.order_by("-date").first()
    minutes = event.ap_minutes if event else 30
    signals = list(Signal.objects.all())
    for s in signals:
        s.meaning_example = s.meaning.format(n="n", minutes=minutes, hours="hours")
    return render(request, "flagpole/guide.html", {"event": event, "signals": signals})


def flagpole(request, slug):
    return render(request, "flagpole/flagpole.html", _public_context(_event(slug)))


def display(request, slug):
    return render(request, "flagpole/display.html", _public_context(_event(slug)))


def current(request, slug):
    """Polled by the public screens. 204 (nothing to swap) unless the signals changed."""
    event = _event(slug)
    if request.GET.get("v") == services.state_version(event):
        return HttpResponse(status=204)
    template = {
        "display": "flagpole/partials/display_live.html",
        "officer": "flagpole/partials/officer_main.html",
    }.get(request.GET.get("mode"), "flagpole/partials/live.html")
    context = _officer_context(event) if request.GET.get("mode") == "officer" else _public_context(event)
    return render(request, template, context)


# Race officer panel. Every action is an HTMX request that swaps part of the page.


def _officer_context(event, error=None):
    context = _public_context(event)
    undoable = services.undoable(event)
    context.update(
        signals=Signal.objects.all(),
        flying_codes={h.signal.code for h in context["flying"]},
        undoable=undoable,
        undo_deadline=services.undo_deadline(undoable) if undoable else None,
        error=error,
    )
    return context


def officer(request, slug):
    return render(request, "flagpole/officer.html", _officer_context(_event(slug)))


def _after_action(request, event, error=None):
    """The panel and the log in one response, with the confirm sheet closed."""
    return render(
        request, "flagpole/partials/officer_after_action.html", _officer_context(event, error=error)
    )


@require_http_methods(["GET", "POST"])
def confirm_hoist(request, slug, code):
    """GET shows the confirm sheet; POST hoists."""
    event = _event(slug)
    signal = get_object_or_404(Signal, code=code)
    if request.method == "GET":
        return render(request, "flagpole/partials/confirm_hoist.html", {
            "event": event,
            "signal": signal,
            "numbers": range(signal.number_min, signal.number_max + 1),
            "meaning_preview": signal.meaning.format(n="n", minutes=event.ap_minutes, hours="hours"),
            "will_lower": event.hoists.flying().filter(signal__group=signal.group),
        })
    number = request.POST.get("number", "")
    try:
        services.hoist(
            event, signal,
            number=int(number) if number.isdigit() else None,
            note=request.POST.get("note", "")[:140],
        )
    except services.FlagpoleError as exc:
        return _after_action(request, event, error=str(exc))
    return _after_action(request, event)


@require_http_methods(["GET", "POST"])
def confirm_lower(request, slug, hoist_id):
    """GET shows the confirm sheet; POST lowers."""
    event = _event(slug)
    hoist = get_object_or_404(Hoist, pk=hoist_id, event=event)
    if request.method == "GET":
        return render(request, "flagpole/partials/confirm_lower.html", {"event": event, "hoist": hoist})
    try:
        services.lower(hoist)
    except services.FlagpoleError as exc:
        return _after_action(request, event, error=str(exc))
    return _after_action(request, event)


@require_http_methods(["POST"])
def undo(request, slug, hoist_id):
    event = _event(slug)
    hoist = get_object_or_404(Hoist, pk=hoist_id, event=event)
    try:
        services.undo(hoist)
    except services.FlagpoleError as exc:
        return _after_action(request, event, error=str(exc))
    return _after_action(request, event)


# JSON for the iPhone app. No CSRF: the app is not a browser and there are no logins.


@csrf_exempt
@require_http_methods(["GET"])
def api_state(request, slug):
    return JsonResponse(api.state_json(_event(slug)))


@csrf_exempt
@require_http_methods(["POST", "DELETE"])
def api_activity_token(request, slug):
    """POST {"token": "<hex>"} when a Live Activity starts following; DELETE to stop."""
    event = _event(slug)
    try:
        token = json.loads(request.body or b"{}").get("token", "")
    except (ValueError, AttributeError):
        token = ""
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-fA-F]{16,512}", token):
        return JsonResponse({"error": "token must be a hex string"}, status=400)
    if request.method == "DELETE":
        ActivityToken.objects.filter(token=token, event=event).delete()
        return HttpResponse(status=204)
    _, created = ActivityToken.objects.update_or_create(token=token, defaults={"event": event})
    return JsonResponse({"ok": True}, status=201 if created else 200)
