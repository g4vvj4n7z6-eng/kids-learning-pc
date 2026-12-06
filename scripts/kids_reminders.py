#!/usr/bin/python3
"""Gentle break and bedtime reminders for the kids' PC. Advisory only: it speaks and shows a message,
it never closes, locks or blocks anything.

Runs in the children's desktop session (autostart). Settings: /etc/kids-pc/reminders.json
  break_after_minutes   continuous use before a "take a break" reminder (input within idle_reset_minutes)
  idle_reset_minutes    this long with no keyboard/mouse counts as a break
  bedtime               "HH:MM"; a warning bedtime_warning_minutes before, one at bedtime, then
                        one every after_bedtime_every_minutes while someone is still using it.
                        "" (empty) = no bedtime reminders at all
  quiet                 true = show the message without speaking
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import time
from pathlib import Path

from Xlib import display
from Xlib.ext import screensaver

SETTINGS = Path(os.environ.get("KIDS_REMINDERS_SETTINGS", "/etc/kids-pc/reminders.json"))
DEFAULTS = {
    "break_after_minutes": 45, "idle_reset_minutes": 5,
    "bedtime": "20:30", "bedtime_warning_minutes": 15, "after_bedtime_every_minutes": 30,
    "quiet": False,
    "break_message": "Time for a short break! Stand up, stretch, and look out of the window.",
    "warning_message": "Bedtime in {minutes} minutes. Finish your game and save your work.",
    "bedtime_message": "It is bedtime. Time to switch off the computer. Good night!",
    "late_message": "It is past bedtime. Please switch off the computer.",
}
TICK = int(os.environ.get("KIDS_REMINDERS_TICK", "30"))  # seconds between checks (tests use less)


def settings() -> dict:
    try:
        return {**DEFAULTS, **json.loads(SETTINGS.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return DEFAULTS


def idle_seconds(screen: display.Display) -> float:
    return screen.screen().root.screensaver_query_info().idle / 1000


def remind(text: str, quiet: bool) -> None:
    if not quiet:
        subprocess.Popen(["kids-speak", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    subprocess.Popen(["zenity", "--info", "--no-wrap", "--title=Reminder", "--timeout=30",
                      f"--text=<span size='xx-large'>{text}</span>"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def bedtime_today(clock: str, now: dt.datetime) -> dt.datetime:
    hours, minutes = (int(part) for part in clock.split(":"))
    return now.replace(hour=hours, minute=minutes, second=0, microsecond=0)


def main() -> None:
    screen = display.Display()
    streak = 0.0
    said: dict[str, str] = {}  # which bedtime message was given on which day
    last_late = 0.0
    while True:
        cfg = settings()
        now = dt.datetime.now()
        active = idle_seconds(screen) < cfg["idle_reset_minutes"] * 60
        streak = streak + TICK if active else 0.0
        if streak >= cfg["break_after_minutes"] * 60:
            remind(cfg["break_message"], cfg["quiet"])
            streak = 0.0
        if not cfg["bedtime"]:  # "" = no bedtime reminders, break reminders only
            time.sleep(TICK)
            continue
        bed = bedtime_today(cfg["bedtime"], now)
        warn_at = bed - dt.timedelta(minutes=cfg["bedtime_warning_minutes"])
        today = now.date().isoformat()
        if active and warn_at <= now < bed and said.get("warning") != today:
            remind(cfg["warning_message"].format(minutes=cfg["bedtime_warning_minutes"]), cfg["quiet"])
            said["warning"] = today
        elif active and bed <= now < bed + dt.timedelta(minutes=5) and said.get("bedtime") != today:
            remind(cfg["bedtime_message"], cfg["quiet"])
            said["bedtime"] = today
            last_late = time.time()
        elif (active and now >= bed + dt.timedelta(minutes=5) and now.hour >= bed.hour
              and time.time() - last_late >= cfg["after_bedtime_every_minutes"] * 60):
            remind(cfg["late_message"], cfg["quiet"])
            last_late = time.time()
        time.sleep(TICK)


if __name__ == "__main__":
    main()
