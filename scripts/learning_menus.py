"""Builds the learning menu on the computer: one folder per subject, every game and lesson sorted into it.

Runs on the computer as `user`: python3 learning_menus.py   (`--undo` removes everything it made)
The entries come from menu_data/games.json (built by menu_data/build_menu_data.py). Each entry names its folder,
who it suits, one line on what it is, and how to start it:
  activity  a GCompris activity, opened directly (`--launch`) so a young child doesn't have to find it
  app       a system .desktop file whose Exec and Icon are copied
  flatpak   a Flathub app id (looked up in either Flatpak installation)
  pkg       an Ubuntu package (its .desktop file is found with dpkg -L)
  command   a command line of our own, with icon
Entries whose program isn't installed are skipped and listed, so one missing game never breaks the menu.
"""
from __future__ import annotations

import configparser
import json
import pathlib
import shlex
import subprocess
import sys
from dataclasses import dataclass
from xml.sax.saxutils import escape

from one_game import guarded_text  # every launcher goes through lg-run: one game at a time

HOME = pathlib.Path.home()
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "menu_data/games.json"
APPS = HOME / ".local/share/applications"
DIRECTORIES = HOME / ".local/share/desktop-directories"
MENU_FILE = HOME / ".config/menus/cinnamon-applications-merged/learning-games.menu"
PREFIX = "lg-"
FLATPAK_ROOTS = (pathlib.Path("/media/Media/Flatpak/exports/share"), pathlib.Path("/var/lib/flatpak/exports/share"))
SYSTEM_APPS = (pathlib.Path("/usr/share/applications"),) + tuple(root / "applications" for root in FLATPAK_ROOTS)
GCOMPRIS = "/usr/bin/flatpak run org.kde.gcompris --launch {activity}"
KIDS_FILE = HERE / "kids.json"  # who each entry suits: {"Y": "For Asha (age 7)", "O": "For Ravi (age 11)", ...}
DEFAULT_WHO = {"Y": "For the younger child", "O": "For the older child", "B": "For both children"}
WHO = {**DEFAULT_WHO, **(json.loads(KIDS_FILE.read_text(encoding="utf-8")) if KIDS_FILE.exists() else {})}
# Mint's own catch-all folders; every game in them is also in a subject folder, so they only add duplicates.
HIDDEN_DEFAULT_FOLDERS = ("Games", "Education", "Science")


@dataclass(frozen=True)
class Folder:
    key: str
    name: str
    icon: str
    comment: str


FOLDERS = (
    Folder("little", "Little Kids (age 4-7)", "face-smile", "First mouse and keyboard games, colours and shapes"),
    Folder("count", "Maths: Counting & Numbers", "accessories-calculator", "Counting, number order, money and time"),
    Folder("arith", "Maths: Sums & Tables", "accessories-calculator", "Adding, taking away, times tables"),
    Folder("mathplus", "Maths: Fractions, Geometry & Graphs", "accessories-calculator",
           "Fractions, decimals, geometry, algebra and graphs"),
    Folder("simmath", "Maths Simulations", "accessories-calculator", "PhET maths simulations, offline"),
    Folder("logic", "Logic Puzzles", "applications-games", "Number and logic puzzles"),
    Folder("shapes", "Shape & Picture Puzzles", "applications-games", "Jigsaws, tangrams, sliding and matching"),
    Folder("memory", "Memory Games", "preferences-desktop-accessibility", "Games that train memory"),
    Folder("reading", "Reading & Letters", "accessories-dictionary", "Alphabet, letter sounds and first reading"),
    Folder("words", "Words & Spelling", "accessories-dictionary", "Spelling, vocabulary and word games"),
    Folder("typing", "Typing", "input-keyboard", "Learn to touch type"),
    Folder("physics", "Science: Physics & Experiments", "applications-science",
           "Forces, light, electricity and experiments"),
    Folder("simphys", "Science Simulations: Physics", "applications-science", "PhET physics simulations, offline"),
    Folder("chembio", "Science: Chemistry & Biology", "applications-science", "Elements, molecules, animals and plants"),
    Folder("simchem", "Science Simulations: Chemistry & Biology", "applications-science",
           "PhET chemistry and biology simulations, offline"),
    Folder("space", "Space & Astronomy", "applications-science", "Stars, planets and spaceflight"),
    Folder("geo", "Geography & Maps", "applications-science", "Maps, countries, capitals and flags"),
    Folder("history", "History & Civilisations", "applications-games", "Build empires and learn history"),
    Folder("build", "Building & Simulation", "applications-games", "Cities, transport, factories and sandboxes"),
    Folder("strategy", "Strategy Games", "applications-games", "Plan ahead to win"),
    Folder("coding", "Coding & Robots", "applications-development", "Learn to program"),
    Folder("music", "Music", "applications-multimedia", "Play, compose and train your ear"),
    Folder("art", "Art & Animation", "applications-graphics", "Draw, paint and animate"),
    Folder("board", "Board & Card Games", "applications-games", "Chess, Go, card games and more"),
    Folder("racing", "Racing & Sports", "applications-games", "Racing, golf, pool and ball games"),
    Folder("adventure", "Platform & Adventure", "applications-games", "Run, jump and explore"),
    Folder("arcade", "Arcade Games", "applications-games", "Quick fun arcade games"),
    Folder("library", "Offline Library", "accessories-dictionary", "Encyclopedias, books and video lessons, no internet"),
    Folder("school", "School Videos", "video-x-generic", "State-board lesson videos, no internet"),
    Folder("web", "Learning Websites (online)", "web-browser", "Good learning sites; these need the internet"),
)


