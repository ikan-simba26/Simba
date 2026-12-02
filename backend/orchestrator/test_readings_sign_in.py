"""Readings signs in first (2026-12-02, Raham).

As a guest, Readings' checkout has no email or address, so its "Change"
refuses to show the ways to pay (BUGS.md R31), and each guest run leaves books
in a guest cart (R37). Its Login is a Bootstrap pop-up that is in the page from
the start but hidden, so the loop's sign-in check never saw a password box.
Now, on an order, the header's Login is pressed by code (opening the form
only, nothing typed) and the sign-in is handed to the person.

The page below copies the live markup read on 2 December: the header link, the
hidden `#loginForm` pop-up with its form, and the copies of the link hidden
inside the other pop-ups.
"""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import helpme

SIGNED_OUT = """<!doctype html><html><body>
<div class="sticky"><a href="#" role="button" class="welcome-txt"
   data-toggle="modal" data-target="#loginForm"
   onclick="document.getElementById('loginForm').style.display='block'">Login</a>
 <a href="#" role="button" class="welcome-txt" data-toggle="modal" data-target="#register">Register</a></div>
<div class="modal fade" id="loginForm" role="dialog" style="display:none">
 <form class="popup-form login" method="post">
  <input id="login_email" type="email" name="email">
  <input id="login_password" type="password" name="password">
  <button type="submit">Login</button>
 </form></div>
<div class="modal fade" id="register" role="dialog" style="display:none">
 <form><input type="password"><input type="password">
 <a href="#" data-toggle="modal" data-target="#loginForm">Login</a></form></div>
</body></html>"""

#: Signed in: the header has no Login; the hidden pop-ups are still there.
SIGNED_IN = SIGNED_OUT.replace('class="sticky"><a', 'class="sticky"><a style="display:none"')


def test_only_the_live_bookshop_is_readings() -> None:
    assert helpme.on_readings("https://www.readings.com.pk/")
    assert helpme.on_readings("https://readings.com.pk/book/2052224")
    assert not helpme.on_readings("https://readings.com.pk.example.com/")
    assert not helpme.on_readings("http://127.0.0.1:8000/readings/")
    assert not helpme.on_readings(None)


def test_signed_out_the_pop_up_is_opened_and_found_for_the_person() -> None:
    async def go() -> tuple[bool, bool, bool, bool]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await page.set_content(SIGNED_OUT)
                hidden_at_first = await helpme.asks_to_sign_in(page)
                out = await helpme.readings_signed_out(page)
                opened = await helpme.open_readings_sign_in(page)
                found = (await helpme.find(page, "signin")).locator is not None
                return hidden_at_first, out, opened, found
            finally:
                await browser.close()

    hidden_at_first, out, opened, found = asyncio.run(go())
    assert not hidden_at_first  # why the loop never handed it over before
    assert out
    assert opened
    assert found


def test_signed_in_nothing_is_asked_or_opened() -> None:
    async def go() -> tuple[bool, bool, bool]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await page.set_content(SIGNED_IN)
                out = await helpme.readings_signed_out(page)
                opened = await helpme.open_readings_sign_in(page)
                return out, opened, await helpme.asks_to_sign_in(page)
            finally:
                await browser.close()

    out, opened, asks = asyncio.run(go())
    assert not out
    assert not opened
    assert not asks
