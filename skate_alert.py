"""Push a phone alert when an adult evening session opens at Skate Space 198.

Runs one check and exits, except around the usual Friday noon posting time,
when it keeps checking every minute until 1pm. GitHub Actions starts it on a
schedule (see .github/workflows/check.yml).
It only sends a link. It never registers for anything.
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ORGANIZER = "28177953553"
EARLIEST_HOUR = 18  # 6pm, in the skatepark's local time
FAILURES_BEFORE_WARNING = 15  # checks in a row
NEW_YORK = ZoneInfo("America/New_York")
FRIDAY = 4

EVENTS_URL = (
    f"https://www.eventbrite.com/api/v3/organizers/{ORGANIZER}/events/"
    "?status=live&order_by=start_asc&expand=ticket_availability"
)
HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "state.json"
CONFIG_FILE = HERE / "telegram.json"


def request_json(url, body=None):
    data = json.dumps(body).encode() if body else None
    headers = {"User-Agent": "skate-alert/1.0", "Content-Type": "application/json"}
    request = urllib.request.Request(url, data, headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_events():
    events, number, more = [], 1, True
    while more:
        page = request_json(f"{EVENTS_URL}&page={number}")
        events += page["events"]
        more = page["pagination"]["has_more_items"]
        number += 1
    return events


def start_time(event):
    return datetime.fromisoformat(event["start"]["local"])


def is_wanted(event, now):
    """An adult session, starting at 6pm or later, that can be booked right now."""
    starts_utc = datetime.fromisoformat(event["start"]["utc"].replace("Z", "+00:00"))
    return (
        "kids" not in event["name"]["text"].lower()
        and start_time(event).hour >= EARLIEST_HOUR
        and event["ticket_availability"]["has_available_tickets"] is True
        and starts_utc > now
    )


def telegram_config():
    if "TELEGRAM_TOKEN" in os.environ:
        return os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    config = json.loads(CONFIG_FILE.read_text())
    return config["token"], config["chat_id"]


def push(text, *buttons, silent=False):
    """Send a Telegram message with a row of buttons under it."""
    token, chat_id = telegram_config()
    request_json(
        f"https://api.telegram.org/bot{token}/sendMessage",
        {
            "chat_id": chat_id,
            "text": text,
            "disable_notification": silent,
            "reply_markup": {"inline_keyboard": [buttons]},
        },
    )


def link(label, url):
    return {"text": label, "url": url}


def invitation(event):
    """Text to forward to friends. Telegram's copy button allows 256 characters."""
    start = start_time(event)
    end = datetime.fromisoformat(event["end"]["local"])
    return (
        f"Skate session {start:%a %b %-d}, {start:%-I:%M}-{end:%-I:%M %p} at Skate Space 198 "
        "(198 Randolph St, Brooklyn). Free, but you each need to register: "
        f"{event['url']}"
    )


def share(event):
    text = invitation(event)
    push(text, {"text": "Copy for friends", "copy_text": {"text": text}}, silent=True)


def alert(event):
    when = start_time(event).strftime("%a %b %-d, %-I:%M %p")
    push(
        f"Skate spot open: {when}\n{event['name']['text']}",
        link(
            "Register",
            f"https://www.eventbrite.com/checkout-external?eid={event['id']}",
        ),
        link("Event page", event["url"]),
    )
    print(f"alerted: {when} {event['url']}")
    try:
        share(event)
    except Exception as error:  # the alert was sent, so don't cause it to repeat
        print(f"could not send the invitation: {error!r}", file=sys.stderr)


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"open": [], "failures": 0, "warned": False}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state))


def check(state):
    """Alert for each wanted session that was not open at the last check.

    Comparing with the last check covers both new sessions and sold-out ones
    that reopen after a cancellation.
    """
    wanted = {
        e["id"]: e for e in fetch_events() if is_wanted(e, datetime.now(timezone.utc))
    }
    state["open"] = [i for i in state["open"] if i in wanted]
    for event_id, event in wanted.items():
        if event_id not in state["open"]:
            alert(event)
            state["open"].append(event_id)  # only after the push succeeded


def run_once():
    state = load_state()
    try:
        check(state)
        state["failures"] = 0
        state["warned"] = False
    except Exception as error:  # any failure should be counted, not just network ones
        state["failures"] += 1
        if state["failures"] == 1:  # log the start of an outage, not every check
            print(
                f"{datetime.now():%Y-%m-%d %H:%M} check failed: {error!r}",
                file=sys.stderr,
            )
        if state["failures"] >= FAILURES_BEFORE_WARNING and not state["warned"]:
            try:
                push(
                    "Skate alerts have stopped working. "
                    f"The last {state['failures']} checks failed: {error!r}",
                    link("Eventbrite", f"https://www.eventbrite.com/o/{ORGANIZER}"),
                )
                state["warned"] = True
            except Exception as push_error:  # try again after the next check
                print(f"could not send the warning: {push_error!r}", file=sys.stderr)
    finally:
        save_state(state)


def is_posting_time(now):
    """Fridays from 11am to 1pm in New York. Sessions usually go up at noon."""
    local = now.astimezone(NEW_YORK)
    return local.weekday() == FRIDAY and local.hour in (11, 12)


def main():
    run_once()
    while is_posting_time(datetime.now(timezone.utc)):
        time.sleep(60)
        run_once()


if __name__ == "__main__":
    main()
