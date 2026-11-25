"""A page is ready when it says it is (2026-11-25, the independent review,
"semantic readiness on dynamic websites").

`loop.settled` waited until a page's counts stood still for about a second.
Readings' results were read at 44 of their 133 elements while its spinner
turned (BUGS.md): still, but not ready. Now a page that shows it is busy — a
visible spinner, loader or skeleton by its class, `aria-busy`, a progress bar
— is not settled, however still it looks; nor one whose requests are still
finishing. A page that never stops is still read within the limit.
"""

import asyncio
import time

from playwright.async_api import async_playwright

from backend.orchestrator.loop import settled

LATE = """<!doctype html><title>Results</title>
<div class="spinner" style="width:40px;height:40px;background:#ccc"></div>
<div id="results"></div>
<script>
  setTimeout(() => {
    document.querySelector('.spinner').remove();
    document.getElementById('results').innerHTML =
      Array.from({length: 20}, (_, i) => `<a href="#">Book ${i}</a>`).join(' ');
  }, 2500);
</script>"""

FOREVER = """<!doctype html><title>Busy</title>
<div aria-busy="true" style="width:40px;height:40px">...</div><a href="#">One</a>"""


def wait_on(body: str, limit: float = 6.0) -> tuple[float, int]:
    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page()
            try:
                await page.set_content(body)
                started = time.monotonic()
                await settled(page, limit)
                waited = time.monotonic() - started
                return waited, await page.evaluate("document.querySelectorAll('a').length")
            finally:
                await browser.close()
    return asyncio.run(go())


def test_a_page_with_its_spinner_turning_is_waited_for() -> None:
    waited, links = wait_on(LATE)
    assert links == 20, "read while the page still said it was loading"
    assert waited >= 2.0


def test_a_page_that_stays_busy_is_still_read_within_the_limit() -> None:
    waited, _ = wait_on(FOREVER, limit=2.0)
    assert waited < 3.0
