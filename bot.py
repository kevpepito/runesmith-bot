import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
RUNESMITH_URL = "https://www.theforge.gg/runesmith"
EVENTS_URL = "https://www.theforge.gg/world-events"
RUNESMITH_PING = "<@&YOUR_RUNESMITH_ROLE_ID>"  # Replace with your numeric runesmith Role ID
COMETSTAR_PING = "<@&YOUR_COMETSTAR_ROLE_ID>"  # Replace with your numeric cometstar Role ID
IS_MANUAL_TEST = False
PHT = ZoneInfo("Asia/Manila")

# Guaranteed Comet Star hours in PHT (01:00, 07:00, 13:00, 19:00 UTC -> 3 AM, 9 AM, 3 PM, 9 PM PHT)
COMET_STAR_HOURS_PHT = {3, 9, 15, 21}

def send_discord_alert(title, description, url=RUNESMITH_URL, color=15844367, ping_text=""):
    payload = {
        "content": ping_text,
        "embeds": [{
            "title": title,
            "description": description,
            "color": color,
            "url": url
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

def check_runesmith(context):
    page = context.new_page()
    page.goto(RUNESMITH_URL, wait_until="domcontentloaded", timeout=60000)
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

    lines = [line.strip() for line in page.inner_text("body").splitlines() if line.strip()]
    page.close()

    status_line = ""
    schedule_line = ""
    for i, line in enumerate(lines):
        if "Next visit" in line or "Leaves in" in line or "At the forge" in line:
            status_line = line
            if i + 1 < len(lines):
                schedule_line = lines[i + 1]
            break

    print(f"[Runesmith] {status_line} | {schedule_line}")

    if "Leaves in" in status_line or "At the forge" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        # 2. Pings @runesmith RIGHT WHEN HE STARTS (first 5 mins of his 15-min stay: > 10 mins left)
        if secs_left is None or secs_left > 600:
            send_discord_alert(
                "⚒️ Wandering Runesmith is HERE!",
                f"**Status:** {status_line}\n**Upcoming (PHT):** {schedule_line}\nHe stays near the forge for **15 minutes**!",
                url=RUNESMITH_URL,
                color=5763719,
                ping_text=RUNESMITH_PING
            )
        # 3. Pings @runesmith ~5 MINUTES BEFORE HE LEAVES (<= 5 mins left)
        elif 0 < secs_left <= 300:
            send_discord_alert(
                "⚠️ Wandering Runesmith Leaving in ~5 Minutes!",
                f"**Status:** {status_line}\n**Upcoming (PHT):** {schedule_line}\nFinish your rune rerolls now before he leaves!",
                url=RUNESMITH_URL,
                color=15158332,
                ping_text=RUNESMITH_PING
            )

    # 1. Pings @runesmith ~5 MINUTES BEFORE HE ARRIVES (<= 5 mins left)
    elif "Next visit" in status_line:
        secs_left = parse_countdown_seconds(status_line)
        if secs_left is not None and 0 < secs_left <= 300:
            send_discord_alert(
                "⏳ Wandering Runesmith Arriving in ~5 Minutes!",
                f"**{status_line}**\n**Schedule (PHT):** {schedule_line}\nGet your gold and runes ready!",
                url=RUNESMITH_URL,
                color=15844367,
                ping_text=RUNESMITH_PING
            )

    return status_line, schedule_line

def check_comet_star():
    now_pht = datetime.now(PHT)
    minute = now_pht.minute
    next_hour = (now_pht.hour + 1) % 24

    # 1. Pings @cometstar 5 MINUTES BEFORE START (2:55 AM, 8:55 AM, 2:55 PM, 8:55 PM PHT)
    if 55 <= minute <= 59 and next_hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "☄️ Comet Star Starting in ~5 Minutes!",
            f"**Starts at:** {next_hour % 12 or 12}:00 {'AM' if next_hour < 12 else 'PM'} PHT (Lasts 30 mins)\n**Buffs:** +1 Ore/Rock, x1.5 Move Speed, Shiny Veins & **Star Dust** drops!",
            url=EVENTS_URL,
            color=10181046,
            ping_text=COMETSTAR_PING
        )
    # 2. Pings @cometstar RIGHT WHEN IT STARTS (3:00 AM, 9:00 AM, 3:00 PM, 9:00 PM PHT)
    elif 0 <= minute <= 4 and now_pht.hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "☄️ Comet Star is LIVE NOW!",
            "Guaranteed **Comet Star** is active for **30 minutes**! Mine shiny veins and low-tier rocks on early islands for **Star Dust**!",
            url=EVENTS_URL,
            color=5763719,
            ping_text=COMETSTAR_PING
        )
    # 3. Pings @cometstar 5 MINUTES BEFORE END (3:25 AM, 9:25 AM, 3:25 PM, 9:25 PM PHT)
    elif 25 <= minute <= 29 and now_pht.hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "⚠️ Comet Star Ending in ~5 Minutes!",
            f"**Ends at:** {now_pht.hour % 12 or 12}:30 {'AM' if now_pht.hour < 12 else 'PM'} PHT\nFinish breaking shiny veins for **Star Dust** before the event ends!",
            url=EVENTS_URL,
            color=15158332,
            ping_text=COMETSTAR_PING
        )

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            timezone_id="Asia/Manila"
        )
        rs_status, rs_schedule = check_runesmith(context)
        browser.close()

    check_comet_star()

    if IS_MANUAL_TEST:
        now_str = datetime.now(PHT).strftime("%I:%M %p PHT")
        send_discord_alert(
            "✅ Runesmith & Comet Star Bot Check Passed!",
            (
                f"**Time Checked:** {now_str}\n"
                f"**Runesmith:** {rs_status or 'Waiting for timer'}\n"
                f"**Upcoming (PHT):** {rs_schedule or 'N/A'}\n"
                f"**Comet Star:** Guaranteed at 3:00 AM, 9:00 AM, 3:00 PM & 9:00 PM PHT"
            ),
            url=RUNESMITH_URL,
            color=3447003,
            ping_text=""
        )

if __name__ == "__main__":
    main()
