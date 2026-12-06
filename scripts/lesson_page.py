"""Build an offline lesson page for downloaded DIKSHA videos.

Reads catalogue.json (written by diksha_dl.py) and writes index.html next to
it. The page works from file:// with no network access.

Usage: lesson_page.py FOLDER TITLE
"""
from __future__ import annotations

import html
import json
import os
import sys

if len(sys.argv) < 3:
    raise SystemExit("usage: lesson_page.py FOLDER TITLE")
BASE_DIR = sys.argv[1]
CATALOGUE = os.path.join(BASE_DIR, "catalogue.json")
PAGE = os.path.join(BASE_DIR, "index.html")
PAGE_TITLE = sys.argv[2]
SUBJECT_ORDER = ("Mathematics", "Science", "English", "Marathi", "Hindi", "History and Civics", "Geography",
                 "Activities and Experiments")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  :root {{ --bg:#0f172a; --panel:#1e293b; --line:#334155; --text:#e2e8f0; --muted:#94a3b8; --accent:#7a8cff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Inter,system-ui,sans-serif; background:var(--bg); color:var(--text); }}
  header {{ padding:22px 32px 8px; }}
  h1 {{ margin:0; font-size:28px; }}
  header p {{ margin:6px 0 0; color:var(--muted); font-size:15px; }}
  .layout {{ display:grid; grid-template-columns:minmax(0,1.5fr) minmax(320px,1fr); gap:24px; padding:16px 32px 32px; align-items:start; }}
  .player {{ position:sticky; top:16px; background:var(--panel); border:1px solid var(--line); border-radius:18px; padding:16px; }}
  video {{ width:100%; aspect-ratio:16/9; background:#000; border-radius:12px; }}
  .now {{ margin:12px 4px 4px; font-size:18px; font-weight:600; min-height:1.4em; }}
  .controls {{ display:flex; gap:10px; margin-top:10px; }}
  button {{ font:inherit; color:var(--text); background:#0b1220; border:1px solid var(--line); border-radius:10px; padding:9px 14px; cursor:pointer; }}
  button:hover, button:focus-visible {{ border-color:var(--accent); outline:none; }}
  .tabs {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }}
  .tabs button[aria-selected="true"] {{ background:var(--accent); border-color:var(--accent); color:#0b1220; font-weight:600; }}
  .lessons {{ display:grid; gap:8px; max-height:calc(100vh - 190px); overflow:auto; padding-right:6px; }}
  .lesson {{ text-align:left; width:100%; display:flex; gap:12px; align-items:baseline; }}
  .lesson .num {{ color:var(--muted); font-variant-numeric:tabular-nums; min-width:2.2em; }}
  .lesson[aria-current="true"] {{ border-color:var(--accent); background:#172036; }}
  @media (max-width:1000px) {{ .layout {{ grid-template-columns:1fr; }} .player {{ position:static; }} }}
</style>
</head>
<body>
<header>
  <h1>{title}</h1>
  <p>{count} lessons saved on this computer. They play without internet.</p>
</header>
<div class="layout">
  <section class="player" aria-label="Video player">
    <video id="video" controls preload="metadata"></video>
    <div class="now" id="now">Pick a lesson from the list</div>
    <div class="controls">
      <button id="prev" type="button">Previous lesson</button>
      <button id="next" type="button">Next lesson</button>
    </div>
  </section>
  <section aria-label="Lessons">
    <div class="tabs" id="tabs" role="tablist"></div>
    <div class="lessons" id="lessons"></div>
  </section>
</div>
<script>
const LESSONS = {lessons_json};
const SUBJECTS = {subjects_json};
const video = document.getElementById('video');
const now = document.getElementById('now');
const tabs = document.getElementById('tabs');
const list = document.getElementById('lessons');
let subject = SUBJECTS[0];
let current = -1;

function inSubject() {{ return LESSONS.filter(l => l.subject === subject); }}

function renderTabs() {{
  tabs.replaceChildren(...SUBJECTS.map(name => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.role = 'tab';
    b.textContent = name + ' (' + LESSONS.filter(l => l.subject === name).length + ')';
    b.setAttribute('aria-selected', String(name === subject));
    b.addEventListener('click', () => {{ subject = name; current = -1; renderTabs(); renderList(); }});
    return b;
  }}));
}}

function renderList() {{
  list.replaceChildren(...inSubject().map((lesson, index) => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'lesson';
    b.setAttribute('aria-current', String(index === current));
    const num = document.createElement('span');
    num.className = 'num';
    num.textContent = String(index + 1);
    const name = document.createElement('span');
    name.textContent = lesson.title;
    b.append(num, name);
    b.addEventListener('click', () => play(index));
    return b;
  }}));
}}

function play(index) {{
  const lessons = inSubject();
  if (index < 0 || index >= lessons.length) return;
  current = index;
  const lesson = lessons[index];
  video.src = lesson.file.split('/').map(encodeURIComponent).join('/');
  now.textContent = lesson.title;
  video.play().catch(() => {{ now.textContent = lesson.title + ' (press play)'; }});
  renderList();
}}

document.getElementById('prev').addEventListener('click', () => play(current - 1));
document.getElementById('next').addEventListener('click', () => play(current + 1));
video.addEventListener('ended', () => play(current + 1));
video.addEventListener('error', () => {{ now.textContent = 'This lesson could not be played.'; }});
renderTabs();
renderList();
</script>
</body>
</html>
"""


def load_lessons() -> list[dict]:
    with open(CATALOGUE, encoding="utf-8") as handle:
        entries = json.load(handle)
    unique: dict[str, dict] = {}
    for entry in entries:
        path = os.path.join(BASE_DIR, entry["file"])
        if os.path.exists(path):
            unique.setdefault(entry["file"], entry)
    return sorted(unique.values(), key=lambda e: (e["subject"], e["title"].lower()))


def ordered_subjects(lessons: list[dict]) -> list[str]:
    present = {lesson["subject"] for lesson in lessons}
    known = [name for name in SUBJECT_ORDER if name in present]
    return known + sorted(present - set(known))


def main() -> None:
    lessons = load_lessons()
    payload = [
        {"subject": lesson["subject"], "title": lesson["title"], "file": lesson["file"]}
        for lesson in lessons
    ]
    page = TEMPLATE.format(
        title=html.escape(PAGE_TITLE),
        count=len(payload),
        lessons_json=json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"),
        subjects_json=json.dumps(ordered_subjects(lessons)),
    )
    with open(PAGE, "w", encoding="utf-8") as handle:
        handle.write(page)
    print(f"{len(payload)} lessons -> {PAGE}")


if __name__ == "__main__":
    main()
