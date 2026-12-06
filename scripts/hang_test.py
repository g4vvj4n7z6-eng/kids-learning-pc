#!/usr/bin/python3
"""Open and close every menu entry and desktop tile on hidden screens, the way the children would.

Parent's request: "you must see that nothing hangs. Every app needs to be tested properly".
Run on the mini: nohup python3 hang_test.py OUT_DIR [WORKERS] > OUT_DIR.log 2>&1 &

For each program (launchers that run the same command are tested once):
  1. start it on its own hidden screen (Xvfb :91.., metacity), with sound off so the children hear nothing
  2. wait up to OPEN_TIMEOUT s for a window; note error windows and full-screen windows (no red dot to click)
  3. leave it running SETTLE s, then check it is still there, and save a small picture
  4. close every window the normal way (the red dot), and time how long the program takes to end
  5. if it asks "are you sure?", press Return; whatever is still running after that is a hang
  6. remove everything left on that screen, so nothing keeps eating the CPU (the critter/etw lesson)
Offline Library entries are checked by fetching their page from kiwix-serve; lesson pages by their file.
Results: OUT_DIR/results.jsonl (one line per program), OUT_DIR/shots/*.jpg. The children's screen (:0) is never used.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "/usr/local/bin")
sys.path.insert(0, str(Path.home() / "setup"))
from one_game import read_launcher  # noqa: E402

from library_open import book_url  # noqa: E402

OPEN_TIMEOUT, SETTLE, CLOSE_TIMEOUT, CONFIRM_TIMEOUT = 60, 8, 20, 10
VIA_LAUNCHER = os.environ.get("LG_VIA_LAUNCHER") == "1"  # 1 = start through /usr/local/bin/lg-run
LAUNCHER_OF: dict[tuple, str] = {}
# The children's session bus let tested apps reach their screen: on-screen keyboard, an Open With box).
PRIVATE_BUS = os.environ.get("LG_SHARED_BUS") != "1"  # default: every hidden screen gets its own bus
BUS_OF: dict[str, str] = {}


def bus_env(display: str) -> dict[str, str]:
    return {"DBUS_SESSION_BUS_ADDRESS": BUS_OF[display]} if display in BUS_OF else {}
SCREEN = (1920, 1080)
LAUNCHERS = sorted(Path.home().glob(".local/share/applications/lg-*.desktop")) + sorted(Path.home().glob("Desktop/*.desktop"))
if os.environ.get("LG_FILES"):  # a list of launcher files to test instead (one per line)
    LAUNCHERS = [Path(line) for line in Path(os.environ["LG_FILES"]).read_text().splitlines() if line.strip()]
# Helpers some programs start and leave behind on purpose; they are not the game hanging.
BACKGROUND = {"kdeinit5", "kded5", "kded6", "klauncher", "kiod5", "kiod6", "kioworker", "kioslave5", "dbus-daemon",
              "at-spi-bus-laun", "at-spi2-registr", "dconf-service", "xdg-dbus-proxy", "gvfsd", "gvfsd-fuse",
              "ibus-daemon", "ibus-x11", "kwalletd5", "kwalletd6", "baloo_file", "kactivitymanage"}
QUIET = {"LG_QUIET": "1", "SDL_AUDIODRIVER": "dummy", "PULSE_SERVER": "unix:/nonexistent", "PIPEWIRE_REMOTE": "none",
         "ALSOFT_DRIVERS": "null", "AUDIODEV": "null", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus"}


def run(args: list[str], display: str, timeout: float = 10) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout,
                              env={**os.environ, "DISPLAY": display}).stdout  # Pong2's title isn't UTF-8
    except subprocess.TimeoutExpired:
        return ""


def windows(display: str) -> dict[str, tuple[str, str]]:
    """window id -> (class, title) for the normal windows on that screen."""
    found = {}
    for line in run(["wmctrl", "-lx"], display).splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4 and parts[1] != "-1":
            found[parts[0]] = (parts[2], parts[4] if len(parts) > 4 else "")
    return found


def is_fullscreen(wid: str, display: str) -> bool:
    if "FULLSCREEN" in run(["xprop", "-id", wid, "_NET_WM_STATE"], display):
        return True
    info = run(["xwininfo", "-id", wid], display)
    size = re.search(r"Width: (\d+)\s+Height: (\d+)", info.replace("\n", " "))
    return bool(size) and (int(size.group(1)), int(size.group(2))) == SCREEN


def comm(pid: int) -> str:
    """A process's short name; some games (Pong2) use bytes that aren't UTF-8."""
    return Path(f"/proc/{pid}/comm").read_bytes().decode("utf-8", "replace").strip()


def processes_on(display: str, skip: set[int]) -> list[int]:
    """Everything of ours still running on that hidden screen, helpers excluded."""
    mine = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) in skip:
            continue
        try:
            env = (entry / "environ").read_bytes().split(b"\0")
            name = comm(int(entry.name))
        except OSError:
            continue
        if f"DISPLAY={display}".encode() in env and name not in BACKGROUND:
            mine.append(int(entry.name))
    return mine


def clear_screen(display: str, skip: set[int]) -> None:
    for signal in ("-TERM", "-KILL"):
        left = all_on(display, skip)
        if not left:
            return
        subprocess.run(["kill", signal, *map(str, left)], capture_output=True)
        time.sleep(2)


def all_on(display: str, skip: set[int]) -> list[int]:
    """Like processes_on but helpers included: used only for the final clean-up."""
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit() and int(entry.name) not in skip:
            try:
                if f"DISPLAY={display}".encode() in (entry / "environ").read_bytes().split(b"\0"):
                    found.append(int(entry.name))
            except OSError:
                pass
    return found


def wait_for(check, timeout: float) -> float | None:
    start = time.time()
    while time.time() - start < timeout:
        if check():
            return round(time.time() - start, 1)
        time.sleep(0.5)
    return None


def test_program(command: list[str], display: str, skip: set[int], out: Path, tag: str) -> dict:
    result = {"command": command}
    log = open(out / "logs" / f"{tag}.log", "w")
    env = {**os.environ, **QUIET, **bus_env(display), "DISPLAY": display}
    if VIA_LAUNCHER:  # start it exactly as the menu does, so lg-run's safety net is part of the test
        runtime = Path(f"/tmp/ht-rt{display.strip(':')}")
        runtime.mkdir(mode=0o700, exist_ok=True)
        launch = ["python3", "/usr/local/bin/lg-run", LAUNCHER_OF[tuple(command)]]
        env["XDG_RUNTIME_DIR"] = str(runtime)
    else:
        launch = command
    subprocess.Popen(["nice", "-n", "15", *launch], env=env,
                     stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    opened = wait_for(lambda: windows(display) or not processes_on(display, skip), OPEN_TIMEOUT)
    new = windows(display)
    if not new:
        result["status"] = "no window" if processes_on(display, skip) else "quit at once, no window"
        clear_screen(display, skip)
        return result
    result["open_s"] = opened
    time.sleep(SETTLE)
    new = windows(display)
    result["titles"] = sorted({title for _, title in new.values()})
    result["fullscreen"] = any(is_fullscreen(wid, display) for wid in new)
    result["handles_close"] = any("WM_DELETE_WINDOW" in run(["xprop", "-id", wid, "WM_PROTOCOLS"], display)
                                  for wid in new)
    if not new:
        result["status"] = "window vanished"
        clear_screen(display, skip)
        return result
    run(["python3", "-c", "from PIL import ImageGrab; im=ImageGrab.grab(xdisplay=__import__('os').environ['DISPLAY']);"
         f"im.thumbnail((640,360)); im.convert('RGB').save('{out}/shots/{tag}.jpg', quality=70)"], display, 20)
    gone = lambda: not processes_on(display, skip)  # noqa: E731
    start, closed = time.time(), None
    for _ in range(3):  # a splash screen can hand over to the main window: close whatever is showing, again
        for wid in windows(display):
            run(["wmctrl", "-i", "-c", wid], display)
        if wait_for(gone, CLOSE_TIMEOUT / 2) is not None:
            closed = round(time.time() - start, 1)
            break
        if not windows(display):
            break
    if closed is None and not windows(display) and wait_for(gone, CLOSE_TIMEOUT) is not None:
        closed = round(time.time() - start, 1)  # slow to save and quit, but it does end
    if closed is None and windows(display):
        result["asked_before_closing"] = sorted({t for _, t in windows(display).values()})
        for wid in windows(display):
            run(["xdotool", "windowactivate", "--sync", wid, "key", "Return"], display)
        closed = wait_for(gone, CONFIRM_TIMEOUT)
    if closed is None:
        result["status"] = "windows gone but still running" if not windows(display) else "would not close"
        result["left"] = sorted({comm(p) for p in processes_on(display, skip) if Path(f"/proc/{p}").exists()})
    else:
        result["status"], result["close_s"] = "ok", closed
    clear_screen(display, skip)
    return result


def check_library(command: list[str]) -> dict:
    url = book_url(command[1]) if len(command) > 1 else "http://127.0.0.1:8090/"
    if len(command) > 2 and not url.endswith(":8090/"):
        url += "/" + command[2]
    if len(command) > 1 and url.endswith(":8090/"):
        return {"command": command, "status": "book not in library", "url": url}
    try:
        with urllib.request.urlopen(url, timeout=20) as page:
            return {"command": command, "status": "ok" if page.status == 200 else f"http {page.status}", "url": url}
    except OSError as error:
        return {"command": command, "status": f"page failed: {error}", "url": url}


def check_browser(command: list[str]) -> dict:
    target = next((w for w in command[1:] if not w.startswith("-")), "")
    if target.startswith("http"):
        return {"command": command, "status": "online site (not opened)", "url": target}
    path = Path(target.removeprefix("file://"))
    return {"command": command, "status": "ok" if path.exists() else "lesson file missing", "url": target}


def app_key(command: list[str]) -> str:
    """Programs with the same key never run at the same time (two GCompris at once was the original hang)."""
    if Path(command[0]).name == "flatpak":
        return next(w for w in command[2:] if not w.startswith("-"))
    return Path(command[0]).name


def worker(number: int, groups: list[list[tuple[tuple, list[str]]]], out: Path, lock: threading.Lock) -> None:
    display = f":{91 + number}"
    xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", f"{SCREEN[0]}x{SCREEN[1]}x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    if PRIVATE_BUS:  # a session bus of its own: no app under test can pop anything onto the children's screen
        bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                               stdout=subprocess.PIPE, text=True)
        BUS_OF[display] = bus.stdout.readline().strip()
    wm = subprocess.Popen(["metacity", "--replace"], env={**os.environ, **QUIET, **bus_env(display), "DISPLAY": display},
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    skip = {os.getpid(), xvfb.pid, wm.pid}
    try:
        for group in groups:
            for command, names in group:
                tag = re.sub(r"[^a-z0-9]+", "-", names[0].lower()).strip("-")[:60]
                try:
                    result = test_program(list(command), display, skip, out, tag)
                except Exception as error:  # one broken program must not stop the run
                    result = {"command": list(command), "status": f"test error: {error}"}
                    clear_screen(display, skip)
                result.update(names=names, tag=tag, screen=display)
                with lock, open(out / "results.jsonl", "a") as handle:
                    handle.write(json.dumps(result) + "\n")
    finally:
        clear_screen(display, skip)
        wm.terminate()
        xvfb.terminate()
        if PRIVATE_BUS:
            bus.terminate()


def main() -> None:
    out = Path(sys.argv[1])
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    only = re.compile(sys.argv[3], re.I) if len(sys.argv) > 3 else None  # optional: test only matching names
    for folder in (out, out / "shots", out / "logs"):
        folder.mkdir(parents=True, exist_ok=True)
    done = set()
    if (out / "results.jsonl").exists():  # resume: skip programs already tested
        done = {tuple(json.loads(line)["command"]) for line in (out / "results.jsonl").read_text().splitlines()}
    programs: dict[tuple, list[str]] = {}
    for path in LAUNCHERS:
        try:
            name, command = read_launcher(path)
        except (KeyError, ValueError) as error:
            print(f"unreadable {path}: {error}", flush=True)
            continue
        if only is None or only.search(name):
            programs.setdefault(tuple(command), []).append(name)
            LAUNCHER_OF.setdefault(tuple(command), str(path))
    lock = threading.Lock()
    apps: dict[str, list] = {}
    with open(out / "results.jsonl", "a") as handle:
        for command, names in programs.items():
            if command in done:
                continue
            first = Path(command[0]).name
            if first == "library-open":
                handle.write(json.dumps({**check_library(list(command)), "names": names}) + "\n")
            elif first == "firefox":
                handle.write(json.dumps({**check_browser(list(command)), "names": names}) + "\n")
            else:
                apps.setdefault(app_key(list(command)), []).append((command, names))
    groups = sorted(apps.values(), key=len, reverse=True)
    shares: list[list] = [[] for _ in range(workers)]
    for group in groups:  # biggest groups first, each to the least loaded worker
        min(shares, key=lambda s: sum(map(len, s))).append(group)
    print(f"{sum(map(len, groups))} programs to open on {workers} hidden screens", flush=True)
    threads = [threading.Thread(target=worker, args=(n, share, out, lock)) for n, share in enumerate(shares)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    print("EXIT", flush=True)


if __name__ == "__main__":
    main()
