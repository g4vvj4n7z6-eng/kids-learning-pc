#!/usr/bin/python3
"""Start-up animation for the kids' PC: something friendly to watch from the moment the graphics start until
the desktop is ready (about half a minute), instead of a black TV.

A penguin and a chick walk along a path towards a flag, pacing themselves by how long a start usually takes.
They wait just short of the flag until the desktop really is ready, then dash in and there is a party.
(On Cinnamon the finished desktop covers the window at that moment, so there the desktop simply appears.)
Started by the login manager (lightdm display-setup-script) through kids-start-splash-launch. It draws in a
window that no window manager touches and never stays longer than MAX_SECONDS, whatever happens.
Pictures come from make_start_art.py; positions and timing from start_scene.py.
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from pathlib import Path

# No desktop services exist yet when this runs: keep GTK from waiting for them.
os.environ.setdefault("NO_AT_BRIDGE", "1")
os.environ.setdefault("GSETTINGS_BACKEND", "memory")
os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS", "disabled:")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/usr/local/lib/kids-pc")

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk  # noqa: E402,F401
from Xlib import X, display as xdisplay  # noqa: E402
from Xlib.ext import composite  # noqa: E402,F401  (adds composite_get_overlay_window to windows)

import start_scene as scene  # noqa: E402

ART = Path(os.environ.get("KIDS_START_ART", "/usr/local/share/kids-pc/start"))
MAX_SECONDS = float(os.environ.get("KIDS_START_MAX", "120"))  # hard limit: never keep a child from the desktop
FRAME_MS = 33
READY_CHECK_EVERY = 15  # frames


class Watcher:
    """Tells when the desktop shell has finished starting: only then does it list its windows."""

    def __init__(self) -> None:
        self.screen = xdisplay.Display()
        self.root = self.screen.screen().root
        self.client_list = self.screen.intern_atom("_NET_CLIENT_LIST")
        self.compositor_mark = self.screen.intern_atom("_NET_WM_CM_S0")

    def desktop_is_up(self) -> bool:
        if os.environ.get("KIDS_START_READY_AFTER"):  # for tests on a hidden screen
            return time.monotonic() - STARTED >= float(os.environ["KIDS_START_READY_AFTER"])
        listed = self.root.get_full_property(self.client_list, X.AnyPropertyType)
        return bool(listed is not None and len(listed.value))


    def compositor_is_running(self) -> bool:
        return self.screen.get_selection_owner(self.compositor_mark) != X.NONE

    def move_above_compositor(self, window_id: int) -> None:
        """Put the window inside the compositor's overlay, where X draws it straight to the screen.

        Once the desktop shell's compositor runs, it alone decides what reaches the screen, and while the
        shell is busy starting it does not repaint for half a minute: an ordinary window stands still.
        Windows inside the overlay are not handed to the compositor, so the animation keeps moving.
        """
        overlay = self.root.composite_get_overlay_window().overlay_window
        window = self.screen.create_resource_object("window", window_id)
        window.reparent(overlay, 0, 0)
        window.map()
        window.configure(stack_mode=X.Above)
        self.screen.flush()

    def keep_on_top(self, window_id: int) -> None:
        self.screen.create_resource_object("window", window_id).configure(stack_mode=X.Above)
        self.screen.flush()


class Animation(Gtk.Window):
    def __init__(self, watcher: Watcher) -> None:
        super().__init__(type=Gtk.WindowType.POPUP)  # a window the window manager leaves alone
        self.watcher = watcher
        self.layout = json.loads((ART / "layout.json").read_text(encoding="utf-8"))
        self.images = {path.stem: cairo.ImageSurface.create_from_png(str(path)) for path in ART.glob("*.png")}
        self.pictures: dict[str, cairo.Surface] = {}  # the same, kept on the X server once drawing starts
        self.ready_at: float | None = None
        self.above_compositor = False
        self.failed = False  # any error ends the animation, so the still picture can take over
        self.frame = 0
        size = watcher.root.get_geometry()
        self.width, self.height = size.width, size.height
        self.set_default_size(self.width, self.height)
        self.move(0, 0)
        self.set_app_paintable(True)
        self.connect("draw", self.on_draw)
        self.connect("realize", self.on_realize)
        GLib.timeout_add(FRAME_MS, self.on_tick)

    def on_realize(self, _widget: Gtk.Widget) -> None:
        window = self.get_window()
        window.set_cursor(Gdk.Cursor.new_for_display(window.get_display(), Gdk.CursorType.BLANK_CURSOR))
        # GTK normally waits for the compositor to confirm each frame before drawing the next. The desktop
        # shell's compositor confirms nothing while it is busy starting, and the animation would stand still.
        window.set_frame_sync_enabled(False)

    def upload(self, target: cairo.Surface) -> None:
        """Copy every picture to the X server once; after that a frame costs almost nothing to send."""
        for name, image in self.images.items():
            content = cairo.CONTENT_COLOR if name == "background" else cairo.CONTENT_COLOR_ALPHA
            stored = target.create_similar(content, image.get_width(), image.get_height())
            pen = cairo.Context(stored)
            pen.set_operator(cairo.OPERATOR_SOURCE)
            pen.set_source_surface(image, 0, 0)
            pen.paint()
            self.pictures[name] = stored

    def give_up(self) -> None:
        traceback.print_exc()
        self.failed = True
        Gtk.main_quit()

    def on_draw(self, _widget: Gtk.Widget, pen: cairo.Context) -> bool:
        try:
            self.draw(pen)
        except Exception:  # a picture that cannot be drawn must not leave a black window
            self.give_up()
        return True

    def draw(self, pen: cairo.Context) -> None:
        if not self.pictures:
            self.upload(pen.get_target())
        now = time.monotonic() - STARTED
        pen.scale(self.width / self.layout["width"], self.height / self.layout["height"])
        pen.set_source_surface(self.pictures["background"], 0, 0)
        pen.paint()
        for index, letter in enumerate(self.layout["letters"]):
            pen.set_source_surface(self.pictures[Path(letter["file"]).stem],
                                   letter["x"], letter["y"] - scene.letter_lift(index, now))
            pen.paint()
        for name, x, y, opacity in scene.everything(now, self.ready_at, self.layout["track"]):
            pen.set_source_surface(self.pictures[name], x, y)
            pen.paint_with_alpha(opacity)

    def on_tick(self) -> bool:
        try:
            return self.tick()
        except Exception:  # a lost X request must not leave the window up with nothing ending it
            self.give_up()
            return False

    def tick(self) -> bool:
        now = time.monotonic() - STARTED
        self.frame += 1
        if self.frame % READY_CHECK_EVERY == 0:
            window_id = self.get_window().get_xid()
            if not self.above_compositor and self.watcher.compositor_is_running():
                self.watcher.move_above_compositor(window_id)
                self.above_compositor = True
            self.watcher.keep_on_top(window_id)  # the shell puts its own screen in front as it starts
            if self.ready_at is None and self.watcher.desktop_is_up():
                self.ready_at = now
        if scene.is_finished(now, self.ready_at, MAX_SECONDS):
            Gtk.main_quit()
            return False
        self.queue_draw()
        return True


STARTED = time.monotonic()


def main() -> int:
    watcher = Watcher()
    if not os.environ.get("KIDS_START_READY_AFTER") and watcher.desktop_is_up():
        return 0  # started late by hand: nothing to cover
    animation = Animation(watcher)
    animation.show_all()
    Gtk.main()
    return 1 if animation.failed else 0


if __name__ == "__main__":
    sys.exit(main())
