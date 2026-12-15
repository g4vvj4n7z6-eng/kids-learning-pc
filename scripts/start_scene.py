"""Where everything is at a given moment of the start-up animation. No drawing here, so it can be tested.

Coordinates are for a 1920x1080 screen. Each function returns (picture name, x, y, opacity) tuples, or a
single number, for time `t` in seconds since the animation began.
"""
from __future__ import annotations

import math

WIDTH, HEIGHT = 1920, 1080
# How long the animation usually runs: from the X server starting (about 10 s after Linux starts) to the
# desktop being ready. The walkers pace themselves by it.
EXPECTED_SECONDS = 35.0
WAITING_LIMIT = 0.92      # the walkers stop just short of the flag until the desktop really is ready
FINALE_SECONDS = 2.4      # the dash to the flag and the party once the desktop is ready

Placed = tuple[str, float, float, float]


def walker_progress(t: float, ready_at: float | None) -> float:
    """0 at the start of the path, 1 at the flag. Never reaches the flag before the desktop is ready."""
    waiting = WAITING_LIMIT * (1 - math.exp(-2.2 * min(t, ready_at if ready_at is not None else t)
                                            / EXPECTED_SECONDS)) / (1 - math.exp(-2.2))
    waiting = min(waiting, WAITING_LIMIT)
    if ready_at is None or t <= ready_at:
        return waiting
    dash = min((t - ready_at) / (FINALE_SECONDS * 0.45), 1.0)
    return waiting + (1.0 - waiting) * dash


def is_finished(t: float, ready_at: float | None, limit: float) -> bool:
    return t >= limit or (ready_at is not None and t >= ready_at + FINALE_SECONDS)


def letter_lift(index: int, t: float) -> float:
    """How far a title letter is lifted: a wave running through the word."""
    return 20 * math.sin(t * 3.6 - index * 0.55)


def walkers(t: float, ready_at: float | None, track: dict) -> list[Placed]:
    x = track["x0"] + (track["x1"] - track["x0"]) * walker_progress(t, ready_at)
    hop = abs(math.sin(t * 7.0)) * 26
    chick_hop = abs(math.sin(t * 7.0 + 1.2)) * 18
    return [("chick", x - 110, track["y"] - 50 - chick_hop, 1.0),
            ("penguin", x - 20, track["y"] - 84 - hop, 1.0)]


def rocket(t: float) -> list[Placed]:
    lap = 9.0
    part = (t % lap) / lap
    height = 150 + 60 * (int(t // lap) % 3)
    x = -180 + (WIDTH + 360) * part
    y = height + 70 * math.sin(part * math.tau * 1.5)
    trail = [("sparkles", x - 70 - 60 * step, y + 60 + 10 * math.sin(t * 9 + step), 0.8 - 0.25 * step)
             for step in range(3)]
    return trail + [("rocket", x, y, 1.0)]


def balloons(t: float) -> list[Placed]:
    placed = []
    for index in range(5):
        climb = 13.0 + index * 1.7
        part = ((t + index * 3.1) % climb) / climb
        x = 170 + index * 395 + 45 * math.sin(t * 0.9 + index * 2)
        placed.append(("balloon", x, HEIGHT + 60 - (HEIGHT + 260) * part, 0.95))
    return placed


def clouds(t: float) -> list[Placed]:
    return [("cloud", (200 + 34 * t) % (WIDTH + 300) - 200, 120, 0.55),
            ("cloud", (1200 + 22 * t) % (WIDTH + 300) - 200, 330, 0.4)]


def butterflies(t: float) -> list[Placed]:
    return [("butterfly", 420 + 260 * math.sin(t * 0.7), 700 + 90 * math.sin(t * 1.9), 1.0),
            ("butterfly", 1400 + 230 * math.sin(t * 0.6 + 2), 660 + 80 * math.sin(t * 1.6 + 1), 1.0)]


def twinkles(t: float) -> list[Placed]:
    spots = [(130, 90), (420, 190), (700, 70), (980, 150), (1250, 60), (1500, 230), (1780, 380), (90, 420),
             (330, 610), (1100, 640), (1560, 600), (820, 380)]
    return [("star", x, y, 0.25 + 0.75 * (0.5 + 0.5 * math.sin(t * 2.4 + index * 1.7)))
            for index, (x, y) in enumerate(spots)]


def party(t: float, ready_at: float | None) -> list[Placed]:
    """Party poppers either side of the flag once the walkers have arrived."""
    if ready_at is None or t < ready_at + FINALE_SECONDS * 0.45:
        return []
    age = t - ready_at - FINALE_SECONDS * 0.45
    lift = 60 * abs(math.sin(age * 6))
    return [("party", 1480, 700 - lift, 1.0), ("party", 1700, 690 - lift * 0.8, 1.0)]


def everything(t: float, ready_at: float | None, track: dict) -> list[Placed]:
    """All moving pictures, back to front."""
    return (clouds(t) + twinkles(t) + balloons(t) + rocket(t) + butterflies(t)
            + walkers(t, ready_at, track) + party(t, ready_at))
