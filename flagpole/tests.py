from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import services
from .models import Event, Hoist, LogEntry, Signal
from .services import FlagpoleError


class FlagpoleTestCase(TestCase):
    def setUp(self):
        self.event = Event.objects.create(name="Test regatta", slug="test", date=date(2026, 12, 13), ap_minutes=30)
        self.t0 = timezone.now()

    def sig(self, code):
        return Signal.objects.get(code=code)

    def flying(self):
        return sorted(h.title for h in self.event.hoists.flying())

    def log(self):
        return [(e.hoist.title, e.action) for e in self.event.log.order_by("id")]


class HoistAndLowerTests(FlagpoleTestCase):
    def test_signal_set_is_loaded(self):
        self.assertEqual(Signal.objects.count(), 9)

    def test_hoist_then_lower_logs_both(self):
        h = services.hoist(self.event, self.sig("AP"), now=self.t0)
        self.assertEqual(self.flying(), ["AP"])
        services.lower(h, now=self.t0 + timedelta(minutes=5))
        self.assertEqual(self.flying(), [])
        self.assertEqual(self.log(), [("AP", "raised"), ("AP", "lowered")])

    def test_meaning_uses_event_minutes_and_number(self):
        h = services.hoist(self.event, self.sig("AP"))
        self.assertIn("not less than 30 minutes", h.meaning)
        h = services.hoist(self.event, self.sig("AP_NUM"), number=1)
        self.assertEqual(h.title, "AP over 1")
        self.assertIn("by 1 hour from", h.meaning)
        h = services.hoist(self.event, self.sig("NEXT_FLIGHT"), number=12)
        self.assertEqual(h.title, "Next flight 12")

    def test_number_required_and_in_range(self):
        for bad in (None, 0, 10):
            with self.assertRaises(FlagpoleError):
                services.hoist(self.event, self.sig("AP_NUM"), number=bad)
        self.assertEqual(Hoist.objects.count(), 0)

    def test_number_ignored_for_signal_without_one(self):
        h = services.hoist(self.event, self.sig("Y"), number=4)
        self.assertIsNone(h.number)

    def test_same_signal_twice_is_refused(self):
        services.hoist(self.event, self.sig("L"))
        with self.assertRaises(FlagpoleError):
            services.hoist(self.event, self.sig("L"))

    def test_database_refuses_a_second_flying_copy(self):
        from django.db import IntegrityError, transaction
        services.hoist(self.event, self.sig("AP"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Hoist.objects.create(event=self.event, signal=self.sig("AP"), raised_at=self.t0)
        services.lower(self.event.hoists.flying().get())
        services.hoist(self.event, self.sig("AP"))  # fine again once the first is down

    def test_undo_twice_is_refused(self):
        h = services.hoist(self.event, self.sig("AP"), now=self.t0)
        services.undo(h, now=self.t0)
        with self.assertRaises(FlagpoleError):
            services.undo(h, now=self.t0)
        self.assertEqual(self.event.log.filter(action="withdrawn").count(), 1)

    def test_lowering_twice_is_refused(self):
        h = services.hoist(self.event, self.sig("Y"))
        services.lower(h)
        with self.assertRaises(FlagpoleError):
            services.lower(h)


class ContradictionTests(FlagpoleTestCase):
    def test_contradicting_signal_is_lowered_and_both_logged(self):
        services.hoist(self.event, self.sig("AP"), now=self.t0)
        services.hoist(self.event, self.sig("NEXT_FLIGHT"), number=3, now=self.t0 + timedelta(minutes=2))
        self.assertEqual(self.flying(), ["Next flight 3"])
        self.assertEqual(self.log(), [("AP", "raised"), ("AP", "lowered"), ("Next flight 3", "raised")])

    def test_new_number_replaces_old(self):
        services.hoist(self.event, self.sig("L_NUM"), number=1)
        services.hoist(self.event, self.sig("L_NUM"), number=2)
        self.assertEqual(self.flying(), ["L over 2"])

    def test_different_groups_fly_together(self):
        services.hoist(self.event, self.sig("AP"))
        services.hoist(self.event, self.sig("L"))
        services.hoist(self.event, self.sig("Y"))
        self.assertEqual(self.flying(), ["AP", "L", "Y"])


class UndoTests(FlagpoleTestCase):
    def test_undo_within_a_minute_restores_what_was_lowered(self):
        services.hoist(self.event, self.sig("AP"), now=self.t0)
        wrong = services.hoist(self.event, self.sig("AP_A"), now=self.t0 + timedelta(minutes=5))
        services.undo(wrong, now=self.t0 + timedelta(minutes=5, seconds=30))
        self.assertEqual(self.flying(), ["AP"])
        ap = self.event.hoists.flying().get()
        self.assertEqual(ap.raised_at, self.t0, "restored signal keeps its original 'up since'")
        self.assertEqual(
            self.log(),
            [("AP", "raised"), ("AP", "lowered"), ("AP over A", "raised"),
             ("AP over A", "withdrawn"), ("AP", "restored")],
        )

    def test_undo_after_a_minute_is_refused(self):
        h = services.hoist(self.event, self.sig("AP"), now=self.t0)
        with self.assertRaises(FlagpoleError):
            services.undo(h, now=self.t0 + timedelta(seconds=61))
        self.assertEqual(self.flying(), ["AP"])

    def test_only_the_latest_hoist_can_be_undone(self):
        first = services.hoist(self.event, self.sig("AP"), now=self.t0)
        services.hoist(self.event, self.sig("Y"), now=self.t0 + timedelta(seconds=10))
        with self.assertRaises(FlagpoleError):
            services.undo(first, now=self.t0 + timedelta(seconds=20))

    def test_lowered_signal_cannot_be_undone(self):
        h = services.hoist(self.event, self.sig("AP"), now=self.t0)
        services.lower(h, now=self.t0 + timedelta(seconds=10))
        self.assertIsNone(services.undoable(self.event, now=self.t0 + timedelta(seconds=20)))


class LogTests(FlagpoleTestCase):
    def test_log_cannot_be_edited_or_deleted(self):
        services.hoist(self.event, self.sig("AP"))
        entry = LogEntry.objects.get()
        entry.action = LogEntry.LOWERED
        with self.assertRaises(ValueError):
            entry.save()
        with self.assertRaises(ValueError):
            entry.delete()
        self.assertEqual(LogEntry.objects.get().action, LogEntry.RAISED)

    def test_version_changes_on_every_action(self):
        v0 = services.state_version(self.event)
        h = services.hoist(self.event, self.sig("AP"))
        v1 = services.state_version(self.event)
        services.lower(h)
        v2 = services.state_version(self.event)
        self.assertEqual(len({v0, v1, v2}), 3)


class ViewTests(FlagpoleTestCase):
    HX = {"HTTP_HX_REQUEST": "true"}

    def url(self, name, *args):
        return reverse(f"flagpole:{name}", args=[self.event.slug, *args])

    def test_public_pages_show_disclaimer_and_empty_state(self):
        for name in ("flagpole", "display"):
            r = self.client.get(self.url(name))
            self.assertContains(r, "The official signals are those displayed at the event")
            self.assertContains(r, "No signals")

    def test_poll_is_204_until_something_changes(self):
        r = self.client.get(self.url("flagpole"))
        version = r.context["version"]
        self.assertEqual(self.client.get(self.url("current"), {"v": version}).status_code, 204)
        services.hoist(self.event, self.sig("AP"))
        r = self.client.get(self.url("current"), {"v": version})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Racing is postponed")

    def test_hoist_needs_a_confirm_step(self):
        r = self.client.get(self.url("confirm_hoist", "AP"), **self.HX)
        self.assertContains(r, "Hoist AP?")
        self.assertEqual(Hoist.objects.count(), 0, "opening the confirm sheet hoists nothing")
        r = self.client.post(self.url("confirm_hoist", "AP"), {"note": "Waiting for wind"}, **self.HX)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="sheet" hx-swap-oob="true"')
        self.assertEqual(self.flying(), ["AP"])
        self.assertEqual(self.event.hoists.get().note, "Waiting for wind")

    def test_confirm_sheet_says_what_it_lowers(self):
        services.hoist(self.event, self.sig("AP"))
        r = self.client.get(self.url("confirm_hoist", "AP_A"), **self.HX)
        self.assertContains(r, "This lowers AP.")

    def test_lower_needs_a_confirm_step(self):
        h = services.hoist(self.event, self.sig("Y"))
        self.client.get(self.url("confirm_lower", h.id), **self.HX)
        self.assertEqual(self.flying(), ["Y"])
        self.client.post(self.url("confirm_lower", h.id), **self.HX)
        self.assertEqual(self.flying(), [])

    def test_refused_action_shows_an_error(self):
        r = self.client.post(self.url("confirm_hoist", "AP_NUM"), {}, **self.HX)
        self.assertContains(r, "choose a number")
        self.assertEqual(self.flying(), [])

    def test_undo_view(self):
        h = services.hoist(self.event, self.sig("AP"))
        r = self.client.get(self.url("officer"))
        self.assertContains(r, "Wrong tap?")
        self.client.post(self.url("undo", h.id), **self.HX)
        self.assertEqual(self.flying(), [])

    def test_every_flag_draws(self):
        for s in Signal.objects.all():
            numbers = range(s.number_min, min(s.number_max, 9) + 1) if s.takes_number else [None]
            for n in numbers:
                h = services.hoist(self.event, s, number=n)
                self.assertEqual(self.client.get(self.url("flagpole")).status_code, 200, h.title)
        self.assertEqual(self.client.get(reverse("flagpole:guide")).status_code, 200)


class ApiTests(FlagpoleTestCase):
    def test_state_json(self):
        services.hoist(self.event, self.sig("Y"), now=self.t0)
        services.hoist(self.event, self.sig("AP_NUM"), number=2, note="Light wind", now=self.t0)
        data = self.client.get(reverse("flagpole:api_state", args=["test"])).json()
        self.assertEqual(data["event"]["name"], "Test regatta")
        self.assertEqual([s["title"] for s in data["flying"]], ["AP over 2", "Y"], "racing signal first")
        top = data["flying"][0]
        self.assertEqual(top["flags"], ["AP", "NUM"])
        self.assertEqual(top["number"], 2)
        self.assertEqual(top["note"], "Light wind")
        self.assertEqual(top["raised_at"], int(self.t0.timestamp()))
        self.assertEqual(data["log"][0]["action_text"], "raised")
        self.assertIn("official signals", data["disclaimer"])

    def test_register_and_remove_activity_token(self):
        url = reverse("flagpole:api_activity_token", args=["test"])
        token = "ab" * 128  # Live Activity tokens are 128 bytes.
        r = self.client.post(url, {"token": token}, content_type="application/json")
        self.assertEqual(r.status_code, 201)
        r = self.client.post(url, {"token": token}, content_type="application/json")
        self.assertEqual(r.status_code, 200, "registering twice is fine")
        self.assertEqual(self.event.activity_tokens.count(), 1)
        r = self.client.delete(url, {"token": token}, content_type="application/json")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.event.activity_tokens.count(), 0)

    def test_bad_token_refused(self):
        url = reverse("flagpole:api_activity_token", args=["test"])
        for body in ({"token": "not hex!"}, {}, "garbage", {"token": 12345}, {"token": ["ab"]}):
            r = self.client.post(url, body, content_type="application/json")
            self.assertEqual(r.status_code, 400)


class PushTests(FlagpoleTestCase):
    def setUp(self):
        super().setUp()
        import tempfile
        from pathlib import Path

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        # A throwaway key made for the test, standing in for Apple's .p8 file.
        key = ec.generate_private_key(ec.SECP256R1())
        self.tmp = tempfile.TemporaryDirectory()
        self.key_path = Path(self.tmp.name) / "AuthKey_TEST.p8"
        self.key_path.write_bytes(
            key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
        )
        self.public_key = key.public_key()

    def tearDown(self):
        self.tmp.cleanup()

    def config(self):
        from .push import Config
        return Config({"APNS_KEY_PATH": str(self.key_path), "APNS_KEY_ID": "KEY1234567",
                       "APNS_TEAM_ID": "TEAM123456", "APNS_BUNDLE_ID": "com.example.flagpole"})

    def fake_apple(self, statuses):
        import httpx
        self.requests = []

        def handler(request):
            self.requests.append(request)
            token = request.url.path.rsplit("/", 1)[-1]
            status, text = statuses.get(token, (200, ""))
            return httpx.Response(status, text=text)

        return httpx.Client(transport=httpx.MockTransport(handler))

    def test_not_configured_sends_nothing(self):
        from .push import Config, send
        self.event.activity_tokens.create(token="aa" * 32)
        self.assertEqual(send(self.event.pk, config=Config({})), 0)

    def test_payload_carries_the_content_state_and_an_alert(self):
        from .push import payload
        services.hoist(self.event, self.sig("AP"))
        body = payload(self.event)["aps"]
        self.assertEqual(body["event"], "update")
        self.assertEqual(body["content-state"]["signals"][0]["title"], "AP")
        self.assertEqual(body["alert"]["title"], "AP is flying")
        services.lower(self.event.hoists.get())
        body = payload(self.event)["aps"]
        self.assertEqual(body["content-state"]["signals"], [])
        self.assertEqual(body["alert"]["title"], "No signals")

    def test_every_push_carries_a_stale_date(self):
        from .push import payload, stale_after_seconds
        services.hoist(self.event, self.sig("AP"))
        aps = payload(self.event, now=1_797_000_000)["aps"]
        self.assertEqual(aps["stale-date"], 1_797_000_000 + stale_after_seconds())
        self.assertGreater(stale_after_seconds(), 0)

    def test_heartbeat_is_silent(self):
        from .push import payload, send
        self.event.activity_tokens.create(token="aa" * 32)
        services.hoist(self.event, self.sig("AP"))
        aps = payload(self.event, heartbeat=True)["aps"]
        self.assertNotIn("alert", aps)
        self.assertEqual(aps["content-state"]["signals"][0]["title"], "AP")
        self.assertIn("stale-date", aps)
        client = self.fake_apple({})
        self.assertEqual(send(self.event.pk, config=self.config(), client=client, heartbeat=True), 1)
        self.assertEqual(self.requests[0].headers["apns-priority"], "10", "low priority arrives late")
        self.assertNotIn(b"alert", self.requests[0].content)

    def test_send_signs_and_addresses_each_token(self):
        import json as jsonlib

        import jwt
        from .push import send
        good, gone, bad = "aa" * 32, "bb" * 32, "cc" * 32
        for t in (good, gone, bad):
            self.event.activity_tokens.create(token=t)
        services.hoist(self.event, self.sig("L"))
        client = self.fake_apple({gone: (410, '{"reason":"Unregistered"}'),
                                  bad: (400, '{"reason":"BadDeviceToken"}')})
        self.assertEqual(send(self.event.pk, config=self.config(), client=client), 1)

        r = self.requests[0]
        self.assertTrue(str(r.url).startswith("https://api.sandbox.push.apple.com/3/device/"))
        self.assertEqual(r.headers["apns-push-type"], "liveactivity")
        self.assertEqual(r.headers["apns-topic"], "com.example.flagpole.push-type.liveactivity")
        signed = r.headers["authorization"].removeprefix("bearer ")
        claims = jwt.decode(signed, self.public_key, algorithms=["ES256"])
        self.assertEqual(claims["iss"], "TEAM123456")
        self.assertEqual(jwt.get_unverified_header(signed)["kid"], "KEY1234567")
        self.assertEqual(jsonlib.loads(r.content)["aps"]["content-state"]["signals"][0]["code"], "L")

        remaining = {t.token: t for t in self.event.activity_tokens.all()}
        self.assertNotIn(gone, remaining, "ended activities are forgotten")
        self.assertIsNotNone(remaining[good].last_sent_at)
        self.assertIn("BadDeviceToken", remaining[bad].last_error,
                      "a wrong push environment must not wipe the followers")

    def test_every_change_schedules_a_push(self):
        from unittest import mock
        with mock.patch("flagpole.push._send_safely") as sender:
            with self.captureOnCommitCallbacks(execute=True):
                h = services.hoist(self.event, self.sig("AP"))
            with self.captureOnCommitCallbacks(execute=True):
                services.lower(h)
            # The sender runs on a background thread; give it a moment.
            import time
            for _ in range(50):
                if sender.call_count >= 2:
                    break
                time.sleep(0.01)
        self.assertEqual(sender.call_count, 2)


class DemoStoryTests(TestCase):
    def test_story_builds_a_believable_day(self):
        from io import StringIO
        from unittest import mock

        from django.core.management import call_command

        with mock.patch("flagpole.push._send_safely") as background:
            out = StringIO()
            call_command("seed_demo", "--story", "--ends-ago", "20", stdout=out)
        background.assert_not_called()  # no push per step

        event = Event.objects.get(slug="demo")
        self.assertEqual(sorted(h.title for h in event.hoists.flying()), ["L over 1", "Next flight 4", "Y"])
        last = event.log.order_by("-id").first()
        minutes_ago = (timezone.now() - last.at).total_seconds() / 60
        self.assertAlmostEqual(minutes_ago, 20, delta=1)
        self.assertIsNone(services.undoable(event), "nothing left to undo, so the panel looks settled")
        self.assertEqual(event.log.filter(action="raised").count(), 9)
        self.assertIn("Flying now: ", out.getvalue())
        resumes = timezone.localtime(event.hoists.get(signal__code="NEXT_FLIGHT", number=4).raised_at)
        self.assertEqual(event.hoists.filter(note__endswith=resumes.strftime("%H:%M")).count(), 1,
                         "the lunch note names the time flight 4 was actually called")

        # Running it again starts over rather than piling up.
        call_command("seed_demo", "--story", stdout=StringIO())
        self.assertEqual(event.log.filter(action="raised").count(), 9)
