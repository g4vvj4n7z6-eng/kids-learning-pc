#!/usr/bin/python3
"""Measure the start-up animation on a real restart: does the picture on the screen keep moving?

A screenshot cannot show a freeze. This samples the screen about three times a second while the animation
(or its still-picture fallback) is running and counts how often the picture differs from the sample before.

Usage: restart the kids' PC, and as soon as SSH answers:
  sudo python3 watch_start.py [child's login] [picture.png]
With a picture name it also saves one frame, for the printed guide (guide/starting.png).
It only looks; nothing appears on the child's screen. Its times count from the moment Linux starts: the
firmware and the boot menu come before that and need a stopwatch.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

from PIL import ImageChops, ImageGrab

CHILD = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("KIDS_USER", "user")
PICTURE = sys.argv[2] if len(sys.argv) > 2 else None
PICTURE_AFTER_SECONDS = 10
SAMPLE_SECONDS = 0.3
GIVE_UP_SECONDS = 180


def uptime() -> float:
    with open("/proc/uptime", encoding="ascii") as handle:
        return float(handle.read().split()[0])


def show_is_running() -> bool:
    found = subprocess.run(["pgrep", "-f", "^/usr/bin/python3 /usr/local/bin/kids-start-(animation|splash)$"],
                           capture_output=True, text=True)
    return bool(found.stdout.split())


def main() -> int:
    os.environ["XAUTHORITY"] = f"/home/{CHILD}/.Xauthority"
    previous, samples, moved, pause, longest_pause, first = None, 0, 0, 0, 0, None
    saved, error = False, None
    while show_is_running() and uptime() < GIVE_UP_SECONDS:
        try:
            shot = ImageGrab.grab(xdisplay=":0")
        except Exception as problem:  # usually: the child's session has not started yet
            error = problem
            time.sleep(0.5)
            continue
        first = first if first is not None else uptime()
        if previous is not None:
            samples += 1
            if ImageChops.difference(shot, previous).getbbox():
                moved, pause = moved + 1, 0
            else:
                pause += 1
                longest_pause = max(longest_pause, pause)
        previous = shot
        if PICTURE and not saved and uptime() - first >= PICTURE_AFTER_SECONDS:
            shot.save(PICTURE)
            saved = True
        time.sleep(SAMPLE_SECONDS)
    if first is None and error is not None:
        print(f"the start-up show was running but the screen could not be read: {error!r}")
        return 1
    if first is None:
        print("the start-up show was not running (it shows once per start; restart the PC and run this at once)")
        return 1
    print(f"watched from {first:.0f} s to {uptime():.0f} s after Linux started (firmware and boot menu not counted)")
    if PICTURE:
        print(f"saved one frame to {PICTURE}" if saved else "the show ended before a frame could be saved")
    print(f"{samples} samples, the picture had moved in {moved}; longest pause about "
          f"{longest_pause * SAMPLE_SECONDS:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
