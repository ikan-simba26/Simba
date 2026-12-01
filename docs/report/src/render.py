"""Render every .svg in fig/ to a PNG at 2x with Playwright's Chromium."""
import pathlib
import sys

from playwright.sync_api import sync_playwright

here = pathlib.Path(__file__).parent
fig = here / "fig"
names = sys.argv[1:]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(device_scale_factor=2)
    for s in sorted(fig.glob("*.svg")):
        if names and s.stem not in names:
            continue
        pg.set_content("<html><body style='margin:0;background:#fff'>" + s.read_text(encoding="utf8") + "</body></html>")
        pg.locator("svg").first.screenshot(path=str(s.with_suffix(".png")))
        print("rendered", s.name)
    b.close()
