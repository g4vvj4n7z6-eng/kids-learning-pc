"""Tests for the start-up animation's timing and positions."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import start_scene as scene  # noqa: E402

TRACK = {"y": 930, "x0": 250, "x1": 1640}


def test_walkers_start_at_the_beginning_of_the_path():
    assert scene.walker_progress(0, None) == 0


def test_walkers_never_reach_the_flag_while_the_desktop_is_not_ready():
    for seconds in (10, 40, 90, 119):
        assert scene.walker_progress(seconds, None) <= scene.WAITING_LIMIT


def test_walkers_keep_moving_forward_while_waiting():
    steps = [scene.walker_progress(seconds, None) for seconds in range(0, int(scene.EXPECTED_SECONDS) + 1, 5)]

    assert steps == sorted(steps)
    assert steps[-1] > 0.85, "after the usual start time they are most of the way there"


def test_walkers_dash_to_the_flag_once_the_desktop_is_ready():
    ready_at = 30.0

    assert scene.walker_progress(ready_at + scene.FINALE_SECONDS, ready_at) == 1.0
    assert scene.walker_progress(ready_at + 0.2, ready_at) > scene.walker_progress(ready_at, ready_at)


def test_walkers_do_not_jump_backwards_when_the_desktop_becomes_ready():
    ready_at = 12.0

    assert scene.walker_progress(ready_at + 0.01, ready_at) >= scene.walker_progress(ready_at, None)


def test_it_ends_after_the_finale_or_at_the_hard_limit_whichever_comes_first():
    assert scene.is_finished(35.0, 30.0, 120) is True
    assert scene.is_finished(31.0, 30.0, 120) is False
    assert scene.is_finished(119.0, None, 120) is False
    assert scene.is_finished(120.0, None, 120) is True, "it must never keep covering the screen"


def test_party_starts_only_after_the_walkers_arrive():
    assert scene.party(50.0, None) == []
    assert scene.party(30.5, 30.0) == []
    assert len(scene.party(30.0 + scene.FINALE_SECONDS * 0.6, 30.0)) == 2


def test_walkers_and_title_stay_on_the_screen():
    for tenth in range(0, 600):
        t = tenth / 10
        for name, x, y, opacity in scene.walkers(t, None, TRACK):
            assert 0 <= x <= scene.WIDTH and 0 <= y <= scene.HEIGHT, (name, t)
            assert opacity == 1.0
        assert abs(scene.letter_lift(3, t)) <= 20


def test_every_picture_has_a_usable_opacity():
    for t in (0.0, 7.3, 21.9, 44.4):
        for name, _x, _y, opacity in scene.everything(t, None, TRACK):
            assert 0.0 <= opacity <= 1.0, name


def test_only_known_pictures_are_used():
    known = {"penguin", "chick", "rocket", "balloon", "star", "sparkles", "cloud", "butterfly", "party"}

    used = {name for name, *_ in scene.everything(31.5, 30.0, TRACK)}

    assert used <= known
