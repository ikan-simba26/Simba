"""A site's sign-in form is waited for, not pressed for again (2026-11-25,
BUGS.md R16).

Live on Pakistan Railways the model pressed the site's "Re-login" three times
before SIMBA handed the sign-in to the person: the form takes a moment to
draw, the "session expired" banner stays meanwhile, and each turn the planner
was told again to press Re-login. Now, after a press on Log in or Re-login,
the loop waits a little for the password box (`helpme.wait_for_sign_in`), and
the planner is not told to press it again straight after it did.
"""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import helpme

SLOW_FORM = """<!doctype html><html><body>
<p>Your session has expired. Please log in again!</p>
<button id="go" onclick="setTimeout(() => {
  document.body.insertAdjacentHTML('beforeend',
    '<form><input name=user><input type=password name=pw><button>Log in</button></form>');
}, 1500)">Re-login</button>
</body></html>"""


def test_the_sign_in_words_are_a_press_that_opens_one() -> None:
    for words in ("Re-login", "Relogin", "Log in", "Login", "Sign in"):
        assert helpme.SIGN_IN_PRESS.search(words), words
    assert not helpme.SIGN_IN_PRESS.search("Book now")
    assert not helpme.SIGN_IN_PRESS.search("Blogging tips")


def test_a_slow_sign_in_form_is_waited_for() -> None:
    async def go() -> tuple[bool, bool, bool]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await page.set_content(SLOW_FORM)
                await page.click("#go")
                at_once = await helpme.asks_to_sign_in(page)
                waited = await helpme.wait_for_sign_in(page, seconds=6.0)
                await page.set_content("<p>No form here</p>")
                none = await helpme.wait_for_sign_in(page, seconds=0.5)
                return at_once, waited, none
            finally:
                await browser.close()

    at_once, waited, none = asyncio.run(go())
    assert not at_once      # what the loop used to see, and pressed again for
    assert waited
    assert not none