def exec_word(word: str) -> str:
    return f'"{word}"' if " " in word else word


def expand_field_codes(exec_line: str, title: str) -> str:
    """%c becomes the title (KDE apps pass it to -qwindowtitle); file/URL/icon codes are dropped.

    Dropping %c too would leave `-qwindowtitle -qwindowicon step`, and Step then opens "step" as a file.
    """
    words = []
    for word in shlex.split(exec_line):
        if word == "%c":
            words.append(title)
        elif not (word.startswith("%") and len(word) == 2):
            words.append(word)
    return " ".join(exec_word(word) for word in words)


def read_entry(path: pathlib.Path) -> configparser.SectionProxy:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    with open(path, encoding="utf-8", errors="replace") as handle:  # a few old games aren't UTF-8
        parser.read_file(handle)
    return parser["Desktop Entry"]


def from_desktop_file(path: pathlib.Path, title: str) -> dict[str, str]:
    entry = read_entry(path)
    return {"Exec": expand_field_codes(entry["Exec"], title), "Icon": entry.get("Icon", "applications-games")}


def find_app(file_name: str) -> pathlib.Path | None:
    return next((folder / file_name for folder in SYSTEM_APPS if (folder / file_name).exists()), None)


def flatpak_icon(app_id: str, fallback: str) -> str:
    """An absolute icon path, so icons show before the next login adds the new Flatpak folder to the search path."""
    for root in FLATPAK_ROOTS:
        icons = root / "icons/hicolor"
        for size in ("scalable", "512x512", "256x256", "128x128", "64x64", "48x48"):
            for ext in ("svg", "png"):
                path = icons / size / "apps" / f"{app_id}.{ext}"
                if path.exists():
                    return str(path)
    return fallback


def package_desktop_file(pkg: str) -> pathlib.Path | None:
    listing = subprocess.run(["dpkg", "-L", pkg], capture_output=True, text=True)
    files = [pathlib.Path(line) for line in listing.stdout.splitlines()
             if line.startswith("/usr/share/applications/") and line.endswith(".desktop")]
    files = [f for f in files if read_entry(f).get("NoDisplay", "false") != "true"]
    if not files:
        return None
    return next((f for f in files if pkg in f.stem.lower()), files[0])


