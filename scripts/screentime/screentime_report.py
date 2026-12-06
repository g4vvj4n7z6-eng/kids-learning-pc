"""Screen Time report: writes an offline page with today, this week and last week, and opens it in Firefox."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys
from collections import defaultdict

from screentime_core import FIREFOX, Store, week_start

PAGE = pathlib.Path.home() / ".local/share/screentime/report.html"
TOP_PAGES = 12
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def summarise(rows: list[tuple[str, str, str, float]]) -> list[dict]:
    """Apps by time, most used first; Firefox carries its pages."""
    apps: dict[str, float] = defaultdict(float)
    pages: dict[str, float] = defaultdict(float)
    for _day, app, detail, seconds in rows:
        apps[app] += seconds
        if app == FIREFOX and detail:
            pages[detail] += seconds
    ordered = sorted(apps.items(), key=lambda item: -item[1])
    top_pages = [{"name": p, "seconds": s} for p, s in sorted(pages.items(), key=lambda i: -i[1])[:TOP_PAGES]]
    return [{"name": a, "seconds": s, "pages": top_pages if a == FIREFOX else []} for a, s in ordered]


def period(store: Store, first: dt.date, last: dt.date, label: str, with_days: bool) -> dict:
    rows = store.rows(first, last)
    days = []
    if with_days:
        per_day: dict[str, float] = defaultdict(float)
        for day, _app, _detail, seconds in rows:
            per_day[day] += seconds
        days = [{"name": DAY_NAMES[i], "seconds": per_day[(first + dt.timedelta(days=i)).isoformat()]}
                for i in range(7)]
    return {"label": label, "range": f"{first:%d %b}" + (f" to {last:%d %b %Y}" if first != last else f" {first:%Y}"),
            "total": sum(r[3] for r in rows), "days": days, "apps": summarise(rows)}


def build(store: Store, today: dt.date) -> dict:
    monday = week_start(today)
    last_monday = monday - dt.timedelta(days=7)
    return {"today_index": today.weekday(), "periods": [
        period(store, today, today, "Today", False),
        period(store, monday, monday + dt.timedelta(days=6), "This Week", True),
        period(store, last_monday, monday - dt.timedelta(days=1), "Last Week", True),
    ]}


def page(data: dict) -> str:
    payload = json.dumps(data).replace("</", "<\\/")  # a page title can't close the script tag
    return TEMPLATE.replace("__DATA__", payload)


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Screen Time</title>
<style>
 :root { --bg:#f2f2f7; --card:#fff; --ink:#1c1c1e; --muted:#6e6e73; --bar:#0a84ff; --soft:#e5e5ea; }
 * { box-sizing:border-box; }
 body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.4 "Noto Sans","Ubuntu",sans-serif; }
 main { max-width:720px; margin:0 auto; padding:28px 20px 48px; }
 h1 { font-size:30px; margin:0 0 4px; }
 .note { color:var(--muted); font-size:14px; margin:0 0 18px; }
 .tabs { display:flex; background:var(--soft); border-radius:10px; padding:3px; margin-bottom:18px; }
 .tabs button { flex:1; border:0; background:none; padding:8px; border-radius:8px; font:inherit; cursor:pointer; }
 .tabs button.on { background:var(--card); box-shadow:0 1px 3px rgba(0,0,0,.15); font-weight:600; }
 .card { background:var(--card); border-radius:14px; padding:18px 20px; margin-bottom:16px; }
 .label { color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.04em; }
 .total { font-size:40px; font-weight:700; margin:2px 0; }
 .chart { display:flex; align-items:flex-end; gap:10px; height:150px; margin-top:14px; }
 .col { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:flex-end; height:100%; }
 .col .b { width:100%; max-width:46px; background:var(--bar); border-radius:6px 6px 2px 2px; min-height:2px; }
 .col.today .b { background:#ff9f0a; }
 .col span { font-size:12px; color:var(--muted); margin-top:6px; }
 .col em { font-style:normal; font-size:11px; color:var(--muted); margin-bottom:4px; }
 .app { display:grid; grid-template-columns:1fr auto; gap:4px 12px; padding:10px 0; border-top:1px solid var(--soft); }
 .app:first-of-type { border-top:0; }
 .app .t { color:var(--muted); }
 .app .track { grid-column:1 / span 2; height:6px; background:var(--soft); border-radius:3px; }
 .app .track i { display:block; height:100%; background:var(--bar); border-radius:3px; }
 details { grid-column:1 / span 2; color:var(--muted); font-size:14px; }
 details li { display:flex; justify-content:space-between; gap:12px; }
 .empty { color:var(--muted); }
</style></head><body><main>
<h1>Screen Time</h1>
<p class="note">Counts only while someone is using the computer: typing or using the mouse, or watching a video.
 The children share this computer, so this is their time together.</p>
<div class="tabs" id="tabs"></div>
<div class="card"><div class="label" id="range"></div><div class="total" id="total"></div>
 <div class="chart" id="chart"></div></div>
<div class="card"><div class="label">Most used</div><div id="apps"></div></div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById("data").textContent);
function fmt(s) { const m = Math.floor(s / 60), h = Math.floor(m / 60);
  return h ? h + " h " + String(m % 60).padStart(2, "0") + " min" : m + " min"; }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text; return e; }
function show(i) {
  const p = DATA.periods[i];
  [...document.querySelectorAll("#tabs button")].forEach((b, j) => b.classList.toggle("on", i === j));
  document.getElementById("range").textContent = p.label + " · " + p.range;
  document.getElementById("total").textContent = fmt(p.total);
  const chart = document.getElementById("chart"); chart.replaceChildren(); chart.style.display = p.days.length ? "" : "none";
  const top = Math.max(1, ...p.days.map(d => d.seconds));
  p.days.forEach((d, j) => { const c = el("div", "col" + (i === 1 && j === DATA.today_index ? " today" : ""));
    if (d.seconds >= 60) c.append(el("em", "", fmt(d.seconds)));
    const b = el("div", "b"); b.style.height = (d.seconds / top * 100) + "%"; c.append(b, el("span", "", d.name));
    chart.append(c); });
  const apps = document.getElementById("apps"); apps.replaceChildren();
  if (!p.apps.length) apps.append(el("p", "empty", "Nothing used yet."));
  const most = Math.max(1, ...p.apps.map(a => a.seconds));
  p.apps.forEach(a => { const row = el("div", "app"); row.append(el("div", "", a.name), el("div", "t", fmt(a.seconds)));
    const track = el("div", "track"), fill = el("i"); fill.style.width = (a.seconds / most * 100) + "%";
    track.append(fill); row.append(track);
    if (a.pages.length) { const d = el("details"); d.append(el("summary", "", "Websites and pages"));
      const ul = el("ul"); a.pages.forEach(pg => { const li = el("li"); li.append(el("span", "", pg.name),
        el("span", "", fmt(pg.seconds))); ul.append(li); }); d.append(ul); row.append(d); }
    apps.append(row); });
}
DATA.periods.forEach((p, i) => { const b = el("button", "", p.label); b.onclick = () => show(i);
  document.getElementById("tabs").append(b); });
show(1);
</script>
</body></html>
"""


def main() -> None:
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page(build(Store(), dt.date.today())), encoding="utf-8")
    if "--no-open" not in sys.argv:
        subprocess.Popen(["firefox", "--new-window", PAGE.as_uri()], start_new_session=True)


if __name__ == "__main__":
    main()
