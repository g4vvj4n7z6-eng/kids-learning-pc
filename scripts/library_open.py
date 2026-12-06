#!/usr/bin/env python3
"""Open one book of the Offline Library in Firefox: library-open wikipedia_en_all [PAGE]

Library files carry a date (wikipedia_en_all_maxi_2026-08), so this finds whichever version is installed.
With no name, or if the book isn't ready yet, it opens the library's home page.
"""
import re
import subprocess
import sys
import urllib.request

BASE = "http://127.0.0.1:8090"


def book_url(name: str) -> str:
    try:
        feed = urllib.request.urlopen(f"{BASE}/catalog/v2/entries?count=500", timeout=5).read().decode("utf-8")
    except OSError:
        return BASE + "/"
    books = [href for href in re.findall(r'href="(/content/[^"]+)"', feed)
             if href.split("/content/", 1)[1].startswith(name + "_")]
    return BASE + sorted(books)[-1] if books else BASE + "/"


def main() -> None:
    url = book_url(sys.argv[1]) if len(sys.argv) > 1 else BASE + "/"
    if len(sys.argv) > 2 and url != BASE + "/":  # a page inside the book, e.g. one PhET simulation
        url += "/" + sys.argv[2]
    subprocess.Popen(["firefox", "--new-window", url], start_new_session=True)


if __name__ == "__main__":
    main()
