"""A press that lands on another website (2026-11-24, the reliability sprint,
Mission 4).

The `open` operation was held to the task's own website, but a press could
take the run anywhere: a link, a redirect, a script. On a live site the run
now notices when the page it is about to act on belongs to another website
than the one the task started on (by its registrable domain, so a site's own
subdomains are the same website), and asks before doing anything there:
"carry on there?" A sign-in or payment page on another domain is still
reachable — the person says yes — but never silently.
"""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import safety, voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.test_verification import FakeConnection

START = """<!doctype html><title>Shop</title><h1>Books</h1>
<a href="https://evil.example/landing">Special offer</a>
<a href="https://help.shop.example/faq">Help</a>"""
OTHER = """<!doctype html><title>Elsewhere</title><h1>Prize</h1>
<button onclick="window.pressed = 1">Claim</button>"""
HELP = """<!doctype html><title>Help</title><h1>FAQ</h1><p>Delivery takes 3 days.</p>"""


def element_id(page: str, words: str) -> int:
    """The number of the listed element with these words (lines "12. …")."""
    import re
    for line in page.splitlines():
        found = re.match(r"\s*\[?(\d+)\b", line)
        if found and words in line:
            return int(found.group(1))
    return 0


class Wanderer:
    """Follows a link, then presses whatever is there, then answers."""

    label = "Gemini"

    def __init__(self, link: str) -> None:
        self.link = link

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        if self.link in page:
            return Action(action="click", element_id=element_id(page, self.link),
                          reasoning="Open it.")
        if element_id(page, "Claim"):
            return Action(action="click", element_id=element_id(page, "Claim"),
                          reasoning="Claim it.")
        return Action(action="answer", element_id=0, value="Delivery takes 3 days",
                      reasoning="It says so.")


class Person(FakeConnection):
    def __init__(self, answer: str) -> None:
        super().__init__()
        self.answer = answer

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        response["payload"]["input_values"] = {}
        if "another website" in step.get("instruction", ""):
            response["payload"]["action_id"] = self.answer
        return response


DOING = "Order the book for me, cash on delivery"
LOOKING = "How long does delivery take at the shop?"


def run(link: str, answer: str, goal: str = DOING) -> tuple[Person, int]:
    task = Task(goal=goal, estimated_steps=6, success=None, about=About())
    person = Person(answer)
    pressed: list[int] = []

    async def serve(route) -> None:
        url = route.request.url
        body = OTHER if "evil.example" in url else HELP if "help.shop" in url else START
        await route.fulfill(status=200, content_type="text/html", body=body)

    async def go() -> None:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            await page.route("**/*", serve)
            try:
                run_ = _Run(page, person, None, None)
                await run_.open(goal, 6, "https://www.shop.example/")
                await carry_out(run_, OpenGoalPlanner(Wanderer(link), task), task)
                pressed.append(await page.evaluate("window.pressed || 0"))
            finally:
                await browser.close()
    asyncio.run(go())
    return person, pressed[0]


def test_the_same_website_is_known_across_its_subdomains() -> None:
    assert safety.site_of("https://www.readings.com.pk/x") == "readings.com.pk"
    assert safety.site_of("https://admissions.fccollege.edu.pk/") == "fccollege.edu.pk"
    assert safety.site_of("https://pakrail.gov.pk/") == "pakrail.gov.pk"
    assert safety.site_of("https://help.shop.example/faq") == "shop.example"
    assert safety.site_of("https://evil.example/") == "evil.example"


def test_another_website_is_asked_about_and_stop_ends_the_run_there() -> None:
    person, pressed = run("Special offer", voice.CANCEL_ID)
    asked = [s for s in person.of("step.presented") if "another website" in s["instruction"]]
    assert asked and "evil.example" in asked[0]["instruction"]
    assert pressed == 0
    assert person.payload_of("task.failed")["reason"] == voice.YOU_STOPPED


def test_a_look_up_follows_a_link_to_another_website_without_a_question() -> None:
    # W4 is kept (Raham, 2026-11-24: live capability is not restricted): a
    # look-up may read another website; the lock still refuses any change.
    person, _ = run("Special offer", voice.CANCEL_ID, goal=LOOKING)
    assert not any("another website" in s["instruction"] for s in person.of("step.presented"))


def test_a_subdomain_of_the_same_website_is_not_asked_about() -> None:
    person, _ = run("Help", voice.CANCEL_ID)
    assert not any("another website" in s["instruction"] for s in person.of("step.presented"))
