# vans-skatespace-session-alert

Sends a phone notification when an adult session starting at 6pm or later has
spots at Skate Space 198. Tap **Register** to open the Eventbrite ticket screen. It never registers for you.
A second, silent message has an invitation you can copy and send to friends.

## How it runs
GitHub Actions checks at about :07 and :37 every hour (`.github/workflows/check.yml`).
A run that starts on a Friday between 11am and 1pm New York time keeps checking every
minute until 1pm, because sessions usually go up at noon. As of 2026-12-25, all 15
upcoming sessions had been published on a Friday at 12:00pm New York time.

Alerts come from a private Telegram bot. To connect one, create it with
[@BotFather](https://t.me/BotFather), then run `python3 setup_telegram.py`. It saves the bot
token and chat ID as the repo secrets `TELEGRAM_TOKEN` and `TELEGRAM_CHAT_ID`, and in
`telegram.json` on your computer, which Git ignores. Anyone with the token controls the bot.

- **Check now:** `gh workflow run check.yml`
- **Pause or resume:** `gh workflow disable check.yml` / `gh workflow enable check.yml`
- **Tests:** `python3 -m unittest`
- **Format:** `uvx black .` ([Black](https://black.readthedocs.io), default settings)

`state.json` lists the sessions that were open at the last check. You get one alert per
session, and another if a sold-out session reopens. If 15 checks in a row fail, you get one warning.

## Limits
- Scheduled runs can start late or be skipped when GitHub is busy.
- GitHub turns off schedules in public repos after 60 days without activity.
- It uses an Eventbrite address that needs no login but isn't documented for this use, so it could
  change. Eventbrite's terms restrict scraping; their full text has not been reviewed.

## Running on a Mac instead
`./install.sh` checks every 2 minutes while the Mac is awake; `./install.sh --remove` stops it.
Don't run both, or you will get every alert twice.

## Similar projects
Ideas only; no code was copied.
- [turrell-ticket-monitor](https://github.com/muchomark/turrell-ticket-monitor): use uncached
  session data, alert on sold out -> available, warn when checks keep failing.
- [eventbrite-notifier](https://github.com/tkwidmer/eventbrite-notifier): local polling on a Mac.
- [eb-scraper](https://github.com/TorinoTech/eb-scraper): watching an organizer instead of one event.
