"""Install SuperTuxKart add-on tracks, karts and arenas offline (what its in-game Add-ons screen would fetch).

Run on the computer as `user`: python3 stk_addons.py
Only add-ons the STK team approved, not hidden, not alpha, rated 2+ of 3 (or featured), latest revision,
and made for this STK version. Files go to ~/.local/share/supertuxkart/addons/{karts,tracks}/<id>/.
The STK online server stays blocked in /etc/hosts for the children; this script fetches the files directly.
"""
from __future__ import annotations

import io
import os
import pathlib
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile

ASSETS = "https://online.supertuxkart.net/dl/xml/online_assets.xml"
ADDONS = pathlib.Path.home() / ".local/share/supertuxkart/addons"
APPROVED, ALPHA, INVISIBLE, FEATURED = 1, 2, 16, 128
# The server's name is blocked in /etc/hosts for the children; STK_IP lets only this script reach it.
STK_IP = os.environ.get("STK_IP", "")
MIN_RATING = 2.0


def fetch(url: str) -> bytes:
    command = ["curl", "-sfL", "--max-time", "300", url]
    if STK_IP:
        command[1:1] = ["--resolve", f"online.supertuxkart.net:443:{STK_IP}"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise OSError(f"curl exit {result.returncode}")
    return result.stdout


def stk_version() -> tuple[int, ...]:
    out = subprocess.run(["dpkg-query", "-W", "-f=${Version}", "supertuxkart"], capture_output=True, text=True).stdout
    return version(out.split(":")[-1])  # e.g. "1.4+dfsg-3ubuntu1" -> (1, 4)


def version(text: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", text)[:2]
    return tuple(int(x) for x in numbers)


def wanted(item: dict, stk: tuple[int, ...]) -> bool:
    status = int(item.get("status", 0))
    rating = float(item.get("rating", 0) or 0)
    if not status & APPROVED or status & (ALPHA | INVISIBLE):
        return False
    if rating < MIN_RATING and not status & FEATURED:
        return False
    low, high = version(item.get("min-include-version", "")), version(item.get("max-include-version", ""))
    return (not low or low <= stk) and (not high or high >= stk)


def latest(root: ET.Element) -> list[tuple[str, dict]]:
    best: dict[tuple[str, str], dict] = {}
    for el in root:
        key = (el.tag, el.get("id"))
        if int(el.get("revision", 0)) >= int(best.get(key, {}).get("revision", -1)):
            best[key] = dict(el.attrib)
    return [(tag, item) for (tag, _), item in best.items()]


def main() -> None:
    stk = stk_version()
    root = ET.fromstring(fetch(ASSETS))
    picks = [(tag, item) for tag, item in latest(root) if wanted(item, stk)]
    print(f"STK {'.'.join(map(str, stk))}: {len(picks)} add-ons to install", flush=True)
    ok = 0
    for tag, item in picks:
        folder = ADDONS / ("karts" if tag == "kart" else "tracks") / item["id"]
        if folder.exists():
            ok += 1
            continue
        try:
            data = fetch(item["file"])
            folder.mkdir(parents=True)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for member in archive.namelist():  # keep subfolders (models/, textures/); refuse paths leaving it
                    relative = pathlib.PurePosixPath(member)
                    if member.endswith("/") or ".." in relative.parts or relative.is_absolute():
                        continue
                    out = folder / relative
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(archive.read(member))
            ok += 1
            print(f"OK   {tag} {item['id']}", flush=True)
        except (OSError, zipfile.BadZipFile) as error:
            print(f"FAIL {tag} {item['id']}: {error}", flush=True)
    print(f"DONE {ok}/{len(picks)}", flush=True)


if __name__ == "__main__":
    main()
