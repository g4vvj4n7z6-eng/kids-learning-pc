"""Checks for one_game.py. Run on the computer: python3 test_one_game.py (plain asserts, no pytest needed)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from one_game import LG_RUN, guarded_text, is_game, launcher_flag, read_launcher

TILE = """[Desktop Entry]
Name=Night Sky
Exec=stellarium -qwindowtitle "%c" %f
DBusActivatable=true
Icon=stellarium

[Desktop Action Window]
Exec=stellarium -f no
"""


def test_guard_rewrites_only_the_main_exec() -> None:
    text = guarded_text(TILE, "/home/user/Desktop/Night Sky.desktop")
    assert f'Exec={LG_RUN} "/home/user/Desktop/Night Sky.desktop" %f\n' in text  # file code passed through
    assert 'X-LG-Exec=stellarium -qwindowtitle "%c" %f' in text
    assert "Exec=stellarium -f no" in text  # the right-click action is left alone
    assert "DBusActivatable" not in text


def test_guard_twice_changes_nothing() -> None:
    once = guarded_text(TILE, "/x.desktop")
    assert guarded_text(once, "/x.desktop") == once


def test_read_launcher_expands_field_codes() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.desktop"
        path.write_text(guarded_text(TILE, str(path)))
        name, command = read_launcher(path)
    assert name == "Night Sky"
    assert command == ["stellarium", "-qwindowtitle", "Night Sky"]


def test_files_fill_the_file_codes() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.desktop"
        path.write_text(guarded_text("[Desktop Entry]\nName=PDF\nExec=xreader %U\n", str(path)))
        _, none = read_launcher(path)
        _, two = read_launcher(path, ("/a b.pdf", "/c.pdf"))
    assert none == ["xreader"]
    assert two == ["xreader", "/a b.pdf", "/c.pdf"]


def test_flags() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.desktop"
        path.write_text("[Desktop Entry]\nName=X\nX-LG-NotGame=true\n")
        assert launcher_flag(path, "X-LG-NotGame")
        assert not launcher_flag(path, "X-LG-ForceClose")


def test_games_and_non_games() -> None:
    assert is_game(["/usr/bin/flatpak", "run", "org.kde.gcompris", "--launch", "balancebox"])
    assert is_game(["supertuxkart"])
    assert not is_game(["firefox", "--new-window", "https://pbskids.org/"])
    assert not is_game(["/usr/local/bin/library-open", "ted_mul_kids"])
    assert not is_game(["qalculate-gtk"])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
