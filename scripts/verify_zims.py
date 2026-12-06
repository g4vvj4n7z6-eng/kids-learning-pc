"""Check every downloaded library file against the SHA-256 that Kiwix publishes in its .meta4 file.

Run on the computer: python3 verify_zims.py /media/Media/Library [ONLY|-SKIP]   (reads urls.txt there)
ONLY checks just the files whose URL contains it; -SKIP checks all but those.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys
import urllib.request

CHUNK = 8 * 1024 * 1024


def published_hash(meta4_url: str) -> tuple[str, str]:
    text = urllib.request.urlopen(meta4_url, timeout=60).read().decode("utf-8")
    name = re.search(r'<file name="([^"]+)"', text).group(1)
    digest = re.search(r'<hash type="sha-256">([0-9a-f]{64})</hash>', text).group(1)
    return name, digest


def file_hash(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    library = pathlib.Path(sys.argv[1])
    bad = 0
    pick = sys.argv[2] if len(sys.argv) > 2 else ""
    for url in (library / "urls.txt").read_text().split():
        if pick.startswith("-") and pick[1:] in url or pick and not pick.startswith("-") and pick not in url:
            continue
        name, expected = published_hash(url)
        path = library / "zim" / name
        if not path.exists() or (path.parent / (name + ".aria2")).exists():
            print(f"MISSING  {name}", flush=True)
            bad += 1
            continue
        ok = file_hash(path) == expected
        bad += not ok
        print(f"{'OK      ' if ok else 'MISMATCH'} {name}", flush=True)
    print(f"DONE {bad} problem(s)")


if __name__ == "__main__":
    main()
