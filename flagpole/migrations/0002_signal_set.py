"""The demo's signal set. Sources and reasons are in signals-research.md (13 Dec 2026).

Groups: signals in one group cannot fly together. "racing" covers everything that says
whether racing is on; "notice" is L and L over a numeral; Y flies alongside anything.
"""

from django.db import migrations

SIGNALS = [
    # code, name, kind, flags, group, number label, max, meaning
    ("AP", "AP", "flag", "AP", "racing", "", 9,
     "Racing is postponed. Stay ashore. The next start is not less than {minutes} minutes after this flag comes down."),
    ("AP_NUM", "AP over N", "flag", "AP,NUM", "racing", "Hours of postponement", 9,
     "Racing is postponed by {n} {hours} from the scheduled starting time."),
    ("AP_A", "AP over A", "flag", "AP,A", "racing", "", 9,
     "Racing is postponed. No more racing today."),
    ("N_A", "N over A", "flag", "N,A", "racing", "", 9,
     "All races in progress are abandoned. No more racing today."),
    ("L", "L", "flag", "L", "notice", "", 9,
     "A notice to competitors has been posted. Read the official notice board."),
    ("L_NUM", "L over N", "flag", "L,NUM", "notice", "Amendment number", 9,
     "Amendment {n} to the sailing instructions has been posted. Read the official notice board."),
    ("Y", "Y", "flag", "Y", "safety", "", 9,
     "Wear a personal flotation device (lifejacket) at all times while afloat today."),
    ("NEXT_FLIGHT", "Next flight N", "message", "", "racing", "Flight number", 30,
     "Flight {n} is next. Crews for flight {n} to the changeover point now."),
    ("RESUMES", "Racing resumes soon", "message", "", "racing", "", 9,
     "Racing will begin soon. Be ready to go afloat."),
]


def add_signals(apps, schema_editor):
    Signal = apps.get_model("flagpole", "Signal")
    for order, (code, name, kind, flags, group, label, maximum, meaning) in enumerate(SIGNALS):
        Signal.objects.update_or_create(
            code=code,
            defaults=dict(name=name, kind=kind, flags=flags, group=group, number_label=label,
                          number_min=1, number_max=maximum, meaning=meaning, order=order),
        )


def remove_signals(apps, schema_editor):
    apps.get_model("flagpole", "Signal").objects.filter(code__in=[s[0] for s in SIGNALS]).delete()


class Migration(migrations.Migration):
    dependencies = [("flagpole", "0001_initial")]
    operations = [migrations.RunPython(add_signals, remove_signals)]
