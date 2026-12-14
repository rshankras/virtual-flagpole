"""Create the made-up demo event for today. Safe to run again: it leaves existing data alone.

    seed_demo            the event, with whatever log it already has
    seed_demo --reset    the event with an empty log
    seed_demo --story    a believable race day up to now, ready for the live part:
                         the officer taps N over A ("Thunderstorm approaching") on camera
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from flagpole import push, services
from flagpole.models import Event, Signal

# The story covers this many minutes, from the first signal of the day to the last.
STORY_MINUTES = 300


class Command(BaseCommand):
    help = "Create a made-up demo event dated today, optionally with a race-day story."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo event's hoists and log first.")
        parser.add_argument("--story", action="store_true",
                            help="Reset, then write a believable race day up to a few minutes ago.")
        parser.add_argument("--ends-ago", type=int, default=20,
                            help="With --story: minutes between the story's last hoist and now (default 20).")

    def handle(self, *args, reset=False, story=False, ends_ago=20, **options):
        event, created = Event.objects.get_or_create(
            slug="demo",
            defaults=dict(
                name="Harbour Team Racing Trophy (demo)",
                date=timezone.localdate(),
                venue="Made-up Harbour Sailing Club",
                ap_minutes=30,
                signal_station="the flagpole outside the race office",
            ),
        )
        if not created:
            event.date = timezone.localdate()
            event.save(update_fields=["date"])
        if reset or story:
            # Deleting the event's log is a demo reset, not an edit: the rows go with the event's day.
            event.log.all()._raw_delete(event.log.db)
            event.hoists.all().delete()
        if story:
            self.write_story(event, ends_ago)
            self.report(event)
        self.stdout.write(f"Demo event ready: /e/{event.slug}/ (officer panel: /e/{event.slug}/officer/)")

    def write_story(self, event, ends_ago):
        """A light-wind morning at a team racing event with supplied boats. Every step goes
        through the same rules as the officer panel, with its time set in the past."""
        start = timezone.now() - timedelta(minutes=ends_ago + STORY_MINUTES)
        if timezone.localtime(start).date() != timezone.localdate():
            self.stdout.write(self.style.WARNING(
                "The story starts before midnight, so \"Today's log\" will show yesterday's times. "
                "Run it later in the day."))
        signals = {s.code: s for s in Signal.objects.all()}

        def at(minutes):
            return start + timedelta(minutes=minutes)

        def clock(minutes):
            return timezone.localtime(at(minutes)).strftime("%H:%M")

        def hoist(minutes, code, number=None, note=""):
            return services.hoist(event, signals[code], number=number, note=note, now=at(minutes))

        # One push at the end (in report), not one for every step.
        with push.paused(), transaction.atomic():
            hoist(0, "Y")
            hoist(15, "L_NUM", 1, f"First warning signal moved to {clock(130)}")
            hoist(60, "AP", note=f"No wind. Next update {clock(105)}")
            hoist(105, "RESUMES", note="Breeze filling in from the south")
            hoist(110, "NEXT_FLIGHT", 1, "Crews to the changeover pontoon")
            hoist(145, "NEXT_FLIGHT", 2)
            hoist(180, "NEXT_FLIGHT", 3)
            ap = hoist(250, "AP", note=f"Break. Racing resumes {clock(STORY_MINUTES)}")
            # AP comes down before the next flight is called, as its own meaning says it must.
            services.lower(ap, now=at(290))
            hoist(STORY_MINUTES, "NEXT_FLIGHT", 4)

    def report(self, event):
        for entry in event.log.order_by("id"):
            when = timezone.localtime(entry.at).strftime("%H:%M")
            self.stdout.write(f"  {when}  {entry.hoist.title:<20} {entry.get_action_display().lower()}")
        flying = ", ".join(h.title for h in event.hoists.flying())
        self.stdout.write(f"Flying now: {flying}")
        sent = push.send(event.pk)
        self.stdout.write(f"Pushed to {sent} following phone(s)." if sent else
                          "No push sent (no phone following, or no key in this shell): turn Follow on in the app.")
        self.stdout.write("On camera: officer panel, tap N over A, note \"Thunderstorm approaching. All boats ashore.\"")
        self.stdout.write("Second beat: L over 2, note \"Protest time limit extended\"; then lower Y.")
