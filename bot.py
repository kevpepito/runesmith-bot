import os
import re
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
URL = "https://theforge.gg"
ROLE_PING = "@everyone"  # Or "<@&YOUR_ROLE_ID>" to ping a specific guild role
ALERT_MINUTES_BEFORE = 10  # Pings when he is 10 minutes or less away

def send_discord_alert(title, description, color=15844367):
    payload = {
        "content": ROLE_PING,
        "embeds": [{
            "title": title,
            "description": description,
            "color": color,
            "url": URL
        }]
    }
    requests.post(WEBHOOK_URL, json=payload)

def parse_countdown_seconds(text):
    hours = re.search(r"(\d+)h", text)
    minutes = re.search(r"(\d+)m", text)
    seconds = re.search(r"(\d+)s", text)
    total = 0
    if hours:
        total += int(hours.group(1)) * 3600
    if minutes:
        total += int(minutes.group(1)) * 60
    if seconds:
        total += int(seconds.group(1))
    return total if (hours or minutes or seconds) else None

def check_once():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(2000)
        body_text = page.inner_text("body")
        browser.close()

    lines = [line.strip() for line in body_text.splitlines() if line.strip()]
    status_line = ""
    schedule_line = ""

    for i, line in enumerate(lines):
        if "Next visit in" in line or "Leaves in" in line or "At the forge" in line:
            status_line = line
            if i + 1 < len(lines):
                schedule_line = lines[i + 1]
            break

    print(f"[Checked] {status_line} | {schedule_line}")

    if "Leaves in" in status_line or "At the forge" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        # Only ping during the first 5 minutes of his 15-minute stay so it doesn't double-ping
        if secs_left is None or secs_left > 600:
            send_discord_alert(
                "⚒️ Wandering Runesmith is HERE!",
                f"**Status:** {status_line}\n**Upcoming:** {schedule_line}\nHe stays near the forge for **15 minutes**!",
                color=5763719
            )

    elif "Next visit in" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        # Pings once when countdown is between 5 and 10 minutes
        if secs_left is not None and 300 < secs_left <= 600:
            send_discord_alert(
                "⏳ Wandering Runesmith Arriving Soon!",
                f"**{status_line}**\n**Schedule:** {schedule_line}\nGet your gold and runes ready!",
                color=15844367
            )

if __name__ == "__main__":
    check_once()
