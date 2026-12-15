#!/usr/bin/python3
"""Draw the "starting up" picture shown by kids-start-splash: the desktop's own wallpaper with three lines.

Usage (on the kids' PC): sudo python3 make_start_picture.py [/usr/local/share/kids-pc/starting.png]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

WALLPAPER = "/usr/share/backgrounds/linuxmint-wallpapers/jbaer_wave.jpg"
SIZE = (1920, 1080)
LINES = (
    ("Starting up", 130, 400, (255, 255, 255)),
    ("Please wait. The desktop appears in about half a minute.", 46, 560, (255, 255, 255)),
    ("If you can read this, the TV and the cable are working.", 34, 650, (200, 235, 255)),
)


def font(size: int) -> ImageFont.FreeTypeFont:
    found = subprocess.run(["fc-match", "-f", "%{file}", "Inter:bold"], capture_output=True, text=True).stdout
    return ImageFont.truetype(found, size)


def draw_picture() -> Image.Image:
    source = Image.open(WALLPAPER).convert("RGB")
    scale = max(SIZE[0] / source.width, SIZE[1] / source.height)
    source = source.resize((round(source.width * scale), round(source.height * scale)), Image.LANCZOS)
    left, top = (source.width - SIZE[0]) // 2, (source.height - SIZE[1]) // 2
    picture = ImageEnhance.Brightness(source.crop((left, top, left + SIZE[0], top + SIZE[1]))).enhance(0.6)
    pen = ImageDraw.Draw(picture)
    for text, size, y, colour in LINES:
        pen.text((SIZE[0] // 2, y), text, font=font(size), fill=colour, anchor="mm")
    return picture


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/local/share/kids-pc/starting.png")
    target.parent.mkdir(parents=True, exist_ok=True)
    draw_picture().save(target)
    print(f"wrote {target}")
