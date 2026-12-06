"""Download Stellarium's optional star catalogues 4-8 (about 1 GB; faint stars seen when zooming in) and turn them on.

Run on the computer as `user`: python3 stellarium_stars.py
Same files and MD5 checksums Stellarium's own Configuration > Extras download uses.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import urllib.request

DEFAULTS = pathlib.Path("/usr/share/stellarium/stars/default/defaultStarsConfig.json")
USER_DIR = pathlib.Path.home() / ".stellarium/stars/default"
USER_CONFIG = USER_DIR / "starsConfig.json"
CHUNK = 8 * 1024 * 1024


def fetch(url: str, target: pathlib.Path, md5: str) -> None:
    digest = hashlib.md5()
    partial = target.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as out:
        while block := response.read(CHUNK):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != md5:
        partial.unlink()
        raise ValueError(f"checksum mismatch: {target.name}")
    partial.rename(target)


def main() -> None:
    config = json.loads((USER_CONFIG if USER_CONFIG.exists() else DEFAULTS).read_text())
    USER_DIR.mkdir(parents=True, exist_ok=True)
    for catalog in config["catalogs"]:
        if "url" not in catalog:
            continue
        target = USER_DIR / catalog["fileName"]
        if not target.exists():
            try:
                fetch(catalog["url"], target, catalog["checksum"])
            except (OSError, ValueError) as error:
                print(f"FAIL {catalog['id']}: {error}", flush=True)
                continue
        catalog["checked"] = True
        print(f"OK   {catalog['id']} ({catalog['sizeMb']} MB)", flush=True)
    USER_CONFIG.write_text(json.dumps(config, indent=1))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
