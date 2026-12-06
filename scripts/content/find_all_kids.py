"""List every Flathub game / education / science app that is child-safe by its OARS rating and not installed.

Run on the computer: python3 find_all_kids.py > candidates.tsv
Looser than the first curation (cartoon and fantasy violence up to "moderate" is fine for a 13-year-old),
but never chat with strangers, purchases, gambling, sexual content, drugs or strong language.
Columns: app id, name, categories, licence, download MB, summary.
"""
from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET

APPSTREAM = "/var/lib/flatpak/appstream/flathub/x86_64/active/appstream.xml"
WANTED = {"Game", "Education", "Science"}
ORDER = ["none", "mild", "moderate", "intense"]
MAX_LEVEL = {
    "violence-cartoon": "moderate", "violence-fantasy": "moderate", "violence-realistic": "mild",
    "violence-bloodshed": "mild", "violence-sexual": "none", "violence-desecration": "none",
    "violence-slavery": "none", "violence-worship": "mild", "drugs-alcohol": "mild", "drugs-narcotics": "none",
    "drugs-tobacco": "mild", "sex-nudity": "none", "sex-themes": "none", "sex-homosexuality": "mild",
    "sex-prostitution": "none", "sex-adultery": "none", "sex-appearance": "mild", "language-profanity": "mild",
    "language-humor": "moderate", "language-discrimination": "none", "social-chat": "none", "social-info": "none",
    "social-audio": "none", "social-location": "none", "social-contacts": "none", "money-purchasing": "none",
    "money-gambling": "none", "money-advertising": "none",
}
# Not games for children: tools, launchers, emulators, engines that need another game's files.
SKIP_WORDS = ("emulator", "launcher", "engine", "interpreter", "mod manager", "modmanager", "server", "editor for",
              "level editor", "map editor", "requires the original", "original game data", "game files from",
              "you need to own", "steam", "proton", "wine", "controller", "benchmark", "cheat", "trainer",
              "speedrun timer", " roms", " rom ", "save editor", "companion app", "tracker for", "calculator for",
              "multiplayer", "online")


def installed() -> set[str]:
    out = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True, text=True).stdout
    return set(out.split())


def sizes() -> dict[str, str]:
    out = subprocess.run(["flatpak", "remote-ls", "flathub", "--app", "--columns=application,download-size"],
                         capture_output=True, text=True).stdout
    return dict(line.split("\t", 1) for line in out.splitlines() if "\t" in line)


def text(comp: ET.Element) -> str:
    description = comp.find("description")
    body = " ".join((p.text or "") for p in description.iter() if p.tag in ("p", "li")) if description is not None else ""
    return f"{comp.findtext('name', '')} {comp.findtext('summary', '')} {body}".lower()


def safe(comp: ET.Element) -> bool:
    rating = comp.find("content_rating")
    if rating is None:
        return False
    levels = {a.get("id"): a.text for a in rating.iter("content_attribute")}
    return all(ORDER.index(levels.get(k, "none")) <= ORDER.index(v) for k, v in MAX_LEVEL.items())


def main() -> None:
    have, size = installed(), sizes()
    for comp in ET.parse(APPSTREAM).getroot():
        if comp.get("type") not in ("desktop-application", "desktop"):
            continue
        cats = {c.text for c in comp.iter("category")}
        app = comp.findtext("id", "").removesuffix(".desktop")
        if not cats & WANTED or app in have or app not in size or not safe(comp):
            continue
        words = f" {text(comp)} "
        flags = "|".join(w for w in SKIP_WORDS if w in words)  # hints for the manual pass, not an automatic skip
        sub = ",".join(sorted(cats - {"Game", "Education", "Science", "Application"}))[:60]
        print("\t".join([app, comp.findtext("name", ""), sub, comp.findtext("project_license", "")[:20],
                         size[app], comp.findtext("summary", "")[:90], flags]))


if __name__ == "__main__":
    main()
