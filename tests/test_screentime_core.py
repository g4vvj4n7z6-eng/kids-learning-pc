"""Tests for the Screen Time rules."""
import datetime as dt
import pathlib

import pytest

from screentime_core import (FIREFOX, NEW_TAB, Store, app_names, classify, format_duration, is_active,
                             launcher_keys, sound_counts, week_start)


@pytest.mark.parametrize(("idle", "sound", "saver", "expected"), [
    (3, False, False, True),
    (119, False, False, True),
    (120, False, False, False),
    (600, True, False, True),      # watching a lesson video without touching anything
    (5, False, True, False),       # screensaver on
    (600, True, True, False),
])
def test_is_active(idle, sound, saver, expected):
    assert is_active(idle, sound, saver) is expected


NAMES = {"kbruch": "Fractions", "gcompris-qt": "Learning Games", "org.kde.gcompris": "Learning Games",
         "nemo-desktop": "Nemo"}


@pytest.mark.parametrize(("process", "expected"), [
    ("firefox", True), ("firefox-bin", True), ("celluloid", True), ("zoom", True),
    ("pingus", False), ("supertuxkart", False), ("", False),
])
def test_only_videos_and_calls_count_without_input(process, expected):
    assert sound_counts(process) is expected


@pytest.mark.parametrize(("wm_class", "title", "process", "expected"), [
    (("kbruch", "kbruch"), "KBruch", "kbruch", ("Fractions", "")),
    (("gcompris-qt", "GCompris"), "GCompris", "gcompris-qt", ("Learning Games", "")),
    (("Navigator", "firefox"), "India Quiz — Mozilla Firefox", "firefox", ("India Quiz", "")),
    (("Navigator", "firefox"), "SSC Balbharati Lessons — Mozilla Firefox", "firefox", ("School Lessons", "")),
    (("Navigator", "firefox"), "Starfall Education - Mozilla Firefox", "firefox", (FIREFOX, "Starfall Education")),
    (("Navigator", "firefox"), "Mozilla Firefox", "firefox", (FIREFOX, NEW_TAB)),
    (("supertuxkart", "supertuxkart"), "SuperTuxKart", "supertuxkart", ("Supertuxkart", "")),
    (("nemo-desktop", "Nemo-desktop"), "Desktop", "nemo-desktop", ("Desktop", "")),
    ((), "", "", ("Desktop", "")),   # nothing in focus
])
def test_classify(wm_class, title, process, expected):
    assert classify(wm_class, title, process, NAMES) == expected


def test_launcher_keys_for_flatpak_and_plain_apps():
    flatpak = "/usr/bin/flatpak run --branch=stable --arch=x86_64 --command=gcompris-qt org.kde.gcompris"
    assert set(launcher_keys(flatpak, "")) == {"org.kde.gcompris", "gcompris", "gcompris-qt"}
    assert launcher_keys("kbruch -qwindowtitle %c", "") == ["kbruch"]
    assert launcher_keys("/usr/games/katomic", "KAtomic") == ["katomic", "katomic"]


def test_app_names_prefers_earlier_folders(tmp_path: pathlib.Path):
    desktop, system = tmp_path / "desk", tmp_path / "sys"
    desktop.mkdir()
    system.mkdir()
    (desktop / "f.desktop").write_text("[Desktop Entry]\nName=Fractions\nExec=kbruch %u\n", encoding="utf-8")
    (system / "k.desktop").write_text("[Desktop Entry]\nName=KBruch\nExec=kbruch\n", encoding="utf-8")
    (system / "ff.desktop").write_text("[Desktop Entry]\nName=Firefox Web Browser\nExec=firefox %u\n",
                                       encoding="utf-8")
    (system / "bad.desktop").write_text("not a launcher", encoding="utf-8")
    names = app_names([desktop, system])
    assert names["kbruch"] == "Fractions"
    assert "firefox" not in names


def test_week_starts_on_monday():
    assert week_start(dt.date(2026, 12, 4)) == dt.date(2026, 11, 30)   # Friday -> Monday
    assert week_start(dt.date(2026, 11, 30)) == dt.date(2026, 11, 30)
    assert week_start(dt.date(2026, 12, 6)) == dt.date(2026, 11, 30)    # Sunday is still the same week


@pytest.mark.parametrize(("seconds", "text"), [(0, "0 min"), (59, "0 min"), (61, "1 min"), (3600, "1 h 00 min"),
                                               (3 * 3600 + 5 * 60 + 30, "3 h 05 min")])
def test_format_duration(seconds, text):
    assert format_duration(seconds) == text


def test_store_adds_up_and_totals_by_range(tmp_path: pathlib.Path):
    store = Store(tmp_path / "usage.db")
    monday, tuesday = dt.date(2026, 11, 30), dt.date(2026, 12, 1)
    store.add(monday, "Fractions", "", 5)
    store.add(monday, "Fractions", "", 5)
    store.add(tuesday, FIREFOX, "Starfall", 30)
    assert store.total(monday, monday) == 10
    assert store.total(monday, tuesday) == 40
    assert ("2026-11-30", "Fractions", "", 10.0) in store.rows(monday, tuesday)
