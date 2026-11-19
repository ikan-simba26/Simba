"""A page read while it is still blank is read again (2026-11-19).

Found live on FCCU: after "Admissions" was pressed, the next page came back
with nothing on it, and the model, shown an empty list, asked about element 0
and pressed element 1, which did not exist; the run stopped in 28 s. The old
page can sit loaded and quiet for a second while a slow server prepares the
next, so the wait for the page to settle ended before the new page was there.
For a planner that reads whatever is there (`waits_for_page`), a page with
nothing on it is now waited for again, twice at most.
"""

import asyncio
from types import SimpleNamespace
from urllib.parse import quote

from playwright.async_api import async_playwright

from backend.orchestrator import loop

LATE = ("data:text/html," + quote(
    "<title>Admissions</title><body></body><script>setTimeout(() => {"
    "document.body.innerHTML = '<h1>Admissions</h1><a href=\"#b\">Bachelor programs</a>"
    "<button>Search</button>'; }, 1800)</script>"))

NEVER = "data:text/html," + quote("<title>Blank</title><body></body>")


async def _read(url: str, planner) -> tuple[int, float]:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            await page.goto(url)
            started = asyncio.get_running_loop().time()
            elements, _, _ = await loop.read_page(page, planner)
            return len(elements), asyncio.get_running_loop().time() - started
        finally:
            await browser.close()


def test_a_page_that_fills_in_late_is_read_once_it_has(monkeypatch) -> None:
    count, _ = asyncio.run(_read(LATE, SimpleNamespace(waits_for_page=True)))
    assert count >= 2


def test_a_page_that_stays_empty_is_given_up_on_in_bounded_time(monkeypatch) -> None:
    monkeypatch.setattr(loop, "SETTLE_LIMIT_S", 1.5)
    count, seconds = asyncio.run(_read(NEVER, SimpleNamespace(waits_for_page=True)))
    assert count == 0
    assert seconds < 1.5 * (1 + loop.EMPTY_PAGE_RETRIES) + 3


def test_a_written_plan_is_not_made_to_wait() -> None:
    # The written plans wait for the one thing each step needs (`settled`).
    count, seconds = asyncio.run(_read(LATE, SimpleNamespace()))
    assert count == 0 and seconds < 1.0
