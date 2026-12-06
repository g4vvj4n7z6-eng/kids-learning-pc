"""Put Mint's own menu apps (drawing, office, PDF reader, media player...) under the no-double-start rule.

Parent's request: "nothing should be allowed to start twice". Each app in the folders below gets a copy of
its launcher in ~/.local/share/applications (same name, so it replaces the system one in the menu and as the
default app for files). The copy runs through lg-run and is marked X-LG-NotGame=true: these are tools, so
they only refuse a second copy of themselves and never block a game. Files opened by double-click still
open, because lg-run passes them on.

Runs on the computer as `user`: python3 guard_system_apps.py   (--undo removes the copies)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import gi

gi.require_version("CMenu", "3.0")
gi.require_version("Gio", "2.0")
from gi.repository import CMenu, Gio  # noqa: E402

from one_game import guarded_text  # noqa: E402

FOLDERS = {"Accessories", "Graphics", "Internet", "Office", "Programming", "Sound & Video", "Other"}
# Left alone: the default browser and mail (links from every app go through them), the dock and the
# screen-time counter (always running), the file manager (it also draws the desktop), and disk tools.
SKIP = {"firefox.desktop", "thunderbird.desktop", "Zoom.desktop", "plank.desktop", "screentime.desktop",
        "nemo.desktop", "mintstick.desktop", "mintstick-format.desktop", "org.gnome.DiskUtility.desktop",
        "org.gnome.seahorse.Application.desktop"}
APPS = Path.home() / ".local/share/applications"
RECORD = APPS / ".lg-system-guarded.json"


def menu_apps() -> list[str]:
    tree = CMenu.Tree.new("cinnamon-applications.menu", CMenu.TreeFlags.NONE)
    tree.load_sync()
    found: list[str] = []

    def walk(directory, folder: str) -> None:
        it = directory.iter()
        while (kind := it.next()) != CMenu.TreeItemType.INVALID:
            if kind == CMenu.TreeItemType.DIRECTORY:
                sub = it.get_directory()
                walk(sub, sub.get_name())
            elif kind == CMenu.TreeItemType.ENTRY and folder in FOLDERS:
                ident = it.get_entry().get_desktop_file_id()
                if not ident.startswith("lg-") and ident not in SKIP:
                    found.append(ident)

    walk(tree.get_root_directory(), "top")
    return sorted(set(found))


def main() -> None:
    if "--undo" in sys.argv:
        for ident in json.loads(RECORD.read_text()) if RECORD.exists() else []:
            (APPS / ident).unlink(missing_ok=True)
        RECORD.unlink(missing_ok=True)
        print("removed the guarded copies")
        return
    done = []
    for ident in menu_apps():
        info = Gio.DesktopAppInfo.new(ident)
        source = Path(info.get_filename()) if info else None
        target = APPS / ident
        if source == target and "X-LG-NotGame=true" in target.read_text(encoding="utf-8", errors="replace"):
            done.append(ident)  # guarded on an earlier run
            continue
        if source is None or source == target:
            continue  # someone else's copy in ~/.local: left alone
        text = guarded_text(source.read_text(encoding="utf-8", errors="replace"), str(target))
        if "X-LG-NotGame=true" not in text:
            text = text.replace("[Desktop Entry]\n", "[Desktop Entry]\nX-LG-NotGame=true\n", 1)
        target.write_text(text, encoding="utf-8")
        done.append(ident)
    RECORD.write_text(json.dumps(done, indent=1))
    print(f"{len(done)} apps guarded:", " ".join(done))


if __name__ == "__main__":
    main()
