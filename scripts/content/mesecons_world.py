"""Install the Mesecons mod (redstone-style circuits + programmable Luacontroller) and make a creative
Minetest Game world with it switched on, for learning Minecraft redstone offline.

Run on the computer as `user`: python3 mesecons_world.py
Mod from ContentDB (Jeija/mesecons, LGPL-3.0, no content warnings) into Luanti's mods folder; world
"kids-circuits" = minetest_game, creative, no damage, every Mesecons sub-mod loaded.
"""
from __future__ import annotations

import io
import pathlib
import shutil
import urllib.request
import zipfile

LUANTI = pathlib.Path.home() / ".var/app/org.luanti.luanti/.minetest"
MODS = LUANTI / "mods"
WORLD = LUANTI / "worlds/kids-circuits"
PACKAGE = "Jeija/mesecons"


def install_mod() -> pathlib.Path:
    target = MODS / "mesecons"
    if (target / "modpack.conf").exists() or (target / "modpack.txt").exists():
        return target
    data = urllib.request.urlopen(f"https://content.luanti.org/packages/{PACKAGE}/download/", timeout=300).read()
    staging = MODS / ".mesecons.tmp"
    shutil.rmtree(staging, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        marker = min((n for n in archive.namelist() if n.endswith(("modpack.conf", "modpack.txt"))), key=len)
        prefix = marker.rsplit("/", 1)[0] + "/" if "/" in marker else ""
        for member in archive.infolist():
            if member.is_dir() or not member.filename.startswith(prefix):
                continue
            relative = pathlib.PurePosixPath(member.filename[len(prefix):])
            if ".." in relative.parts or relative.is_absolute():
                raise ValueError(f"unsafe path: {member.filename}")
            out = staging / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(member))
    staging.rename(target)
    return target


def mod_names(modpack: pathlib.Path) -> list[str]:
    names = []
    for conf in sorted(modpack.glob("*/mod.conf")):
        name = next((line.split("=", 1)[1].strip() for line in conf.read_text().splitlines()
                     if line.strip().startswith("name")), conf.parent.name)
        names.append(name)
    return names


def make_world(names: list[str]) -> None:
    WORLD.mkdir(parents=True, exist_ok=True)
    lines = ["enable_damage = false", "creative_mode = true", "mod_storage_backend = sqlite3",
             "auth_backend = sqlite3", "player_backend = sqlite3", "backend = sqlite3",
             "gameid = minetest_game", "world_name = kids-circuits"]
    lines += [f"load_mod_{name} = true" for name in names]
    (WORLD / "world.mt").write_text("\n".join(lines) + "\n")


def main() -> None:
    MODS.mkdir(parents=True, exist_ok=True)
    names = mod_names(install_mod())
    make_world(names)
    print(f"OK mesecons: {len(names)} sub-mods loaded in {WORLD.name}: {', '.join(names)}")


if __name__ == "__main__":
    main()
