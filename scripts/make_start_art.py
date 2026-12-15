#!/usr/bin/python3
"""Draw the pictures for the start-up animation (kids-start-animation): a night-sky background and the
little characters, taken from the colour emoji font every Mint has.

Usage (on the kids' PC): sudo python3 make_start_art.py [/usr/local/share/kids-pc/start]
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1920, 1080
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
EMOJI_NATIVE_PX = 109  # the only size this bitmap font holds
TITLE = "Starting up"
TITLE_PX = 150
TITLE_Y = 250
# name: (character, height in pixels on a 1080-line screen)
CHARACTERS = {
    "penguin": (chr(0x1F427), 120),
    "chick": (chr(0x1F425), 84),
    "rocket": (chr(0x1F680), 130),
    "balloon": (chr(0x1F388), 110),
    "star": (chr(0x2B50), 44),
    "sparkles": (chr(0x2728), 56),
    "cloud": (chr(0x2601) + chr(0xFE0F), 150),
    "butterfly": (chr(0x1F98B), 70),
    "party": (chr(0x1F389), 170),
    "moon": (chr(0x1F319), 170),
    "flag": (chr(0x1F3C1), 120),
}
LETTER_COLOURS = [(255, 214, 102), (255, 159, 128), (255, 138, 189), (196, 160, 255), (132, 190, 255),
                  (120, 226, 210), (170, 235, 130)]
TRACK_Y, TRACK_X0, TRACK_X1 = 930, 250, 1640


def text_font(size: int) -> ImageFont.FreeTypeFont:
    found = subprocess.run(["fc-match", "-f", "%{file}", "Inter:bold"], capture_output=True, text=True).stdout
    return ImageFont.truetype(found, size)


def character(symbol: str, height: int) -> Image.Image:
    font = ImageFont.truetype(EMOJI_FONT, EMOJI_NATIVE_PX)
    canvas = Image.new("RGBA", (320, 220), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).text((40, 30), symbol, font=font, embedded_color=True)
    drawn = canvas.crop(canvas.getbbox())
    return drawn.resize((round(drawn.width * height / drawn.height), height), Image.LANCZOS)


def sky() -> Image.Image:
    top, middle, bottom = (9, 12, 54), (38, 30, 110), (28, 104, 168)
    picture = Image.new("RGB", (WIDTH, HEIGHT))
    pen = ImageDraw.Draw(picture)
    for y in range(HEIGHT):
        share = y / (HEIGHT - 1)
        first, second, part = (top, middle, share * 2) if share < 0.5 else (middle, bottom, share * 2 - 1)
        pen.line([(0, y), (WIDTH, y)], fill=tuple(round(a + (b - a) * part) for a, b in zip(first, second)))
    dice = random.Random(7)  # the same sky every time
    for _ in range(170):
        x, y, size = dice.randrange(WIDTH), dice.randrange(int(HEIGHT * 0.7)), dice.choice((1, 1, 2, 2, 3))
        glow = dice.randrange(150, 256)
        pen.ellipse((x, y, x + size, y + size), fill=(glow, glow, min(255, glow + 20)))
    return picture


def background(sprites: dict[str, Image.Image]) -> Image.Image:
    picture = sky().convert("RGBA")
    hills = Image.new("RGBA", picture.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(hills)
    pen.ellipse((-300, 880, 900, 1500), fill=(14, 58, 84, 255))
    pen.ellipse((500, 930, 1700, 1500), fill=(11, 48, 72, 255))
    pen.ellipse((1250, 860, 2300, 1500), fill=(16, 66, 92, 255))
    picture = Image.alpha_composite(picture, hills)
    pen = ImageDraw.Draw(picture)
    for x in range(TRACK_X0, TRACK_X1, 46):  # dotted path for the walkers
        pen.rounded_rectangle((x, TRACK_Y + 46, x + 24, TRACK_Y + 54), radius=4, fill=(255, 255, 255, 110))
    picture.alpha_composite(sprites["moon"], (1640, 90))
    picture.alpha_composite(sprites["flag"], (TRACK_X1 + 30, TRACK_Y - 70))
    lines = (("The computer is waking up", 54, 470, (255, 255, 255)),
             ("The desktop will be here in a moment.", 36, 545, (214, 228, 255)),
             ("If you can see this, the TV and the cable are working.", 26, 1045, (170, 205, 245)))
    for text, size, y, colour in lines:
        pen.text((WIDTH // 2, y), text, font=text_font(size), fill=colour, anchor="mm")
    return picture.convert("RGB")


def title_letters(folder: Path) -> list[dict]:
    """One picture per letter, so the animation can make each one bob on its own."""
    font = text_font(TITLE_PX)
    total = font.getlength(TITLE)
    x = (WIDTH - total) / 2
    letters = []
    for index, letter in enumerate(TITLE):
        advance = font.getlength(letter)
        if letter != " ":
            pad = 24
            box = Image.new("RGBA", (round(advance) + 2 * pad, TITLE_PX + 2 * pad), (0, 0, 0, 0))
            shadow = Image.new("RGBA", box.size, (0, 0, 0, 0))
            ImageDraw.Draw(shadow).text((pad + 5, pad + 7), letter, font=font, fill=(0, 0, 30, 150))
            box.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5)))
            colour = LETTER_COLOURS[len(letters) % len(LETTER_COLOURS)]
            ImageDraw.Draw(box).text((pad, pad), letter, font=font, fill=colour)
            name = f"letter_{index:02d}.png"
            box.save(folder / name)
            letters.append({"file": name, "x": round(x) - pad, "y": TITLE_Y - TITLE_PX // 2 - pad})
        x += advance
    return letters


def build(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    sprites = {name: character(symbol, height) for name, (symbol, height) in CHARACTERS.items()}
    for name, picture in sprites.items():
        picture.save(folder / f"{name}.png")
    background(sprites).save(folder / "background.png")
    layout = {"width": WIDTH, "height": HEIGHT, "letters": title_letters(folder),
              "track": {"y": TRACK_Y, "x0": TRACK_X0, "x1": TRACK_X1}}
    (folder / "layout.json").write_text(json.dumps(layout, indent=1), encoding="utf-8")
    print(f"wrote {len(list(folder.iterdir()))} files to {folder}")


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/local/share/kids-pc/start"))
