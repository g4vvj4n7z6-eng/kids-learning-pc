"""Screen Time: the rules, kept free of X11 and GTK so they can be tested anywhere.

Time counts only while someone is using the computer: a key or mouse touch in the last IDLE_LIMIT seconds,
or the app on screen playing sound (a lesson video needs no clicking). Weeks run Monday to Sunday.
"""
from __future__ import annotations

import configparser
import datetime as dt
import pathlib
import re
import sqlite3

IDLE_LIMIT = 120          # seconds without keyboard or mouse before the clock stops
TICK = 5                  # seconds between samples
MAX_STEP = 2 * TICK       # a longer gap (sleep, freeze) is never counted
DB_PATH = pathlib.Path.home() / ".local/share/screentime/usage.db"
FIREFOX = "Firefox"
NEW_TAB = "New tab"
# Our own offline pages, named as they are on the desktop.
KNOWN_PAGES = {
    "India Quiz": "India Quiz",
    "SSC Balbharati Lessons": "School Lessons",
    "Study Guide — How to Watch & Study": "How to Study",
}
FIREFOX_SUFFIX = re.compile(r"\s+[—-]\s+Mozilla Firefox$")
DESKTOP = "Desktop"
DESKTOP_CLASSES = {"nemo-desktop", "desktop_window"}
# Sound keeps the clock running without input only for watching and calls. Games also play music while
# left open, so they need real keyboard or mouse use.
SOUND_PROCESSES = {"firefox", "firefox-bin", "celluloid", "totem", "vlc", "mpv", "zoom", "zoom.real"}


def sound_counts(process: str) -> bool:
    return process in SOUND_PROCESSES


def is_active(idle_seconds: float, focused_playing_sound: bool, screensaver_on: bool) -> bool:
    if screensaver_on:
        return False
    return idle_seconds < IDLE_LIMIT or focused_playing_sound


def classify(wm_class: tuple[str, ...], title: str, process: str, names: dict[str, str]) -> tuple[str, str]:
    """(app, detail) for the focused window. detail is the page title for Firefox, else ""."""
    keys = [k.lower() for k in (*wm_class, process) if k]
    if not keys or any(k in DESKTOP_CLASSES for k in keys):
        return DESKTOP, ""
    if any(k in ("firefox", "navigator", "firefox-esr") for k in keys):
        page = FIREFOX_SUFFIX.sub("", title).strip()
        if page == "Mozilla Firefox" or not page:
            return FIREFOX, NEW_TAB
        if page in KNOWN_PAGES:
            return KNOWN_PAGES[page], ""
        return FIREFOX, page
    for key in keys:
        if key in names:
            return names[key], ""
    label = wm_class[-1] if wm_class and wm_class[-1] else (process or "Unknown")
    return label[:1].upper() + label[1:], ""


def launcher_keys(exec_line: str, wm_class: str) -> list[str]:
    """The names a launcher's windows or processes can go by."""
    parts = exec_line.split()
    keys = [wm_class] if wm_class else []
    if len(parts) >= 3 and pathlib.PurePath(parts[0]).name == "flatpak" and parts[1] == "run":
        app_id = next((p for p in parts[2:] if not p.startswith("-")), "")
        command = next((p.split("=", 1)[1] for p in parts if p.startswith("--command=")), "")
        keys += [app_id, app_id.rsplit(".", 1)[-1], pathlib.PurePath(command).name if command else ""]
    elif parts:
        keys.append(pathlib.PurePath(parts[0]).name)
    return [k.lower() for k in keys if k]


def app_names(launcher_dirs: list[pathlib.Path]) -> dict[str, str]:
    """Window/process name -> friendly name. Earlier folders win, so the desktop's names come first."""
    names: dict[str, str] = {}
    for folder in launcher_dirs:
        for path in sorted(folder.glob("*.desktop")):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.optionxform = str
            try:
                parser.read(path, encoding="utf-8")
                entry = parser["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if "Name" not in entry or "Exec" not in entry:
                continue
            for key in launcher_keys(entry["Exec"], entry.get("StartupWMClass", "")):
                names.setdefault(key, entry["Name"])
    names.pop("firefox", None)  # Firefox is split by page instead
    return names


def week_start(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def format_duration(seconds: float) -> str:
    minutes = int(seconds // 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


class Store:
    def __init__(self, path: pathlib.Path = DB_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT, app TEXT, detail TEXT, seconds REAL, "
                        "PRIMARY KEY (day, app, detail))")

    def add(self, day: dt.date, app: str, detail: str, seconds: float) -> None:
        with self.db:
            self.db.execute("INSERT INTO usage VALUES (?, ?, ?, ?) ON CONFLICT (day, app, detail) "
                            "DO UPDATE SET seconds = seconds + excluded.seconds",
                            (day.isoformat(), app, detail, seconds))

    def total(self, first: dt.date, last: dt.date) -> float:
        row = self.db.execute("SELECT COALESCE(SUM(seconds), 0) FROM usage WHERE day BETWEEN ? AND ?",
                              (first.isoformat(), last.isoformat())).fetchone()
        return float(row[0])

    def rows(self, first: dt.date, last: dt.date) -> list[tuple[str, str, str, float]]:
        return self.db.execute("SELECT day, app, detail, seconds FROM usage WHERE day BETWEEN ? AND ? "
                               "ORDER BY day", (first.isoformat(), last.isoformat())).fetchall()
