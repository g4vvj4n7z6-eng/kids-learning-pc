"""Download DIKSHA's openly licensed state-board lesson videos (any state, any medium) onto the computer.

Reads the public DIKSHA search API, keeps only items whose licence is Creative Commons (never the
"Standard YouTube License" ones), and saves them by class and subject on the media disk. Files DIKSHA
hosts itself are fetched with curl; YouTube-hosted ones with yt-dlp, as H.264 at 720p or less so the
Haswell GPU can decode them.

Usage: DIKSHA_STATE=Karnataka DIKSHA_MEDIUM=English diksha_dl.py "Class 1" "Class 2" ...
DIKSHA_STATE is the state name as DIKSHA shows it in "State (<name>)"; find yours in the board filter on
diksha.gov.in. DIKSHA_MEDIUM is the medium of instruction (English, Hindi, Marathi, Tamil, ...).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request

API_URL = "https://diksha.gov.in/api/content/v1/search"
LESSONS = "/media/Media/Lessons"
STATE = os.environ.get("DIKSHA_STATE", "")
MEDIUM = os.environ.get("DIKSHA_MEDIUM", "English")
YT_DLP = os.path.expanduser("~/.local/bin/yt-dlp")
DIRECT_VIDEO_MIME = "video/mp4"
YOUTUBE_MIME = "video/x-youtube"
VIDEO_SUFFIX = ".mp4"
MIN_VALID_BYTES = 100_000
PAGE = 100
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:161.0) Gecko/20100101 Firefox/161.0"
YOUTUBE_FORMAT = ("bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/b[height<=720][vcodec^=avc1]/"
                  "bv*[height<=720]+ba/b[height<=720]")

SUBJECT_NAMES = {
    "History And Civics": "History and Civics",
    "History and civics": "History and Civics",
    "Co-Curricular": "Activities and Experiments",
}


def folder_for(grade: str) -> str:
    """One folder per class, named like the menu entries expect."""
    number = grade.split()[-1]
    return os.path.join(LESSONS, f"Std {number} - {STATE} (DIKSHA)")


def fetch(grade: str, mime: str) -> list[dict]:
    items: list[dict] = []
    while True:
        query = {"request": {
            "filters": {"board": [f"State ({STATE})"], "medium": [MEDIUM], "gradeLevel": [grade],
                        "status": ["Live"], "mimeType": [mime]},
            "limit": PAGE, "offset": len(items),
            "fields": ["name", "subject", "license", "size", "artifactUrl", "identifier"],
        }}
        request = urllib.request.Request(API_URL, data=json.dumps(query).encode(),
                                         headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.load(response)["result"]
        page = result.get("content", [])
        items += page
        if not page or len(items) >= result.get("count", 0):
            return items


def openly_licensed(item: dict) -> bool:
    return str(item.get("license", "")).startswith("CC ")


def subject_of(item: dict) -> str:
    raw = item.get("subject")
    name = (raw[0] if isinstance(raw, list) and raw else raw) or "Other"
    return SUBJECT_NAMES.get(name, name)


def safe_name(title: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', " ", title)
    return re.sub(r"\s+", " ", cleaned).strip()[:110]


def download_direct(url: str, destination: str) -> bool:
    partial = destination + ".part"
    result = subprocess.run(["curl", "-sS", "-L", "--retry", "3", "--max-time", "1800", "-o", partial, url])
    if result.returncode != 0 or not os.path.exists(partial) or os.path.getsize(partial) < MIN_VALID_BYTES:
        return False
    os.replace(partial, destination)
    return True


def download_youtube(url: str, destination: str) -> bool:
    stem = destination[: -len(VIDEO_SUFFIX)]
    # DIKSHA says CC; also require YouTube's own licence field to say Creative Commons.
    result = subprocess.run([YT_DLP, "-q", "--no-warnings", "--no-playlist", "-f", YOUTUBE_FORMAT,
                             "--match-filter", "license*=Creative Commons",
                             "--merge-output-format", "mp4", "--retries", "3", "-o", stem + ".%(ext)s", url],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  yt-dlp: {result.stderr.strip()[-200:]}", flush=True)
    return os.path.exists(destination) and os.path.getsize(destination) >= MIN_VALID_BYTES


def download_grade(grade: str) -> None:
    base = folder_for(grade)
    catalogue_path = os.path.join(base, "catalogue.json")
    catalogue = json.load(open(catalogue_path, encoding="utf-8")) if os.path.exists(catalogue_path) else []
    known = {entry["file"] for entry in catalogue}
    items = [i for mime in (DIRECT_VIDEO_MIME, YOUTUBE_MIME) for i in fetch(grade, mime)
             if i.get("artifactUrl") and openly_licensed(i)]
    print(f"{grade}: {len(items)} openly licensed videos", flush=True)
    succeeded = failed = 0
    for item in items:
        folder = os.path.join(base, subject_of(item))
        os.makedirs(folder, exist_ok=True)
        destination = os.path.join(folder, safe_name(item["name"]) + VIDEO_SUFFIX)
        relative = os.path.relpath(destination, base)
        is_youtube = "youtu" in item["artifactUrl"]
        present = os.path.exists(destination) and os.path.getsize(destination) >= MIN_VALID_BYTES
        if present or (download_youtube if is_youtube else download_direct)(item["artifactUrl"], destination):
            succeeded += 1
            if relative not in known:
                known.add(relative)
                catalogue.append({"subject": subject_of(item), "title": safe_name(item["name"]), "file": relative,
                                  "license": item.get("license"), "source_id": item.get("identifier"),
                                  "source": item["artifactUrl"] if is_youtube else "DIKSHA"})
        else:
            failed += 1
            print(f"  FAILED {item['name']}", flush=True)
        with open(catalogue_path, "w", encoding="utf-8") as handle:
            json.dump(catalogue, handle, ensure_ascii=False, indent=1)
    print(f"{grade}: done ok={succeeded} fail={failed}", flush=True)


def main() -> None:
    if not STATE or len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for grade in sys.argv[1:]:
        download_grade(grade)


if __name__ == "__main__":
    main()
