"""Screen Time tracker: every few seconds, adds the time to the app on screen if someone is using the computer.

Started at login (autostart). Reads keyboard/mouse idle time from X, the focused window, and which apps are
playing sound, and writes totals to ~/.local/share/screentime/usage.db.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import datetime as dt
import json
import logging
import pathlib
import subprocess
import threading
import time

from Xlib import display
from Xlib.ext import xinput

from screentime_core import MAX_STEP, TICK, Store, app_names, classify, is_active, sound_counts

LOG = pathlib.Path.home() / ".local/share/screentime/tracker.log"
NAMES_REFRESH = 600  # seconds; picks up newly installed apps
LAUNCHER_DIRS = [pathlib.Path.home() / "Desktop", pathlib.Path.home() / ".local/share/applications",
                 pathlib.Path("/var/lib/flatpak/exports/share/applications"), pathlib.Path("/usr/share/applications")]


class InputWatcher:
    """Seconds since a real key press, click or mouse movement.

    Listens for XInput2 raw key, click and motion events rather than using the X screensaver idle clock,
    because games built on SDL reset that clock every few seconds to keep the screensaver away, which would
    make a game left open look busy forever. Raw events can be watched by any number of programs at once.
    Falls back to the screensaver clock while the listener is not connected.
    """

    def __init__(self) -> None:
        self.last_input = float("-inf")  # nothing counts until the first real key press or mouse movement
        self.fallback = IdleClock()
        self.connected = False
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while True:
            try:
                connection = display.Display()
                connection.screen().root.xinput_select_events([(xinput.AllDevices, xinput.RawKeyPressMask
                                                                | xinput.RawButtonPressMask | xinput.RawMotionMask)])
                connection.sync()
                self.connected = True
                while True:
                    connection.next_event()  # only raw input events were asked for
                    self.last_input = time.monotonic()
            except Exception:
                logging.exception("raw input listener failed; retrying")
            self.connected = False
            time.sleep(10)

    def seconds(self) -> float:
        if not self.connected:
            return self.fallback.seconds()
        return time.monotonic() - self.last_input


class XScreenSaverInfo(ctypes.Structure):
    _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("eventMask", ctypes.c_ulong)]


class IdleClock:
    """Milliseconds since the last key press or mouse movement, from the X server."""

    def __init__(self) -> None:
        self.xlib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("X11") or "libX11.so.6")
        self.xss = ctypes.cdll.LoadLibrary(ctypes.util.find_library("Xss") or "libXss.so.1")
        self.xlib.XOpenDisplay.restype = ctypes.c_void_p
        self.xlib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self.xlib.XDefaultRootWindow.restype = ctypes.c_ulong
        self.xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(XScreenSaverInfo)
        self.xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XScreenSaverInfo)]
        self.display = self.xlib.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError("cannot open the X display")
        self.root = self.xlib.XDefaultRootWindow(self.display)
        self.info = self.xss.XScreenSaverAllocInfo()

    def seconds(self) -> float:
        self.xss.XScreenSaverQueryInfo(self.display, self.root, self.info)
        return self.info.contents.idle / 1000


def run(command: list[str]) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def focused_window() -> tuple[tuple[str, ...], str, str]:
    """(WM_CLASS parts, title, process name) of the window in front."""
    window = run(["xdotool", "getactivewindow"]).strip()
    if not window:
        return (), "", ""
    title = run(["xdotool", "getwindowname", window]).strip()
    props = run(["xprop", "-id", window, "WM_CLASS", "_NET_WM_PID"])
    wm_class: tuple[str, ...] = ()
    pid = ""
    for line in props.splitlines():
        name, _, value = line.partition(" = ")
        if name.startswith("WM_CLASS"):
            wm_class = tuple(part.strip().strip('"') for part in value.split(","))
        elif name.startswith("_NET_WM_PID"):
            pid = value.strip()
    process = ""
    if pid.isdigit():
        try:
            process = pathlib.Path(f"/proc/{pid}/comm").read_text().strip()
        except OSError:
            process = ""
    return wm_class, title, process


def sound_processes() -> set[str]:
    """Process names currently playing (not paused) sound."""
    try:
        streams = json.loads(run(["pactl", "-f", "json", "list", "sink-inputs"]) or "[]")
    except json.JSONDecodeError:
        return set()
    return {s.get("properties", {}).get("application.process.binary", "") for s in streams if not s.get("corked")}


def screensaver_on() -> bool:
    return "is active" in run(["cinnamon-screensaver-command", "-q"])


def main() -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s %(message)s")
    store, idle = Store(), InputWatcher()
    names, names_at = app_names(LAUNCHER_DIRS), time.monotonic()
    last = time.monotonic()
    logging.info("tracker started")
    while True:
        time.sleep(TICK)
        now = time.monotonic()
        step, last = now - last, now
        if step > MAX_STEP:
            continue  # the computer slept or froze; don't count the gap
        try:
            if now - names_at > NAMES_REFRESH:
                names, names_at = app_names(LAUNCHER_DIRS), now
            wm_class, title, process = focused_window()
            playing = sound_counts(process) and process in sound_processes()
            idle_seconds = idle.seconds()
            if not is_active(idle_seconds, playing, screensaver_on() if idle_seconds > 60 or playing else False):
                continue
            app, detail = classify(wm_class, title, process, names)
            store.add(dt.date.today(), app, detail, step)
        except Exception:  # one bad sample must never stop the tracker
            logging.exception("sample failed")


if __name__ == "__main__":
    main()
