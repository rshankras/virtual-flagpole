from django.db import models
from django.db.models.functions import Coalesce


class Event(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True)
    date = models.DateField()
    venue = models.CharField(max_length=120, blank=True)
    # Sailing Instructions Guide 5.2: "1 minute" becomes "not less than N minutes" ashore.
    ap_minutes = models.PositiveSmallIntegerField(default=30)
    signal_station = models.CharField(
        max_length=120, default="the flagpole outside the race office"
    )

    def __str__(self):
        return self.name


class Signal(models.Model):
    """A signal the race officer can hoist. The set is fixed by a data migration."""

    FLAG = "flag"
    MESSAGE = "message"
    KIND_CHOICES = [(FLAG, "Flag signal"), (MESSAGE, "Event message")]

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    # Flags top to bottom, e.g. "AP,NUM". NUM is the numeral pennant for the hoist's number.
    flags = models.CharField(max_length=30, blank=True)
    # Plain meaning; may use {n} (the hoist's number), {hours} ("hour" or "hours")
    # and {minutes} (the event's AP minutes).
    meaning = models.CharField(max_length=200)
    # Signals in the same group cannot fly together: hoisting one lowers the others.
    group = models.CharField(max_length=20)
    # Label for the number this signal needs, e.g. "Hours"; blank if it takes none.
    number_label = models.CharField(max_length=30, blank=True)
    number_min = models.PositiveSmallIntegerField(default=1)
    number_max = models.PositiveSmallIntegerField(default=9)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name

    @property
    def takes_number(self):
        return bool(self.number_label)

    @property
    def flag_list(self):
        return [f for f in self.flags.split(",") if f]


class HoistQuerySet(models.QuerySet):
    def flying(self):
        return self.filter(lowered_at__isnull=True)


class Hoist(models.Model):
    """One time a signal went up. lowered_at is empty while it is flying."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="hoists")
    signal = models.ForeignKey(Signal, on_delete=models.PROTECT)
    number = models.PositiveSmallIntegerField(null=True, blank=True)
    note = models.CharField(max_length=140, blank=True)
    raised_at = models.DateTimeField()
    lowered_at = models.DateTimeField(null=True, blank=True)
    # The hoist that lowered this one because the two could not fly together.
    lowered_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="replaced"
    )
    withdrawn = models.BooleanField(default=False)

    objects = HoistQuerySet.as_manager()

    class Meta:
        ordering = ["signal__order", "-raised_at"]
        constraints = [
            # A backstop for the rule in services.hoist: the same signal (with the same
            # number) cannot be flying twice at one event.
            models.UniqueConstraint(
                "event", "signal", Coalesce("number", 0),
                condition=models.Q(lowered_at__isnull=True),
                name="one_flying_hoist_per_signal",
            )
        ]

    def __str__(self):
        return self.title

    @property
    def title(self):
        return signal_title(self.signal, self.number)

    @property
    def meaning(self):
        return signal_meaning(self.signal, self.number, self.event)


class LogEntry(models.Model):
    """The day's log. Rows are only ever added; saving an existing row or deleting one fails."""

    RAISED = "raised"
    LOWERED = "lowered"
    WITHDRAWN = "withdrawn"
    RESTORED = "restored"
    ACTION_CHOICES = [
        (RAISED, "Raised"),
        (LOWERED, "Lowered"),
        (WITHDRAWN, "Withdrawn (wrong tap)"),
        (RESTORED, "Raised again"),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="log")
    hoist = models.ForeignKey(Hoist, on_delete=models.PROTECT, related_name="log")
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    at = models.DateTimeField()

    class Meta:
        ordering = ["-at", "-id"]
        verbose_name_plural = "log entries"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Log entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Log entries cannot be deleted.")


def signal_title(signal, number):
    if not signal.takes_number or number is None:
        return signal.name
    # Names that take a number end in " N", e.g. "AP over N" becomes "AP over 2".
    if signal.name.endswith(" N"):
        return f"{signal.name[:-1]}{number}"
    return f"{signal.name} {number}"


def signal_meaning(signal, number, event):
    return signal.meaning.format(
        n=number, minutes=event.ap_minutes, hours="hour" if number == 1 else "hours"
    )


class ActivityToken(models.Model):
    """A Live Activity on someone's iPhone that follows an event. Apple gives each one a
    push token; the server sends signal changes to it. Tokens hold no personal data."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="activity_tokens")
    token = models.CharField(max_length=512, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.event.slug}: {self.token[:12]}…"
