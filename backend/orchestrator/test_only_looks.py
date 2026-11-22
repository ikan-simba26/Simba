"""BUGS.md S2 and W4, fixed 2026-11-21 at Raham's word ("Fix both").

On a goal that only looks something up, a search form's Submit (Readings'
Advanced Search) and a plain link whose words say apply (FCCU's "APPLY NOW",
which only opens a programme's page) are not changes, so they get no final
screen. Everything else keeps it: a goal that does something, a form that holds
the person, a card or a file, a button that says more than submit or search, a
link that runs a script or leaves the website."""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator.loop import Move, only_looks, perceive
from backend.orchestrator.plan import Expectation, Operation, Target

LOOK = "Find the price of the book The Alchemist on Readings"
DO = "Order The Alchemist on Readings"

SEARCH_GET = """<form method="get" action="/search"><label>Title <input name="title"
  value="The Alchemist"></label><label>Author <input name="author"></label>
  <button type="submit">Submit</button></form>"""
SEARCH_POST = SEARCH_GET.replace('method="get"', 'method="post"')
PERSON = """<form method="post" action="/apply"><label>Full name <input name="full_name"
  value="Raham"></label><label>Email <input type="email" name="email" value="r@x.pk"></label>
  <button type="submit">Submit</button></form>"""
MESSAGE = """<form method="post" action="/contact"><label>Title <input name="title"
  value="Hello"></label><label>Message <textarea name="message">Hi</textarea></label>
  <button type="submit">Submit</button></form>"""
SAYS_MORE = SEARCH_GET.replace(">Submit<", ">Submit application<")
EMPTY = SEARCH_GET.replace(' value="The Alchemist"', "")
LINKS = """<a href="/bs-programs/">APPLY NOW</a> <a href="javascript:apply()">Apply here</a>
  <a href="https://elsewhere.example/apply">Apply online</a>"""


def looks(html: str, label: str, goal: str = LOOK) -> bool:
    async def run() -> bool:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            await page.route("https://shop.test/**", lambda route: route.fulfill(
                body=f"<html><body>{html}</body></html>", content_type="text/html"))
            await page.goto("https://shop.test/admissions/")
            elements, _, _ = await perceive(page)
            element = next(e for e in elements if (e.label or "").strip() == label)
            move = Move(instruction=label, detail="", fields=[], actions=[], expect=Expectation(),
                        operations=[Operation("click", Target(element.role, element.label),
                                              element_id=element.id)])
            said = await only_looks(page, elements, move, goal)
            await browser.close()
            return said
    return asyncio.run(run())


def test_a_search_forms_submit_on_a_look_up_is_a_search() -> None:
    assert looks(SEARCH_GET, "Submit")
    assert looks(SEARCH_POST, "Submit")     # every filled box says what to look for


def test_a_search_on_a_goal_that_does_something_is_still_a_look() -> None:
    # Changed 2026-11-22: Readings' Advanced Search "Submit" got a final screen
    # on an order, and the run stopped there. A search form never commits; the
    # order's own press keeps its final screen. A link on such a goal still does.
    assert looks(SEARCH_GET, "Submit", goal=DO)
    assert not looks(LINKS, "APPLY NOW", goal="Apply to FCCU for BS Psychology")


def test_a_form_with_the_person_or_a_message_in_it_is_not_a_search() -> None:
    assert not looks(PERSON, "Submit")
    assert not looks(MESSAGE, "Submit")


def test_a_button_that_says_more_or_a_form_with_nothing_filled_is_not_a_search() -> None:
    assert not looks(SAYS_MORE, "Submit application")
    assert not looks(EMPTY, "Submit")


def test_a_plain_link_on_this_website_only_opens_a_page() -> None:
    assert looks(LINKS, "APPLY NOW")
    assert not looks(LINKS, "Apply here")       # runs a script
    # Changed 2026-11-22 (W4): another website's page opens too, on a look-up.
    assert looks(LINKS, "Apply online")
