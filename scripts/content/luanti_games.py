"""Install extra Luanti games from ContentDB (Luanti's own content site) for offline single-player.

Run on the computer as `user`: python3 luanti_games.py
Each pick is free-licensed and has no ContentDB content warnings. Games go to Luanti's games folder.
"""
from __future__ import annotations

import io
import pathlib
import shutil
import urllib.request
import zipfile

GAMES = pathlib.Path.home() / ".var/app/org.luanti.luanti/.minetest/games"
PICKS = (
    "Luanti/minetest_game", "Wuzzy/mineclone2", "Wuzzy/repixture", "EmptyStar/asuna", "Wuzzy/tutorial",
    "Warr1024/nodecore", "Warr1024/klots", "Just_Visiting/littlelady", "Just_Visiting/labyrinth", "Wuzzy/lazarr",
    "talas/colourhop", "Splizard/buildacity", "jgordon510/sokoblox_game", "Hume2/boxworld3d",
    "MisterE/slide_space", "_Irevol_/citadel", "Wuzzy/glitch", "Warr1024/piranesi_redo",
)


def install(package: str) -> str:
    name = package.split("/")[1]
    target = GAMES / name
    if (target / "game.conf").exists():
        return "HAVE"
    data = urllib.request.urlopen(f"https://content.luanti.org/packages/{package}/download/", timeout=300).read()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        conf = min((n for n in archive.namelist() if n.endswith("game.conf")), key=len)
        prefix = conf[: -len("game.conf")]
        staging = GAMES / f".{name}.tmp"
        shutil.rmtree(staging, ignore_errors=True)
        for member in archive.infolist():
            if not member.filename.startswith(prefix) or member.is_dir():
                continue
            relative = pathlib.PurePosixPath(member.filename[len(prefix):])
            if ".." in relative.parts:
                raise ValueError(f"unsafe path in {package}: {member.filename}")
            out = staging / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(member))
        staging.rename(target)
    return "OK  "


def main() -> None:
    GAMES.mkdir(parents=True, exist_ok=True)
    for package in PICKS:
        try:
            print(install(package), package, flush=True)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            print("FAIL", package, error, flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
