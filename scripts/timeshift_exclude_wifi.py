#!/usr/bin/python3
"""Keep saved Wi-Fi passwords out of Timeshift snapshots, and keep a restore from touching saved Wi-Fi.

Run on the kids' PC as root (no Timeshift window open): sudo python3 timeshift_exclude_wifi.py
Safe to run again. Snapshots made BEFORE this still hold the passwords: delete them at handover.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

CONFIG = Path("/etc/timeshift/timeshift.json")
# Mint 22 keeps NetworkManager profiles in netplan files; older releases keep them in system-connections.
WIFI_PATHS = ("/etc/netplan/90-NM-*", "/etc/NetworkManager/system-connections/**")


def with_wifi_excluded(config: dict) -> dict:
    """A copy of the Timeshift config whose exclude list also covers the saved Wi-Fi profiles."""
    current = list(config.get("exclude", []))
    missing = [path for path in WIFI_PATHS if path not in current]
    return {**config, "exclude": current + missing}


def main(path: Path = CONFIG) -> int:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"cannot read {path}: {error}", file=sys.stderr)
        return 1
    updated = with_wifi_excluded(config)
    if updated == config:
        print("Timeshift already leaves saved Wi-Fi out")
        return 0
    path.write_bytes((json.dumps(updated, indent=2) + "\n").encode("utf-8"))
    print(f"Timeshift now leaves saved Wi-Fi out: {', '.join(WIFI_PATHS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else CONFIG))
