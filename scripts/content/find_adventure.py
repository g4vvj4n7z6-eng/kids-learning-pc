"""List Flathub adventure/RPG/platform games that are child-safe by their OARS rating and not yet installed.

Run on the computer: python3 find_adventure.py
"""
from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET

APPSTREAM = "/var/lib/flatpak/appstream/flathub/x86_64/active/appstream.xml"
WANTED = {"AdventureGame", "RolePlaying", "ActionGame"}
# OARS attributes that must be none (or mild where listed)
MAX_LEVEL = {
    "violence-realistic": "none", "violence-bloodshed": "none", "violence-sexual": "none",
    "violence-desecration": "none", "violence-slavery": "none", "violence-worship": "none",
    "drugs-narcotics": "none", "drugs-alcohol": "mild", "drugs-tobacco": "none",
    "sex-nudity": "none", "sex-themes": "none", "sex-homosexuality": "mild", "sex-prostitution": "none",
    "sex-adultery": "none", "sex-appearance": "none", "language-profanity": "mild",
    "language-humor": "moderate", "language-discrimination": "none", "social-chat": "none",
    "social-info": "none", "social-audio": "none", "social-location": "none", "social-contacts": "none",
    "money-purchasing": "none", "money-gambling": "none", "violence-cartoon": "moderate",
    "violence-fantasy": "moderate",
}
ORDER = ["none", "mild", "moderate", "intense"]


def installed() -> set[str]:
    out = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True, text=True).stdout
    return set(out.split())


def main() -> None:
    have = installed()
    for comp in ET.parse(APPSTREAM).getroot():
        cats = {c.text for c in comp.iter("category")}
        if not cats & WANTED:
            continue
        app = comp.findtext("id", "").removesuffix(".desktop")
        if app in have:
            continue
        rating = comp.find("content_rating")
        if rating is None:
            continue
        levels = {a.get("id"): a.text for a in rating.iter("content_attribute")}
        if any(ORDER.index(levels.get(k, "none")) > ORDER.index(v) for k, v in MAX_LEVEL.items()):
            continue
        license_ = comp.findtext("project_license", "")
        if "LicenseRef-proprietary" in license_ and "AdventureGame" not in cats:
            continue
        name = comp.findtext("name", "")
        summary = comp.findtext("summary", "")
        print(f"{app}\t{name}\t{','.join(sorted(cats & WANTED))}\t{license_[:30]}\t{summary[:80]}")


if __name__ == "__main__":
    main()
