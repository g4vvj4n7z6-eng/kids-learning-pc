"""Put a big red STOP sign in the dock that ends the open game, even a stuck one (parent's request).

Clicking it runs `lg-run --stop`. Runs on the computer as `user`: python3 stop_button.py   (--undo removes it)
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
ICON = HOME / ".local/share/icons/stop-game.svg"
DESKTOP = HOME / ".local/share/applications/stop-game.desktop"
DOCKITEM = HOME / ".config/plank/dock1/launchers/stop-game.dockitem"
ITEMS_KEY = "/net/launchpad/plank/docks/dock1/dock-items"

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
 <polygon points="75,8 181,8 248,75 248,181 181,248 75,248 8,181 8,75" fill="#ffffff"/>
 <polygon points="80,20 176,20 236,80 236,176 176,236 80,236 20,176 20,80" fill="#e0262f"/>
 <text x="128" y="152" font-family="Inter, DejaVu Sans, sans-serif" font-size="74" font-weight="900"
       fill="#ffffff" text-anchor="middle">STOP</text>
</svg>
"""
ENTRY = f"""[Desktop Entry]
Type=Application
Name=Stop game
Comment=Ends the game that is open, even if it is stuck
Exec=/usr/local/bin/lg-run --stop
Icon={ICON}
Terminal=false
NoDisplay=true
"""


def dock_items() -> list[str]:
    raw = subprocess.run(["dconf", "read", ITEMS_KEY], capture_output=True, text=True).stdout.strip()
    return list(ast.literal_eval(raw)) if raw else []


def set_dock_items(items: list[str]) -> None:
    subprocess.run(["dconf", "write", ITEMS_KEY, str(items)], check=True)


def main() -> None:
    items = dock_items()
    if "--undo" in sys.argv:
        set_dock_items([i for i in items if i != DOCKITEM.name])
        for path in (DOCKITEM, DESKTOP, ICON):
            path.unlink(missing_ok=True)
        print("Stop button removed")
        return
    ICON.parent.mkdir(parents=True, exist_ok=True)
    ICON.write_text(SVG, encoding="utf-8")
    DESKTOP.write_text(ENTRY, encoding="utf-8")
    DOCKITEM.write_text(f"[PlankDockItemPreferences]\nLauncher=file://{DESKTOP}\n", encoding="utf-8")
    if DOCKITEM.name not in items:
        set_dock_items(items + [DOCKITEM.name])
    print("Stop button in the dock:", dock_items())


if __name__ == "__main__":
    main()
