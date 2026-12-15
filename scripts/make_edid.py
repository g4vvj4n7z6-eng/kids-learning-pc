#!/usr/bin/python3
"""Build a fixed display profile (EDID) that offers exactly one picture size, HDMI with stereo sound.

Loaded by the kernel for the HDMI port (drm.edid_firmware=HDMI-A-2:edid/kids-display.bin), it replaces
whatever the TV reports. Every layer then sees a screen with one size only: the boot splash, the X server,
the desktop and the Display settings panel. Together with the port forced on (video=HDMI-A-2:...D) a picture
and sound are sent even when the TV is slow to start, in standby, or its "TV present" wire is flaky.

Sizes: 1080p (1920x1080 at 60 Hz, the default: every HD and 4K TV takes it, and a 4K panel shows it with
each pixel doubled) and 720p (1280x720 at 60 Hz, the lightest signal).

Usage: python3 make_edid.py [1080p|720p] kids-display.bin   (check: edid-decode --check kids-display.bin)
The checker reports one failure on purpose: the 640x480 fallback every real TV must list is left out,
because the point of this profile is that nothing but the one size can be chosen.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

BLOCK = 128
WIDTH_MM, HEIGHT_MM = 950, 534      # a 43-inch 16:9 screen
MAX_TMDS_5MHZ = 33                  # 165 MHz: single-link HDMI, above both sizes
LINE_END = chr(10)


class Mode(NamedTuple):
    name: str
    vic: int                # CTA-861 video identification code
    pixel_clock_10khz: int
    h_active: int
    h_blank: int
    h_front: int
    h_sync: int
    v_active: int
    v_blank: int
    v_front: int
    v_sync: int
    h_khz: int              # line rate, for the range limits

    @property
    def refresh_hz(self) -> float:
        return self.pixel_clock_10khz * 10_000 / ((self.h_active + self.h_blank) * (self.v_active + self.v_blank))


MODES = {
    "1080p": Mode("KidsPC 1080p", 16, 14850, 1920, 280, 88, 44, 1080, 45, 4, 5, 67),
    "720p": Mode("KidsPC 720p", 4, 7425, 1280, 370, 110, 40, 720, 30, 5, 5, 45),
}
DEFAULT_MODE = "1080p"


def with_checksum(body: bytes) -> bytes:
    assert len(body) == BLOCK - 1
    return body + bytes([-sum(body) % 256])


def manufacturer(letters: str) -> bytes:
    first, second, third = (ord(letter) - 64 for letter in letters)
    return ((first << 10) | (second << 5) | third).to_bytes(2, "big")


def detailed_timing(mode: Mode) -> bytes:
    return bytes([
        mode.pixel_clock_10khz & 0xFF, mode.pixel_clock_10khz >> 8,
        mode.h_active & 0xFF, mode.h_blank & 0xFF, (mode.h_active >> 8) << 4 | mode.h_blank >> 8,
        mode.v_active & 0xFF, mode.v_blank & 0xFF, (mode.v_active >> 8) << 4 | mode.v_blank >> 8,
        mode.h_front & 0xFF, mode.h_sync & 0xFF, (mode.v_front & 0x0F) << 4 | (mode.v_sync & 0x0F),
        (mode.h_front >> 8) << 6 | (mode.h_sync >> 8) << 4 | (mode.v_front >> 4) << 2 | mode.v_sync >> 4,
        WIDTH_MM & 0xFF, HEIGHT_MM & 0xFF, (WIDTH_MM >> 8) << 4 | HEIGHT_MM >> 8,
        0, 0,
        0x1E,  # digital separate sync, both positive
    ])


def text_descriptor(tag: int, text: str) -> bytes:
    padded = (text + LINE_END).ljust(13)[:13]
    return bytes([0, 0, 0, tag, 0]) + padded.encode("ascii")


def range_limits(mode: Mode) -> bytes:
    # a narrow window around the one timing: 59-61 Hz, the line rate +-1 kHz, the pixel clock rounded up
    max_clock_10mhz = -(-mode.pixel_clock_10khz // 1000)
    return bytes([0, 0, 0, 0xFD, 0, 59, 61, mode.h_khz - 1, mode.h_khz + 1, max_clock_10mhz, 0, 0x0A]) + b" " * 6


def base_block(mode: Mode) -> bytes:
    body = bytes([0, 255, 255, 255, 255, 255, 255, 0])
    body += manufacturer("LNX") + mode.v_active.to_bytes(2, "little") + bytes(4)
    body += bytes([1, 36])                    # week 1 of 2026
    body += bytes([1, 3])                     # EDID 1.3
    body += bytes([0x80, WIDTH_MM // 10, HEIGHT_MM // 10, 120])  # digital input, size in cm, gamma 2.2
    body += bytes([0x0E])                     # RGB colour display, sRGB; the first detailed timing is preferred
    body += bytes([0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54])  # sRGB colour points
    body += bytes(3)                          # no established timings
    body += bytes([1, 1] * 8)                 # no standard timings
    body += detailed_timing(mode)
    body += text_descriptor(0xFC, mode.name)
    body += range_limits(mode)
    body += bytes([0, 0, 0, 0x10, 0]) + bytes(13)  # unused descriptor
    body += bytes([1])                        # one extension block follows
    return with_checksum(body)


def cta_block(mode: Mode) -> bytes:
    video = bytes([2 << 5 | 1, mode.vic])
    audio = bytes([1 << 5 | 3, 0x09, 0x07, 0x07])  # 2-channel LPCM, 32/44.1/48 kHz, 16/20/24 bit
    speakers = bytes([4 << 5 | 3, 0x01, 0, 0])     # front left and right
    hdmi = bytes([3 << 5 | 7, 0x03, 0x0C, 0x00, 0x10, 0x00, 0x00, MAX_TMDS_5MHZ])
    capability = bytes([7 << 5 | 2, 0x00, 0x4F])   # RGB range can be signalled; TV formats may be shown edge to edge
    blocks = video + audio + speakers + hdmi + capability
    header = bytes([0x02, 0x03, 4 + len(blocks), 0xC1])  # underscan, basic audio, one native timing
    body = header + blocks
    return with_checksum(body + bytes(BLOCK - 1 - len(body)))


def build_edid(mode_name: str = DEFAULT_MODE) -> bytes:
    mode = MODES[mode_name]
    return base_block(mode) + cta_block(mode)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    chosen = arguments.pop(0) if arguments and arguments[0] in MODES else DEFAULT_MODE
    # anything left must be the one output file; a mistyped size must not quietly become a file name
    if len(arguments) > 1 or (arguments and not arguments[0].endswith(".bin")):
        sys.exit(f"usage: make_edid.py [{'|'.join(MODES)}] [file.bin]   (unknown size or file: {arguments[0]})")
    target = Path(arguments[0] if arguments else "kids-display.bin")
    target.write_bytes(build_edid(chosen))
    print(f"wrote {target}: {MODES[chosen].name}, {MODES[chosen].refresh_hz:.2f} Hz ({target.stat().st_size} bytes)")
