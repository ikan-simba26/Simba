"""What a site flashes and takes away again (2026-11-28, live Readings).

Readings' "Change" beside the way to pay opens the list of ways only when the
checkout has an email and an address; otherwise it shows "Please first add an
address" in a corner for a few seconds (an iziToast). SIMBA read the page after
the message had gone, saw nothing new, and pressed "Change" again."""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator.loop import flashed_messages, site_messages, watch_messages

PAGE = """<h2>Payment</h2><button id=change onclick="
  const t = document.createElement('div'); t.className = 'iziToast';
  t.innerHTML = '<p class=iziToast-message>Please first add an address</p>';
  document.body.appendChild(t); setTimeout(() => t.remove(), 300);">Change</button>
<button id=toast onclick="
  const t = document.createElement('div'); t.className = 'iziToast';
  t.innerHTML = '<p class=iziToast-message>Please select a shipping address</p>';
  document.body.appendChild(t);">Keep</button>"""


def run(coro):
    return asyncio.run(coro)


def test_a_message_that_flashed_and_went_is_still_read():
    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page()
            await page.set_content(PAGE)
            await watch_messages(page)
            await page.click("#change")
            await page.wait_for_timeout(700)          # gone from the page by now
            gone = await site_messages(page)
            kept = await flashed_messages(page)
            again = await flashed_messages(page)
            await browser.close()
            return gone, kept, again

    gone, kept, again = run(go())
    assert gone == []
    assert kept == ["Please first add an address"]
    assert again == []                                # read once


def test_a_toast_still_showing_is_one_of_the_sites_messages():
    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page()
            await page.set_content(PAGE)
            await page.click("#toast")
            said = await site_messages(page)
            await browser.close()
            return said

    assert run(go()) == ["Please select a shipping address"]
