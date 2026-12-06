"""Screen Time desktop counter: this week's total, sitting on the desktop under the Online box.

Click it to open the full report. Refreshes every REFRESH seconds from the tracker's database.
"""
from __future__ import annotations

import datetime as dt
import math
import pathlib
import subprocess
import sys

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from screentime_core import Store, format_duration, week_start  # noqa: E402

# Lines up with the wallpaper's Online box (x 1470-1752) in the gap above card.
X, Y, WIDTH, HEIGHT = 1600, 890, 282, 86  # under the Online box (it has a free row), clear of the dock
RADIUS = 18
REFRESH = 30
TITLE = "Screen time this week"
HERE = pathlib.Path(__file__).resolve().parent


class Counter(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="Screen Time counter")
        self.store = Store()
        self.text = ""
        self.set_decorated(False)
        self.set_keep_below(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_default_size(WIDTH, HEIGHT)
        self.move(X, Y)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_click)
        self.connect("destroy", Gtk.main_quit)
        self.set_tooltip_text("Click to see which apps were used, and for how long")
        self.refresh()
        GLib.timeout_add_seconds(REFRESH, self.refresh)

    def refresh(self) -> bool:
        today = dt.date.today()
        monday = week_start(today)
        self.text = format_duration(self.store.total(monday, monday + dt.timedelta(days=6)))
        self.queue_draw()
        return True

    def on_click(self, _widget: Gtk.Widget, _event: Gdk.EventButton) -> None:
        subprocess.Popen([sys.executable, str(HERE / "screentime_report.py")], start_new_session=True)

    def on_draw(self, _widget: Gtk.Widget, ctx: cairo.Context) -> bool:
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        rounded(ctx, 1, 1, WIDTH - 2, HEIGHT - 2, RADIUS)
        ctx.set_source_rgba(1, 1, 1, 0.13)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.set_line_width(1.5)
        ctx.stroke()
        ctx.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        centred(ctx, TITLE, 15, 30, (0.67, 1, 0.78, 0.95))
        centred(ctx, self.text, 30, 68, (1, 1, 1, 0.97))
        return True


def rounded(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def centred(ctx: cairo.Context, text: str, size: float, baseline: float, rgba: tuple[float, ...]) -> None:
    ctx.set_font_size(size)
    extents = ctx.text_extents(text)
    ctx.move_to((WIDTH - extents.width) / 2 - extents.x_bearing, baseline)
    ctx.set_source_rgba(*rgba)
    ctx.show_text(text)


def main() -> None:
    Counter().show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