def source_for(game: dict) -> dict[str, str] | None:
    if "activity" in game:
        return {"Exec": GCOMPRIS.format(activity=game["activity"]), "Icon": "org.kde.gcompris"}
    if "command" in game:
        return {"Exec": game["command"].strip(), "Icon": game["icon"]}
    if "flatpak" in game:
        path = find_app(game["flatpak"] + ".desktop")
        if not path:
            return None
        source = from_desktop_file(path, game["name"])
        return {**source, "Icon": flatpak_icon(game["flatpak"], source["Icon"])}
    path = find_app(game["app"]) if "app" in game else package_desktop_file(game["pkg"])
    return from_desktop_file(path, game["name"]) if path else None


def launcher(game: dict, source: dict[str, str]) -> str:
    return "\n".join([
        "[Desktop Entry]", "Type=Application", f"Name={game['name']}", f"Comment={WHO[game['who']]}. {game['what']}",
        f"Exec={source['Exec']}", f"Icon={source['Icon']}", "Terminal=false",
        f"Categories=X-Learning-{game['cat']};",
        *(["X-LG-ForceClose=true"] if game.get("force_close") else []), "",
    ])


def menu_xml() -> str:
    menus = "".join(
        f"  <Menu>\n    <Name>{escape(f.name)}</Name>\n    <Directory>{PREFIX}{f.key}.directory</Directory>\n"
        f"    <Include><Category>X-Learning-{f.key}</Category></Include>\n  </Menu>\n"
        for f in FOLDERS)
    hidden = "".join(f"  <Menu>\n    <Name>{name}</Name>\n    <Deleted/>\n  </Menu>\n" for name in HIDDEN_DEFAULT_FOLDERS)
    return ('<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN"\n'
            ' "http://www.freedesktop.org/standards/menu-spec/menu-1.0.dtd">\n'
            f"<Menu>\n  <Name>Applications</Name>\n{menus}{hidden}</Menu>\n")


def slug(name: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")


def remove_previous() -> None:
    for folder in (APPS, DIRECTORIES):
        for path in folder.glob(f"{PREFIX}*"):
            path.unlink()
    MENU_FILE.unlink(missing_ok=True)


def main() -> None:
    if "--undo" in sys.argv:
        remove_previous()
        print("removed the learning menus")
        return
    # check the data first, so a bad list never leaves the children with an empty menu
    games = json.loads(DATA.read_text(encoding="utf-8"))
    state = WHO.get("state", "State")  # lesson folders are named "Std N - <state> (DIKSHA)"
    games = [{k: v.replace("{STATE}", state) if isinstance(v, str) else v for k, v in g.items()} for g in games]
    known = {f.key for f in FOLDERS}
    bad = [g["name"] for g in games if g["cat"] not in known]
    if bad:
        raise SystemExit(f"unknown folder for: {bad}")
    names = [slug(g["name"]) for g in games]
    if len(set(names)) != len(names):
        raise SystemExit("two games share a name: " + ", ".join({n for n in names if names.count(n) > 1}))
    remove_previous()
    for folder in (APPS, DIRECTORIES, MENU_FILE.parent):
        folder.mkdir(parents=True, exist_ok=True)
    made, skipped = {}, []
    for game, name in zip(games, names):
        try:
            source = source_for(game)
        except (OSError, KeyError, ValueError, configparser.Error) as error:
            print(f"  {game['name']}: unreadable launcher ({error})")
            source = None
        if source is None:
            skipped.append(game["name"])
            continue
        path = APPS / f"{PREFIX}{name}.desktop"
        path.write_text(guarded_text(launcher(game, source), str(path)), encoding="utf-8")
        made[game["cat"]] = made.get(game["cat"], 0) + 1
    for folder in FOLDERS:
        (DIRECTORIES / f"{PREFIX}{folder.key}.directory").write_text(
            f"[Desktop Entry]\nType=Directory\nName={folder.name}\nComment={folder.comment}\nIcon={folder.icon}\n",
            encoding="utf-8")
    MENU_FILE.write_text(menu_xml(), encoding="utf-8")
    print(f"{sum(made.values())} entries:", ", ".join(f"{f.name} {made.get(f.key, 0)}" for f in FOLDERS))
    if skipped:
        print(f"skipped {len(skipped)} (not installed):", ", ".join(skipped))


if __name__ == "__main__":
    main()
