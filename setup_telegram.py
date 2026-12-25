"""Connect the alerts to your Telegram bot. Run it once, in a terminal."""

import getpass
import json
import re
import subprocess
import urllib.error

import skate_alert


def call(token, method):
    url = f"https://api.telegram.org/bot{token}/{method}"
    return skate_alert.request_json(url)["result"]


def ask_for_bot():
    """Ask until Telegram accepts the token. Never prints what was pasted."""
    while True:
        pasted = getpass.getpass("Paste the bot token (it stays hidden), then Enter: ")
        match = re.search(r"\d+:[\w-]{30,}", pasted)
        if not match:
            print(
                f"That wasn't a full token (got {len(pasted)} characters). Copy all of it "
                "from BotFather, numbers and colon included, and paste it here."
            )
            continue
        try:
            return match.group(), call(match.group(), "getMe")["username"]
        except urllib.error.HTTPError as error:
            print(f"Telegram rejected that token ({error.code}). Copy the newest one.")


def main():
    token, bot = ask_for_bot()
    input(f"Open https://t.me/{bot}, tap Start, send it 'hi', then press Enter here: ")

    chats = [u["message"]["chat"] for u in call(token, "getUpdates") if "message" in u]
    if not chats:
        raise SystemExit("No message found. Send the bot 'hi' and run this again.")
    chat = chats[-1]
    if input(f"Send alerts to {chat.get('first_name')}? [y/N] ").lower() != "y":
        raise SystemExit("Stopped. Nothing was saved.")

    chat_id = str(chat["id"])
    skate_alert.CONFIG_FILE.touch(mode=0o600)
    skate_alert.CONFIG_FILE.write_text(json.dumps({"token": token, "chat_id": chat_id}))
    for name, value in {"TELEGRAM_TOKEN": token, "TELEGRAM_CHAT_ID": chat_id}.items():
        subprocess.run(
            ["gh", "secret", "set", name], input=value, text=True, check=True
        )
    skate_alert.push(
        "Skate alerts are connected.",
        skate_alert.link(
            "Skatepark", f"https://www.eventbrite.com/o/{skate_alert.ORGANIZER}"
        ),
    )
    print("Done. Check Telegram for a test message.")


if __name__ == "__main__":
    main()
