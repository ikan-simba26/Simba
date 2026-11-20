"""A plain link under a cover is followed on the second try (2026-11-20).

Found live on FCCU: "Bachelor's Programs" is a link in a menu that opens only
on hover, and the page's banner lies over it. Both tries were refused as
"covered", and the task ended stuck. A link that only opens another page
changes nothing; following it is what a person does by opening the menu. So
the second try follows it. A button under the same cover is still refused, and
so is the first try at the link.
"""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.loop import Move, attempt_move, perceive
from backend.orchestrator.plan import Expectation, Operation, Target

HOME = ("<title>College</title><nav><a href='http://college.test/programs/'>Bachelor's Programs</a>"
        "<button onclick='window.pressed=1'>Show more</button></nav>"
        "<div style='position:fixed;inset:0;background:rgba(200,0,0,.9);z-index:5'>Admissions open</div>")
PROGRAMS = "<title>Bachelor's Programs</title><h1>Timeline</h1><p>Deadline: 15 December</p>"


def move(role: str, label: str) -> Move:
    return Move(instruction="i", detail="", operations=[Operation("click", Target(role, label))],
                expect=Expectation(), fields=[], actions=voice.actions("Go"))


async def _on_page(check) -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})

        async def serve(route) -> None:
            body = PROGRAMS if route.request.url.endswith("/programs/") else HOME
            await route.fulfill(status=200, content_type="text/html", body=body)

        await page.route("http://college.test/**", serve)
        await page.goto("http://college.test/")
        try:
            await check(page)
        finally:
            await browser.close()


def test_the_first_try_at_a_covered_link_is_refused() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("link", "Bachelor's Programs"), {}, 0, before)
        assert failure is not None and "covered" in failure
        assert page.url == "http://college.test/"

    asyncio.run(_on_page(check))


def test_the_second_try_follows_a_covered_plain_link() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("link", "Bachelor's Programs"), {}, 1, before)
        assert failure is None
        assert page.url == "http://college.test/programs/"

    asyncio.run(_on_page(check))


def test_a_covered_button_is_refused_on_the_second_try_too() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("button", "Show more"), {}, 1, before)
        assert failure is not None and "covered" in failure
        assert await page.evaluate("window.pressed || 0") == 0

    asyncio.run(_on_page(check))
