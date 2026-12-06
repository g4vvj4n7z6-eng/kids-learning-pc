"""Download Gaia Sky data packs (the same ones its Dataset Manager offers) and switch them on.

Run on the computer as `user`: python3 gaiasky_data.py
Picks, for each wanted pack, the newest version this Gaia Sky can use, checks its SHA-256 where the
server lists one, unpacks it into Gaia Sky's data folder and adds it to config.yaml's dataFiles.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import re
import subprocess
import tarfile
import tempfile
import urllib.request

APP = pathlib.Path.home() / ".var/app/space.gaiasky.GaiaSky"
DATA = APP / "data/gaiasky/data"
CONFIG = APP / "config/gaiasky/config.yaml"
MIRROR = "https://gaia.ari.uni-heidelberg.de/gaiasky/files/repository/"
DESCRIPTOR = MIRROR + "gaiasky-data.json.gz"
WANTED = (
    "default-data", "hi-res-textures", "gaia-dr4-lod-plx-14M", "catalog-gcns", "catalog-hipparcos",
    "catalog-nebulae", "catalog-clusters-hunt-reffert-2023", "catalog-asteroids-dr4", "nasa-exoplanet-archive",
    "oort-cloud", "mesh-stardensity-dr3", "mission-gaia", "spacecraft-jwst", "spacecraft-hst", "spacecraft-iss",
    "mission-artemis", "spacecraft-voyagers", "mission-pioneer", "saturn-rings", "volumetric-aurora",
    "vt-earth-diffuse-sentinel", "vt-earth-topography-gmted2010", "vt-earth-clouds-nasa",
    "vt-moon-diffuse-vanvliet", "vt-moon-topography-nasa", "vt-mars-diffuse-vanvliet", "vt-mars-topography-mola",
)
CHUNK = 8 * 1024 * 1024


def installed_version() -> int:
    """Gaia Sky 4.0.1 -> 4000100 (the encoding the descriptor's mingsversion uses)."""
    info = subprocess.run(["flatpak", "info", "space.gaiasky.GaiaSky"], capture_output=True, text=True).stdout
    major, minor, patch = (int(x) for x in re.search(r"Version:\s*(\d+)\.(\d+)\.(\d+)", info).groups())
    return major * 1_000_000 + minor * 10_000 + patch * 100


def pick(files: list[dict], key: str, gs: int) -> dict | None:
    usable = [f for f in files if f["key"] == key and f.get("mingsversion", 0) <= gs
              and f.get("maxgsversion", 10**9) >= gs]
    return max(usable, key=lambda f: f.get("version", 0), default=None)


def download(url: str, sha256: str | None) -> pathlib.Path:
    target = pathlib.Path(tempfile.mkstemp(dir="/media/Media", suffix=".tar.gz")[1])
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as out:
        while block := response.read(CHUNK):
            digest.update(block)
            out.write(block)
    if sha256 and digest.hexdigest() != sha256:
        target.unlink()
        raise ValueError(f"checksum mismatch for {url}")
    return target


def enable(check: str) -> None:
    """Add the pack's dataset.json to config.yaml's dataFiles list (the list Gaia Sky loads at start)."""
    text = CONFIG.read_text()
    line = f"   - {check}"
    if check in text or "dataset.json" not in check:
        return
    text = re.sub(r"(  dataFiles:\n(?:   - .*\n)*)", lambda m: m.group(1) + line + "\n", text, count=1)
    CONFIG.write_text(text)


def main() -> None:
    gs = installed_version()
    files = json.loads(gzip.decompress(urllib.request.urlopen(DESCRIPTOR, timeout=60).read()))["files"]
    DATA.mkdir(parents=True, exist_ok=True)
    for key in WANTED:
        pack = pick(files, key, gs)
        if pack is None:
            print(f"SKIP {key}: no version for this Gaia Sky", flush=True)
            continue
        check = pack.get("check", "")
        if check and (DATA / check.replace("$data/", "")).exists():
            print(f"HAVE {key}", flush=True)
            if key != "default-data" and pack.get("type") != "texture-pack":
                enable(check)
            continue
        url = pack["file"].replace("@mirror-url@", MIRROR)
        try:
            archive = download(url, pack.get("sha256"))
            with tarfile.open(archive) as tar:
                tar.extractall(DATA, filter="data")
            archive.unlink()
        except (OSError, ValueError, tarfile.TarError) as error:
            print(f"FAIL {key}: {error}", flush=True)
            continue
        # texture packs are found by Gaia Sky itself; listing one in dataFiles crashes it on start
        if check and key != "default-data" and pack.get("type") != "texture-pack":
            enable(check)
        print(f"OK   {key} v{pack.get('version')} ({pack.get('size', pack.get('sizeBytes', 0)) // 2**20} MB)", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
