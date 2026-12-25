import unittest
from datetime import datetime, timezone
from unittest import mock

import skate_alert

NOW = datetime(2026, 12, 25, 18, tzinfo=timezone.utc)


def event(
    id="1",
    name="Skate Session 3",
    local="2099-01-02T19:30:00",
    utc="2099-01-03T00:30:00Z",
    available=True,
):
    return {
        "id": id,
        "name": {"text": name},
        "url": f"https://example.com/{id}",
        "start": {"local": local, "utc": utc},
        "end": {"local": "2099-01-02T21:00:00"},
        "ticket_availability": {"has_available_tickets": available},
    }


class IsWanted(unittest.TestCase):
    def test_filters(self):
        cases = [
            ("evening adult", event(), True),
            ("exactly 6pm", event(local="2027-01-02T18:00:00"), True),
            ("5:59pm", event(local="2027-01-02T17:59:00"), False),
            ("kids", event(name="Kids Session"), False),
            ("sold out", event(available=False), False),
            ("already started", event(utc="2026-12-25T17:00:00Z"), False),
        ]
        for label, case, expected in cases:
            with self.subTest(label):
                self.assertEqual(skate_alert.is_wanted(case, NOW), expected)


class Check(unittest.TestCase):
    def run_check(self, state, *events, **push_options):
        with mock.patch.object(
            skate_alert, "fetch_events", return_value=events
        ), mock.patch.object(skate_alert, "share"), mock.patch.object(
            skate_alert, "push", **push_options
        ) as push:
            skate_alert.check(state)
        return push.call_count

    def test_alerts_once_then_again_after_reopening(self):
        state = {"open": []}
        self.assertEqual(self.run_check(state, event()), 1)
        self.assertEqual(self.run_check(state, event()), 0)
        self.assertEqual(self.run_check(state, event(available=False)), 0)
        self.assertEqual(self.run_check(state, event()), 1)

    def test_failed_push_is_retried(self):
        state = {"open": []}
        with self.assertRaises(OSError):
            self.run_check(state, event(), side_effect=OSError)
        self.assertEqual(self.run_check(state, event()), 1)


class Alert(unittest.TestCase):
    def test_sends_telegram_message_with_links(self):
        config = {"TELEGRAM_TOKEN": "TOKEN", "TELEGRAM_CHAT_ID": "7"}
        with mock.patch.dict(skate_alert.os.environ, config), mock.patch.object(
            skate_alert, "request_json"
        ) as request:
            skate_alert.alert(event(id="42"))
        url, body = request.call_args_list[0].args
        self.assertEqual(url, "https://api.telegram.org/botTOKEN/sendMessage")
        self.assertEqual(body["chat_id"], "7")
        register, page = body["reply_markup"]["inline_keyboard"][0]
        self.assertTrue(register["url"].endswith("/checkout-external?eid=42"))
        self.assertEqual(page["url"], "https://example.com/42")

    def test_invitation_fits_the_copy_button(self):
        url = "https://www.eventbrite.com/e/skate-session-3-tickets-2006662811487"
        text = skate_alert.invitation({**event(), "url": url})
        self.assertIn("Fri Jan 2, 7:30-9:00 PM", text)
        self.assertTrue(text.endswith(url))
        self.assertLessEqual(len(text), 256)

    def test_failed_invitation_does_not_fail_the_alert(self):
        with mock.patch.object(
            skate_alert, "push", side_effect=[None, OSError]
        ) as push:
            skate_alert.alert(event())
        self.assertEqual(push.call_count, 2)


class RequestJson(unittest.TestCase):
    def test_body_is_labelled_as_json(self):
        with mock.patch.object(skate_alert.urllib.request, "urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"{}"
            skate_alert.request_json("https://example.com", {"a": 1})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Content-type"), "application/json")


class RunOnce(unittest.TestCase):
    def test_warning_is_retried_until_sent_then_not_repeated(self):
        state = {"open": [], "failures": 0, "warned": False}
        limit = skate_alert.FAILURES_BEFORE_WARNING
        with mock.patch.object(
            skate_alert, "load_state", return_value=state
        ), mock.patch.object(skate_alert, "save_state"), mock.patch.object(
            skate_alert, "fetch_events", side_effect=OSError
        ), mock.patch.object(
            skate_alert, "push"
        ) as push:
            for _ in range(limit - 1):
                skate_alert.run_once()
            self.assertEqual(push.call_count, 0)
            push.side_effect = OSError
            skate_alert.run_once()
            push.side_effect = None
            for _ in range(5):
                skate_alert.run_once()
        self.assertEqual(push.call_count, 2)  # one failed, one delivered


class PostingTime(unittest.TestCase):
    def test_friday_window_in_summer_and_winter(self):
        cases = [
            ("Fri 10:59 EST", datetime(2027, 1, 8, 15, 59, tzinfo=timezone.utc), False),
            ("Fri 11:00 EST", datetime(2027, 1, 8, 16, 0, tzinfo=timezone.utc), True),
            ("Fri 12:59 EST", datetime(2027, 1, 8, 17, 59, tzinfo=timezone.utc), True),
            ("Fri 13:00 EST", datetime(2027, 1, 8, 18, 0, tzinfo=timezone.utc), False),
            ("Fri 12:00 EDT", datetime(2027, 7, 9, 16, 0, tzinfo=timezone.utc), True),
            ("Thu 12:00 EST", datetime(2027, 1, 7, 17, 0, tzinfo=timezone.utc), False),
        ]
        for label, now, expected in cases:
            with self.subTest(label):
                self.assertEqual(skate_alert.is_posting_time(now), expected)


class FetchEvents(unittest.TestCase):
    def test_reads_every_page(self):
        pages = [
            {"events": [1], "pagination": {"has_more_items": True}},
            {"events": [2], "pagination": {"has_more_items": False}},
        ]
        with mock.patch.object(skate_alert, "request_json", side_effect=pages):
            self.assertEqual(skate_alert.fetch_events(), [1, 2])


if __name__ == "__main__":
    unittest.main()
