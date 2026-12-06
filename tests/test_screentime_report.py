"""Tests for the Screen Time report data."""
import datetime as dt
import json
import pathlib
import re

from screentime_core import FIREFOX, Store
from screentime_report import build, page, summarise

FRIDAY = dt.date(2026, 12, 4)
MONDAY = dt.date(2026, 11, 30)


def test_summarise_orders_apps_and_keeps_firefox_pages():
    rows = [("d", "Fractions", "", 60.0), ("d", FIREFOX, "Starfall", 100.0), ("d", FIREFOX, "PBS Kids", 30.0),
            ("d", "Chess", "", 200.0)]
    apps = summarise(rows)
    assert [a["name"] for a in apps] == ["Chess", FIREFOX, "Fractions"]
    assert apps[1]["seconds"] == 130
    assert [p["name"] for p in apps[1]["pages"]] == ["Starfall", "PBS Kids"]
    assert apps[0]["pages"] == []


def test_build_splits_today_this_week_and_last_week(tmp_path: pathlib.Path):
    store = Store(tmp_path / "u.db")
    store.add(FRIDAY, "Chess", "", 600)
    store.add(MONDAY, "Fractions", "", 300)
    store.add(MONDAY - dt.timedelta(days=1), "Snake", "", 900)   # Sunday of last week
    today, week, last = build(store, FRIDAY)["periods"]
    assert today["total"] == 600 and [a["name"] for a in today["apps"]] == ["Chess"]
    assert week["total"] == 900
    assert [d["seconds"] for d in week["days"]] == [300, 0, 0, 0, 600, 0, 0]
    assert last["total"] == 900 and last["apps"][0]["name"] == "Snake"


def test_page_embeds_data_safely(tmp_path: pathlib.Path):
    store = Store(tmp_path / "u.db")
    store.add(FRIDAY, FIREFOX, "</script><script>alert(1)</script>", 120)
    text = page(build(store, FRIDAY))
    assert "</script><script>alert" not in text
    blob = re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S).group(1)
    data = json.loads(blob)
    assert data["periods"][0]["apps"][0]["pages"][0]["name"].startswith("</script>")
    assert text.index('id="data"') < text.index("const DATA")
