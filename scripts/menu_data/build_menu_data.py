"""Merge every game source into menu_data/games.json, the list learning_menus.py builds the menu from.

Sources (menu_data/sources/):
  legacy.json            the hand-written entries from before, already in the new categories
  gcompris.json          every GCompris activity (id, title, section, difficulty) from GCompris's ActivityInfo.qml
  phet.json              every PhET simulation in the offline library (slug, title, subjects)
  curated_flathub*.json  Flathub apps reviewed one by one (keep, category, who, name, what)
  curated_apt.json       Ubuntu packages reviewed the same way
Also writes install_flatpak.txt and install_apt.txt (what still has to be installed).

Run locally: python menu_data/build_menu_data.py
"""
from __future__ import annotations

import functools
import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
SOURCES = HERE / "sources"
PHET_BOOK = "phet_en_all"
MAX_NAME = 40
# GCompris activities whose section points to the wrong folder for these children
GCOMPRIS_FOLDER = {
    "explore_farm_animals": "chembio", "explore_world_animals": "chembio", "solar_system": "space",
    "color_mix": "art", "programmingMaze": "coding", "binary_bulb": "coding", "chronos": "little",
    "family": "words", "family_find_relative": "words", "roman_numerals": "count",
}


def load(name: str) -> list[dict]:
    path = SOURCES / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def gcompris_category(section: str, difficulty: int) -> str:
    words = set(section.split())
    if "memory" in words:
        return "memory"
    if "computer" in words or "keyboard" in words:
        if "math" in words:
            return "count"
        return "typing" if "keyboard" in words and words & {"reading", "letters", "words"} else "little"
    if "math" in words:
        if words & {"numeration", "measures", "money"}:
            return "count"
        return "arith"
    if "logic" in words or "maze" in words:
        return "little" if difficulty <= 1 else "logic"
    if "strategy" in words:
        return "board"
    if "history" in words:
        return "history"
    if "geography" in words:
        return "geo"
    if "sciences" in words:
        return "physics"
    if "vocabulary" in words:
        return "words"
    if "reading" in words:
        return "reading"
    if "puzzle" in words:
        return "shapes"
    if "music" in words:
        return "music"
    if "arts" in words:
        return "art"
    return "little" if difficulty <= 2 else "arcade"


def gcompris_who(difficulty: int) -> str:
    return "Y" if difficulty <= 2 else ("B" if difficulty <= 4 else "O")


def gcompris_rows(legacy: list[dict]) -> list[dict]:
    friendly = {row["activity"]: row for row in legacy if "activity" in row}
    rows = []
    for act in load("gcompris.json"):
        cat = GCOMPRIS_FOLDER.get(act["id"]) or gcompris_category(act["section"], act["difficulty"])
        old = friendly.get(act["id"])
        if old and old["legacy_folder"] == "memory":
            cat = "memory"
        rows.append({
            "cat": cat, "activity": act["id"],
            "name": old["name"] if old else act["title"],
            "who": old["who"] if old else ("Y" if cat == "little" else gcompris_who(act["difficulty"])),
            "what": old["what"] if old else clean(act["desc"]) or act["title"],
        })
    return rows


def phet_rows() -> list[dict]:
    rows = []
    for sim in load("phet.json"):
        subjects = set(sim["subjects"])
        if "math-and-statistics" in subjects:
            cat = "simmath"
        elif subjects & {"chemistry", "biology"}:
            cat = "simchem"
        else:
            cat = "simphys"
        rows.append({
            "cat": cat, "name": sim["title"], "who": "B" if "elementary-school" in subjects else "O",
            "what": first_sentence(sim["desc"]),
            "command": f"/usr/local/bin/library-open {PHET_BOOK} {sim['slug']}_en.html", "icon": "applications-science",
        })
    return rows


@functools.cache
def overrides() -> dict:
    path = SOURCES / "overrides.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"drop": [], "add": []}


def curated_rows(file_name: str, key: str, installed: set[str], used_apps: set[str],
                 items: list[dict] | None = None) -> list[dict]:
    """Kept items only. A Flathub app that is already on the computer (same app id via apt) uses that copy instead,
    and is skipped when the menu already has it."""
    rows, seen = [], set(overrides()["drop"])
    for item in load(file_name) if items is None else items:
        if not item.get("keep", True) or item["id"] in seen:
            continue
        seen.add(item["id"])
        name = overrides().get("rename", {}).get(item["id"], item["name"])
        row = {"cat": item["category"], "name": name, "who": item["who"], "what": item["what"]}
        desktop = item["id"] + ".desktop"
        if key == "flatpak" and desktop in installed:
            if desktop in used_apps:
                continue
            row["app"] = desktop
        else:
            row[key] = item["id"]
        rows.append(row)
    return rows


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\\n", " ")).strip()


def first_sentence(text: str) -> str:
    sentence = re.split(r"(?<=[.!?])\s", clean(text), maxsplit=1)[0]
    return sentence if len(sentence) <= 90 else sentence[:87].rstrip() + "..."


def unique_names(rows: list[dict]) -> None:
    """Menu names must differ; the second of two equal names gets a hint of where it comes from."""
    def key(text: str) -> str:  # same rule as learning_menus.slug: file names must differ too
        return "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")

    seen: set[str] = set()
    for row in rows:
        name = row["name"].strip()[:MAX_NAME].strip()
        if key(name) in seen:
            hint = "GCompris" if "activity" in row else ("PhET" if "library-open" in row.get("command", "") else "2")
            name = f"{name} ({hint})"
        seen.add(key(name))
        row["name"] = name


def main() -> None:
    legacy = load("legacy.json")
    rows = [r for r in legacy if "activity" not in r]
    rows += gcompris_rows(legacy)
    rows += phet_rows()
    # Desktop files already on the target PC, so a Flathub app that apt already provides isn't installed twice.
    # Make it on the target: ls /usr/share/applications /var/lib/flatpak/exports/share/applications | grep
    # '\.desktop$' | sort -u > installed_desktop.txt   (missing = treat nothing as installed)
    listing = SOURCES / "installed_desktop.txt"
    installed = set(listing.read_text().split()) if listing.exists() else set()
    used_apps = {r["app"] for r in rows if "app" in r}
    curated = (curated_rows("curated_flathub_part1.json", "flatpak", installed, used_apps)
               + curated_rows("curated_flathub_part2.json", "flatpak", installed, used_apps)
               + curated_rows("curated_flathub_part3.json", "flatpak", installed, used_apps)
               + curated_rows("", "flatpak", installed, used_apps, items=overrides()["add"]))
    curated = [r for r in curated if "app" not in r or r["app"] not in used_apps]
    debs = (curated_rows("curated_apt.json", "pkg", installed, used_apps)
            + curated_rows("curated_apt_part2.json", "pkg", installed, used_apps))
    flatpaks = [r for r in curated if "flatpak" in r]
    rows += curated + debs
    unique_names(rows)
    force_close = set(overrides().get("force_close", []))  # games that ignore the red dot (hang test)
    rows = [{**r, "force_close": True} if r["name"] in force_close else r for r in rows]
    rows.sort(key=lambda r: (r["cat"], r["name"].lower()))
    (HERE / "games.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    (HERE / "install_flatpak.txt").write_text("\n".join(r["flatpak"] for r in flatpaks) + "\n", encoding="utf-8")
    (HERE / "install_apt.txt").write_text("\n".join(r["pkg"] for r in debs) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["cat"]] = counts.get(row["cat"], 0) + 1
    print(len(rows), "entries:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(len(flatpaks), "flatpaks,", len(debs), "apt packages to install")


if __name__ == "__main__":
    main()
