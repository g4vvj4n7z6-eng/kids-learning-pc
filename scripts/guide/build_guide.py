"""Build the new owner's one-page quick guide: guide_template.md + guide.css -> Mac-mini-quick-guide.pdf.

Pictures are embedded (the pro-pdf renderer loads HTML without a file location), and the Markdown inside
each column is converted here, because Markdown nested in <div>s is not parsed by the renderer.
Run: python build_guide.py
"""
import base64
import pathlib
import re
import subprocess
import sys

import markdown

HERE = pathlib.Path(__file__).resolve().parent
RENDER = pathlib.Path.home() / ".claude/skills/pro-pdf/render.py"
BLOCKS = r'(<div class="fix">.*?</div>|<div class="help">.*?</div>|<img [^>]+>)'


def data_uri(name: str) -> str:
    return "data:image/png;base64," + base64.b64encode((HERE / name).read_bytes()).decode()


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["tables"])


def render_column(match: re.Match) -> str:
    body = re.sub(r'<div class="fix">\s*(.*?)\s*</div>',
                  lambda m: '<div class="fix">' + md(m.group(1)) + "</div>", match.group(1), flags=re.S)
    parts = re.split(BLOCKS, body, flags=re.S)
    return '<div class="col">' + "".join(p if p.startswith(("<div", "<img")) else md(p) for p in parts) + "</div>"


def main() -> None:
    text = (HERE / "guide_template.md").read_text(encoding="utf-8")
    text = text.replace("{DESKTOP}", data_uri("desktop.png")).replace("{DOCK}", data_uri("dock.png"))
    text = text.replace("{START}", data_uri("starting.png"))
    text = re.sub(r'<div class="col">\s*(.*?)\s*</div>\s*(?=<div class="col">|</div>\s*$)',
                  render_column, text, flags=re.S)
    css = (HERE / "guide.css").read_text(encoding="utf-8")
    html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>Your learning computer</title>'
            f"<style>{css}</style></head><body>{text}</body></html>")
    (HERE / "guide_build.html").write_text(html, encoding="utf-8")
    out = HERE / "quick-guide.pdf"
    if RENDER.exists():  # the pro-pdf skill, when installed
        subprocess.run([sys.executable, str(RENDER), str(HERE / "guide_build.html"), str(out),
                        "--margin", "0", "--no-footer"], check=True)
        return
    # plain Playwright otherwise: pip install playwright && python -m playwright install chromium
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html, wait_until="load")
        page.pdf(path=str(out), format="A4", print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        browser.close()
    print("OK ->", out)


if __name__ == "__main__":
    main()
