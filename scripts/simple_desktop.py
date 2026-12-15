"""Rebuild the computer's desktop as a plainly worded starting screen.

Four subject boxes (no names, no instruction cards), each column headed by what is in it.
Every icon is renamed to say what it does. Launchers are built from a library of the first desktop's
launchers or from learning-menu entries, so nothing is uninstalled.
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import time
from typing import NamedTuple

from PIL import Image, ImageDraw, ImageFont

from one_game import guarded_text  # every tile goes through lg-run: one game at a time

HOME = os.path.expanduser("~")
DESK = f"{HOME}/Desktop"
LIBRARY = f"{HOME}/setup/launcher-library"
MENU_APPS = f"{HOME}/.local/share/applications"
WALLPAPER_SRC = "/usr/share/backgrounds/linuxmint-wallpapers/jbaer_wave.jpg"
WALLPAPER_OUT = f"{HOME}/Pictures/desktop-groups.png"
NEMO_METADATA = f"{HOME}/.config/nemo/desktop-metadata"

# The screen is designed at 1920x1080, and the picture is locked to that size (install_display_lock.sh): at any
# other size Nemo re-flows the tiles away from their boxes. SCALE re-lays the whole screen for another locked
# size: 2/3 gives 1280x720, with Nemo's desktop grid at icon size "small". At 2/3 also set the text scaling
# factor, the panel height, the dock icon size, the cursor size and the menu sizes to 2/3 of their values.
# Re-running this script puts shuffled tiles back.
SCALE = 1
SCREEN_W, SCREEN_H = round(1920 * SCALE), round(1080 * SCALE)
TOP_PANEL_H = round(30 * SCALE)
NEMO_ZOOM = 3 if SCALE == 1 else 2  # NemoZoomLevel: 3 = standard (48 px icons), 2 = small (32 px)

# Nemo desktop grid, measured from a screenshot of the reference machine at 1080p.
GRID_X0, GRID_Y0 = 91 * SCALE, 38 * SCALE
COL_PITCH, ROW_PITCH = 130 * SCALE, 100 * SCALE
ICON_SIZE = round(48 * SCALE)
CELL_HALF_W = 65 * SCALE
LABEL_DEPTH = 95 * SCALE

FIRST_ICON_ROW = 1
PANEL_TOP = round(44 * SCALE)
PANEL_PAD = round(12 * SCALE)
PANEL_RADIUS = round(26 * SCALE)
TITLE_Y = round(80 * SCALE)
SUBTITLE_Y = round(108 * SCALE)
HEADING_Y = round(143 * SCALE)
TITLE_FONT_PX = round(30 * SCALE)
SUBTITLE_FONT_PX = round(16 * SCALE)
HEADING_FONT_PX = round(15 * SCALE)
HEADING_PILL_HALF_W = round(58 * SCALE)
HEADING_PILL_HALF_H = round(13 * SCALE)

ONLINE_NOTE = "needs internet"

WHITE = (255, 255, 255, 240)
PANEL_FILL = (255, 255, 255, 34)
ONLINE_PANEL_FILL = (255, 190, 90, 46)
PANEL_OUTLINE = (255, 255, 255, 90)
ONLINE_NOTE_COLOUR = (255, 214, 140, 245)
HEADING_PILL_FILL = (255, 255, 255, 52)


class Item(NamedTuple):
    label: str   # what the child sees under the icon
    source: str  # name of the launcher in the library to build it from


class Column(NamedTuple):
    heading: str
    items: tuple[Item, ...]


class Group(NamedTuple):
    title: str
    subtitle: str
    first_col: int
    columns: tuple[Column, ...]


class ColumnArt(NamedTuple):
    heading: str
    centre_x: int
    bottom_y: int


class Panel(NamedTuple):
    title: str
    subtitle: str
    x1: int
    y1: int
    x2: int
    y2: int
    columns: tuple[ColumnArt, ...]


# Parent's request: "add as much as possible, remove the names of the children and the instructions".
# Four subject boxes, 8 icons per column (rows 1-8 sit above the dock). A source is either a launcher kept
# in the library from the first desktop, or "lg:<menu name>" for an entry of the learning menu, which has
# passed the open-and-close hang test. 88 icons.
GROUPS = (
    Group("School & Maths", "", 0, (
        Column("School", (
            Item("Learning Games", "GCompris"),
            Item("School Lessons", "Balbharati"),
            Item("Std 1 Videos", "lg:Std 1 Videos"),
            Item("Std 2 Videos", "lg:Std 2 Videos"),
            Item("Std 7 Videos", "Std 7 Videos"),
            Item("Std 8 Videos", "lg:Std 8 Videos"),
            Item("How to Study", "Study Guide"),
            Item("India Quiz", "India Quiz"),
        )),
        Column("Maths", (
            Item("Maths Game", "Tux Math"),
            Item("Fractions", "KBruch"),
            Item("Abacus", "lg:Abacus"),
            Item("Tell the Time", "lg:Tell the Time"),
            Item("Money", "lg:Money"),
            Item("Factor Muncher", "lg:Factor Muncher"),
            Item("Graphs & Geometry", "GeoGebra"),
            Item("Calculator", "Qalculate!"),
        )),
        Column("Words", (
            Item("Letters", "KLettres"),
            Item("Typing Game", "Tux Typing"),
            Item("Typing Tutor", "KTouch"),
            Item("Word Jumble", "Kanagram"),
            Item("Hangman", "KHangMan"),
            Item("Spelling Bee", "lg:Spelling Bee"),
            Item("Crosswords", "lg:Crosswords"),
            Item("Dictionary", "lg:Dictionary (offline)"),
        )),
    )),
    Group("Science & World", "", 4, (
        Column("Science", (
            Item("Night Sky", "Stellarium"),
            Item("Solar System", "lg:Solar System Explorer"),
            Item("Periodic Table", "Kalzium"),
            Item("Molecule Puzzle", "KAtomic"),
            Item("Physics Lab", "Step"),
            Item("Powder Toy", "lg:Powder Toy"),
            Item("Science Sims", "lg:Science Sims (offline)"),
            Item("Farm Animals", "lg:Explore farm animals"),
        )),
        Column("World & books", (
            Item("Map Quiz", "KGeography"),
            Item("World Map", "lg:World Map (offline)"),
            Item("World Globe", "lg:World Globe"),
            Item("TED Kids", "lg:TED Talks: Kids"),
            Item("Space Pictures", "lg:Space Picture of the Day"),
            Item("Wikipedia", "lg:Simple Wikipedia"),
            Item("Picture Books", "lg:Picture Story Books"),
            Item("Library", "lg:Library Home"),
        )),
    )),
    Group("Create & Play", "", 7, (
        Column("Create", (
            Item("Drawing", "Tux Paint"),
            Item("Painting", "lg:Krita Painting"),
            Item("Cartoons", "lg:Animation Studio"),
            Item("Dress-up", "Potato Guy"),
            Item("Coding", "Scratch"),
            Item("Coding Puzzles", "lg:Blockly Games"),
            Item("Piano", "Piano Booster"),
            Item("Block World", "lg:Block World: Classic"),
        )),
        Column("Puzzles", (
            Item("Sudoku", "Sudoku"),
            Item("Brain Teasers", "gbrainy"),
            Item("Memory Game", "Blinken"),
            Item("Jigsaw", "lg:Jigsaw Puzzle"),
            Item("Tangram", "lg:Tangram Shapes"),
            Item("2048", "lg:2048"),
            Item("Mahjong", "Mahjong"),
            Item("Hex-a-Hop", "lg:Hex-a-Hop"),
        )),
        Column("Board & cards", (
            Item("Chess", "Chess"),
            Item("Four in a Row", "KFourInLine"),
            Item("Dots & Boxes", "KSquares"),
            Item("Checkers", "lg:Checkers"),
            Item("Mancala", "lg:Mancala"),
            Item("Go", "lg:Go"),
            Item("Solitaire", "lg:Aisleriot Solitaire"),
            Item("Mines", "lg:Minesweeper"),
        )),
        Column("Action", (
            Item("Kart Racing", "TuxKart"),
            Item("Mini Golf", "Neverputt"),
            Item("Bubble Shooter", "Bubble"),
            Item("Snake", "Nibbles"),
            Item("SuperTux", "lg:SuperTux"),
            Item("Tux Racer", "lg:Tux Racer"),
            Item("Pingus", "lg:Pingus"),
            Item("Football", "lg:Tux Football"),
        )),
    )),
    Group("Online", ONLINE_NOTE, 12, (
        Column("Learn", (
            Item("SSC Lessons Online", "SSC DIKSHA"),
            Item("SSC Solutions", "SSC Solutions"),
            Item("Wikipedia Online", "Wiki"),
            Item("Science Sims Online", "PhET Simulations"),
            Item("Dictionary Online", "Dictionary"),
            Item("Code.org", "Code.org"),
            Item("Typing.com", "Typing.com"),
        )),
        Column("Fun", (
            Item("Story Books", "StoryWeaver"),
            Item("Reading Games", "Starfall"),
            Item("PBS Kids", "PBS Kids"),
            Item("Animals", "Nat Geo Kids"),
            Item("Space", "NASA Kids"),
            Item("Scratch Online", "Scratch Web"),
        )),
    )),
)


def save_library() -> None:
    """Keep a copy of every launcher currently on the desktop (first run only)."""
    if os.path.isdir(LIBRARY):
        return
    os.makedirs(LIBRARY)
    for path in glob.glob(f"{DESK}/*.desktop"):
        shutil.copy2(path, LIBRARY)


def menu_slug(name: str) -> str:
    """Same rule as learning_menus.slug: the menu entry 'Tux Racer' is lg-tux-racer.desktop."""
    return "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")


def source_path(item: Item) -> str:
    if item.source.startswith("lg:"):
        return f"{MENU_APPS}/lg-{menu_slug(item.source[3:])}.desktop"
    return f"{LIBRARY}/{item.source}.desktop"


def build_launcher(item: Item) -> str:
    source = source_path(item)
    if not os.path.exists(source):
        raise SystemExit(f"no launcher for: {item.source} ({source})")
    with open(source, encoding="utf-8", errors="replace") as handle:
        lines = handle.read().splitlines()
    kept = [line for line in lines if not line.startswith(("Name=", "Name["))]
    header = kept.index("[Desktop Entry]") + 1
    kept.insert(header, f"Name={item.label}")
    destination = f"{DESK}/{item.label}.desktop"
    with open(destination, "w", encoding="utf-8") as handle:
        handle.write(guarded_text("\n".join(kept) + "\n", destination))
    os.chmod(destination, 0o755)
    return destination


def rebuild_launchers() -> None:
    missing = [item.source for group in GROUPS for column in group.columns for item in column.items
               if not os.path.exists(source_path(item))]
    if missing:  # check first, so a typo never leaves the children with an empty desktop
        raise SystemExit(f"no launcher for: {missing}")
    for path in glob.glob(f"{DESK}/*.desktop"):
        os.remove(path)
    for group in GROUPS:
        for column in group.columns:
            for item in column.items:
                build_launcher(item)


def stored_position(col: int, row: int) -> tuple[int, int]:
    return round(GRID_X0 + col * COL_PITCH), round(GRID_Y0 + row * ROW_PITCH)


def column_centre_x(col: int) -> int:
    return round(GRID_X0 + ICON_SIZE / 2 + col * COL_PITCH)


def row_bottom_y(row: int) -> int:
    return round(TOP_PANEL_H + GRID_Y0 + row * ROW_PITCH + LABEL_DEPTH)


def compute_layout() -> tuple[dict[str, tuple[int, int]], list[Panel]]:
    positions: dict[str, tuple[int, int]] = {}
    panels: list[Panel] = []
    for group in GROUPS:
        art = []
        for offset, column in enumerate(group.columns):
            col = group.first_col + offset
            for row, item in enumerate(column.items):
                positions[f"{item.label}.desktop"] = stored_position(col, FIRST_ICON_ROW + row)
            last_row = FIRST_ICON_ROW + len(column.items) - 1
            art.append(ColumnArt(column.heading, column_centre_x(col), row_bottom_y(last_row)))
        last_col = group.first_col + len(group.columns) - 1
        panels.append(
            Panel(
                group.title,
                group.subtitle,
                round(column_centre_x(group.first_col) - CELL_HALF_W - PANEL_PAD),
                PANEL_TOP,
                round(column_centre_x(last_col) + CELL_HALF_W + PANEL_PAD),
                max(column.bottom_y for column in art) + PANEL_PAD,
                tuple(art),
            )
        )
    return positions, panels


def load_font(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    font_file = subprocess.run(
        ["fc-match", "-f", "%{file}", f"Inter:{weight}"], capture_output=True, text=True
    ).stdout
    return ImageFont.truetype(font_file, size)


def draw_panel(draw: ImageDraw.ImageDraw, panel: Panel, fonts: dict[str, ImageFont.FreeTypeFont]) -> None:
    is_online = panel.subtitle == ONLINE_NOTE
    centre_x = (panel.x1 + panel.x2) // 2
    draw.rounded_rectangle(
        (panel.x1, panel.y1, panel.x2, panel.y2), radius=PANEL_RADIUS,
        fill=ONLINE_PANEL_FILL if is_online else PANEL_FILL,
        outline=PANEL_OUTLINE, width=1,
    )
    title_y = TITLE_Y if panel.subtitle else (TITLE_Y + SUBTITLE_Y) // 2
    draw.text((centre_x, title_y), panel.title, font=fonts["title"], fill=WHITE, anchor="mm")
    if panel.subtitle:
        draw.text((centre_x, SUBTITLE_Y), panel.subtitle, font=fonts["note"],
                  fill=ONLINE_NOTE_COLOUR, anchor="mm")
    for column in panel.columns:
        draw.rounded_rectangle(
            (column.centre_x - HEADING_PILL_HALF_W, HEADING_Y - HEADING_PILL_HALF_H,
             column.centre_x + HEADING_PILL_HALF_W, HEADING_Y + HEADING_PILL_HALF_H),
            radius=HEADING_PILL_HALF_H, fill=HEADING_PILL_FILL,
        )
        draw.text((column.centre_x, HEADING_Y), column.heading, font=fonts["heading"],
                  fill=WHITE, anchor="mm")


def render_wallpaper(panels: list[Panel]) -> None:
    source = Image.open(WALLPAPER_SRC).convert("RGB")
    scale = max(SCREEN_W / source.width, SCREEN_H / source.height)
    source = source.resize(
        (round(source.width * scale), round(source.height * scale)), Image.LANCZOS
    )
    crop_left = (source.width - SCREEN_W) // 2
    crop_top = (source.height - SCREEN_H) // 2
    base = source.crop(
        (crop_left, crop_top, crop_left + SCREEN_W, crop_top + SCREEN_H)
    ).convert("RGBA")

    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    fonts = {
        "title": load_font(TITLE_FONT_PX),
        "note": load_font(SUBTITLE_FONT_PX),
        "heading": load_font(HEADING_FONT_PX),
    }
    for panel in panels:
        draw_panel(draw, panel, fonts)

    Image.alpha_composite(base, overlay).convert("RGB").save(WALLPAPER_OUT)
    background = ["gsettings", "set", "org.cinnamon.desktop.background"]
    subprocess.run(background + ["picture-uri", f"file://{WALLPAPER_SRC}"])
    subprocess.run(background + ["picture-uri", f"file://{WALLPAPER_OUT}"])
    subprocess.run(background + ["picture-options", "scaled"])


def gio_set(path: str, attribute: str, value: str) -> None:
    subprocess.run(["gio", "set", path, attribute, value], capture_output=True)


def apply_icon_positions(positions: dict[str, tuple[int, int]]) -> None:
    nemo_desktop = ["gsettings", "set", "org.nemo.desktop"]
    # Hide desktop icons while writing, so the running desktop cannot overwrite the layout.
    subprocess.run(nemo_desktop + ["show-desktop-icons", "false"])
    subprocess.run(nemo_desktop + ["volumes-visible", "false"])
    time.sleep(3)
    layout_stamp = int(time.time())
    icon_stamp = layout_stamp + 1  # must not be older than the layout stamp

    for filename, (x, y) in positions.items():
        path = f"{DESK}/{filename}"
        gio_set(path, "metadata::nemo-icon-position", f"{x},{y}")
        gio_set(path, "metadata::nemo-icon-position-timestamp", str(icon_stamp))
        gio_set(path, "metadata::monitor", "0")
        gio_set(path, "metadata::icon-scale", "1")
        gio_set(path, "metadata::trusted", "true")

    lines = [
        "[desktop-monitor-0]",
        "nemo-icon-view-keep-aligned=true",
        "nemo-icon-view-auto-layout=false",
        f"nemo-icon-view-zoom-level={NEMO_ZOOM}",
        f"nemo-icon-view-layout-timestamp={layout_stamp}",
        "",
    ]
    with open(NEMO_METADATA, "w") as handle:
        handle.write("\n".join(lines))

    subprocess.run(nemo_desktop + ["show-desktop-icons", "true"])
    time.sleep(6)


def main() -> None:
    save_library()
    rebuild_launchers()
    positions, panels = compute_layout()
    render_wallpaper(panels)
    apply_icon_positions(positions)
    print(f"{len(positions)} icons in {len(panels)} panels;",
          f"{len(glob.glob(LIBRARY + '/*.desktop'))} launchers kept in the library")


if __name__ == "__main__":
    main()
