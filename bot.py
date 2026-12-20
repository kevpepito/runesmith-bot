import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
RUNESMITH_URL = "https://www.theforge.gg/runesmith"
EVENTS_URL = "https://theforge.gg"

RUNESMITH_PING = "<@&1584085263892873277>"
COMETSTAR_PING = "<@&1584085649362002011>"
GUILDBOSS_PING = "<@&1584087374072385566>"
SANTA_PING = "<@&1584103008201871421>"  # Paste your new server's santa/christmas Role ID here

IS_MANUAL_TEST = False
PHT = ZoneInfo("Asia/Manila")

# Guaranteed Comet Star hours in PHT (3 AM, 9 AM, 3 PM, 9 PM PHT)
COMET_STAR_HOURS_PHT = {3, 9, 15, 21}

# Manual 6-hour Guild Boss cycle starting at 8:00 AM PHT (8 AM, 2 PM, 8 PM, 2 AM PHT)
GUILD_BOSS_HOURS_PHT = {8, 14, 20, 2}

# Santa's Gift Drop hours in PHT (2:35 AM, 6:35 AM, 10:35 AM, 2:35 PM, 6:35 PM, 10:35 PM PHT)
SANTA_HOURS_PHT = {2, 6, 10, 14, 18, 22}

def send_discord_alert(title, description, url=None, color=15844367, ping_text=""):
    embed = {
        "title": title,
        "description": description,
        "color": color
    }
    if url:
        embed["url"] = url

    payload = {
        "content": ping_text,
        "embeds": [embed]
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
        if secs_left is None or secs_left > 600:
            send_discord_alert(
                "⚒️ Wandering Runesmith is HERE!",
                f"**Status:** {status_line}\n**Upcoming (PHT):** {schedule_line}\nHe stays near the forge for **15 minutes**!",
                url=RUNESMITH_URL,
                color=5763719,
                ping_text=RUNESMITH_PING
            )
        elif 0 < secs_left <= 300:
            send_discord_alert(
                "⚠️ Wandering Runesmith Leaving in ~5 Minutes!",
                f"**Status:** {status_line}\n**Upcoming (PHT):** {schedule_line}\nFinish your rune rerolls now before he leaves!",
                url=RUNESMITH_URL,
                color=15158332,
                ping_text=RUNESMITH_PING
            )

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

    if 55 <= minute <= 59 and next_hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "☄️ Comet Star Starting in ~5 Minutes!",
            f"**Starts at:** {next_hour % 12 or 12}:00 {'AM' if next_hour < 12 else 'PM'} PHT (Lasts 30 mins)\n**Buffs:** +1 Ore/Rock, x1.5 Move Speed, Shiny Veins & **Star Dust** drops!",
            url=EVENTS_URL,
            color=10181046,
            ping_text=COMETSTAR_PING
        )
    elif 0 <= minute <= 4 and now_pht.hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "☄️ Comet Star is LIVE NOW!",
            "Guaranteed **Comet Star** is active for **30 minutes**! Mine shiny veins and low-tier rocks on early islands for **Star Dust**!",
            url=EVENTS_URL,
            color=5763719,
            ping_text=COMETSTAR_PING
        )
    elif 25 <= minute <= 29 and now_pht.hour in COMET_STAR_HOURS_PHT:
        send_discord_alert(
            "⚠️ Comet Star Ending in ~5 Minutes!",
            f"**Ends at:** {now_pht.hour % 12 or 12}:30 {'AM' if now_pht.hour < 12 else 'PM'} PHT\nFinish breaking shiny veins for **Star Dust** before the event ends!",
            url=EVENTS_URL,
            color=15158332,
            ping_text=COMETSTAR_PING
        )

def check_guild_boss():
    now_pht = datetime.now(PHT)
    minute = now_pht.minute
    next_hour = (now_pht.hour + 1) % 24

    if 55 <= minute <= 59 and next_hour in GUILD_BOSS_HOURS_PHT:
        send_discord_alert(
            "👹 Guild Boss Respawning in ~5 Minutes!",
            f"The Guild Boss respawns at **{next_hour % 12 or 12}:00 {'AM' if next_hour < 12 else 'PM'} PHT**!\nGroup up with the guild and get your gear ready!",
            url=None,
            color=15844367,
            ping_text=GUILDBOSS_PING
        )
    elif 0 <= minute <= 4 and now_pht.hour in GUILD_BOSS_HOURS_PHT:
        send_discord_alert(
            "👹 Guild Boss HAS RESPAWNED!",
            f"The **{now_pht.strftime('%I:00 %p')} PHT** 6-hour Guild Boss reset is live! Head into the Guild Dungeon now!",
            url=None,
            color=15158332,
            ping_text=GUILDBOSS_PING
        )

def check_santa_event():
    now_pht = datetime.now(PHT)
    minute = now_pht.minute
    hour_12 = now_pht.hour % 12 or 12
    am_pm = "AM" if now_pht.hour < 12 else "PM"

    if 30 <= minute <= 34 and now_pht.hour in SANTA_HOURS_PHT:
        send_discord_alert(
            "🎅 Santa's Gift Drop in ~5 Minutes!",
            f"**Starts at:** {hour_12}:35 {am_pm} PHT (Lasts 15 mins)\nGet ready on **Islands 2–4** to collect presents for **Snow Stars**!",
            url=EVENTS_URL,
            color=15158332,
            ping_text=SANTA_PING
        )
    elif 35 <= minute <= 39 and now_pht.hour in SANTA_HOURS_PHT:
        send_discord_alert(
            "🎅 Santa's Gift Drop is LIVE NOW!",
            f"Santa is flying over **Islands 2–4** dropping presents (**3, 5, or 10 Snow Stars**), then lands by the Christmas tree for **10 minutes** to upgrade gear quality!",
            url=EVENTS_URL,
            color=5763719,
            ping_text=SANTA_PING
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
    check_guild_boss()
    check_santa_event()

    if IS_MANUAL_TEST:
        now_str = datetime.now(PHT).strftime("%I:%M %p PHT")
        send_discord_alert(
            "✅ Runesmith, Comet Star, Guild Boss & Santa Check Passed!",
            (
                f"**Time Checked:** {now_str}\n"
                f"**Runesmith:** {rs_status or 'Waiting for timer'}\n"
                f"**Upcoming (PHT):** {rs_schedule or 'N/A'}\n"
                f"**Guild Boss:** 8:00 AM, 2:00 PM, 8:00 PM & 2:00 AM PHT\n"
                f"**Comet Star:** 3:00 AM, 9:00 AM, 3:00 PM & 9:00 PM PHT\n"
                f"**Santa Event:** 2:35, 6:35 & 10:35 AM/PM PHT"
            ),
            url=RUNESMITH_URL,
            color=3447003,
            ping_text=""
        )

if __name__ == "__main__":
    main()
