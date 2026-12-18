import os
import re
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
URL = "https://www.theforge.gg/runesmith"
ROLE_PING = "@everyone"  # Or "<@&YOUR_ROLE_ID>" to ping a specific guild role
IS_MANUAL_TEST = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

def send_discord_alert(title, description, color=15844367, ping=True):
    payload = {
        "content": ROLE_PING if ping else "",
        "embeds": [{
            "title": title,
            "description": description,
            "color": color,
            "url": URL
        }]
    }
    response = requests.post(WEBHOOK_URL, json=payload)
    if response.status_code not in (200, 204):
        print(f"[Discord Error] Status {response.status_code}: {response.text}")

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
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            timezone_id="Asia/Manila"
        )
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)

        # Wait up to 15 seconds for the React timer component to hydrate
        try:
            page.wait_for_function(
                """() => {
                    const txt = document.body.innerText || '';
                    return txt.includes('Next visit') || txt.includes('Leaves in') || txt.includes('At the forge');
                }""",
                timeout=15000
            )
        except Exception:
            pass

        body_text = page.inner_text("body")
        browser.close()

    lines = [line.strip() for line in body_text.splitlines() if line.strip()]
    status_line = ""
    schedule_line = ""

    for i, line in enumerate(lines):
        if "Next visit" in line or "Leaves in" in line or "At the forge" in line:
            status_line = line
            if i + 1 < len(lines):
                schedule_line = lines[i + 1]
            break

    print(f"[Checked] {status_line} | {schedule_line}")

    # Sends a silent (no @everyone) test confirmation whenever you click "Run workflow"
    if IS_MANUAL_TEST:
        if status_line:
            send_discord_alert(
                "✅ Runesmith Bot Check Passed!",
                f"**Current Timer:** {status_line}\n**Schedule (PHT):** {schedule_line}\n\n*Automatic 24/7 monitoring is active!*",
                color=3447003,
                ping=False
            )
        else:
            snippet = "\n".join(lines[5:18])[:900]
            send_discord_alert(
                "⚠️ Bot Ran, Timer Not Found",
                f"Page loaded, but timer wasn't rendered. Text seen around header:\n```{snippet}```",
                color=15158332,
                ping=False
            )

    # Normal 24/7 Spawn Alerts
    if "Leaves in" in status_line or "At the forge" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        if secs_left is None or secs_left > 600:
            send_discord_alert(
                "⚒️ Wandering Runesmith is HERE!",
                f"**Status:** {status_line}\n**Upcoming (PHT):** {schedule_line}\nHe stays near the forge for **15 minutes**!",
                color=5763719,
                ping=True
            )

    elif "Next visit" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        if secs_left is not None and 300 < secs_left <= 600:
            send_discord_alert(
                "⏳ Wandering Runesmith Arriving Soon!",
                f"**{status_line}**\n**Schedule (PHT):** {schedule_line}\nGet your gold and runes ready!",
                color=15844367,
                ping=True
            )

if __name__ == "__main__":
    check_once()
