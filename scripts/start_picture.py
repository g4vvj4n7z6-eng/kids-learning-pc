#!/usr/bin/python3
"""Full-screen "starting up" picture from the moment the graphics start until the desktop is ready.

Without it the TV is black for about half a minute between the boot logo and the desktop, and a family
takes that for a dead computer. Started by the login manager (lightdm display-setup-script) as soon as the
X server is up. It draws one picture in a window that no window manager touches, waits until the desktop's
first window exists, then goes away. It never stays longer than MAX_SECONDS, whatever happens.
"""
from __future__ import annotations

import sys
import time

from PIL import Image
from Xlib import X, display

PICTURE = "/usr/local/share/kids-pc/starting.png"
MAX_SECONDS = 120      # hard limit: the picture must never be what keeps a child from the desktop
SETTLE_SECONDS = 2.0   # after the desktop's first window appears, let the panel and tiles draw
POLL_SECONDS = 0.5


def desktop_is_up(screen: display.Display, root) -> bool:
    """The desktop shell lists its windows only once it has finished starting."""
    listed = root.get_full_property(screen.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
    return bool(listed is not None and len(listed.value))


def show(screen: display.Display, root, picture: Image.Image):
    width, height = root.get_geometry().width, root.get_geometry().height
    fitted = picture.convert("RGB").resize((width, height))
    depth = screen.screen().root_depth
    pixmap = root.create_pixmap(width, height, depth)
    context = pixmap.create_gc()
    pixmap.put_pil_image(context, 0, 0, fitted)
    window = root.create_window(0, 0, width, height, 0, depth, X.InputOutput, X.CopyFromParent,
                                background_pixmap=pixmap, override_redirect=True)
    window.set_wm_name("Starting up")
    window.map()
    window.configure(stack_mode=X.Above)
    screen.flush()
    return window


def main() -> int:
    screen = display.Display()
    root = screen.screen().root
    if desktop_is_up(screen, root):   # started late by hand: nothing to cover
        return 0
    window = show(screen, root, Image.open(PICTURE))
    deadline = time.monotonic() + MAX_SECONDS
    while time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)
        if desktop_is_up(screen, root):
            time.sleep(SETTLE_SECONDS)
            break
        window.configure(stack_mode=X.Above)   # stay on top while the desktop shell takes over the screen
        screen.flush()
    window.destroy()
    screen.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
