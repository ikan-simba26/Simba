"""Typing is not stopped by a backdrop over the box (BUGS.md O3, 2026-11-19).

Found live on OLX, and seen again in the real window the same night: once
there is text in its search box, OLX lays a dim full-screen backdrop (30%
black, no text, fixed at z-index 5) behind its suggestion list. SIMBA's check
that nothing covers an element refused every way of typing a second search:
"covered by something else …, so a click there cannot land". The first way of
typing (`fill`) never clicks, so a cover cannot stop it. A press still can.
"""

import asyncio
from urllib.parse import quote

from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.loop import Move, attempt_move, perceive
from backend.orchestrator.plan import Expectation, Operation, Target

PAGE = "data:text/html," + quote(
    "<title>Shop</title><label>Find things <input id=q type=search></label>"
    "<button onclick='window.pressed=1'>Search</button>"
    "<div style='position:fixed;inset:0;background:rgba(0,0,0,.3);z-index:5'></div>")


def move(kind: str, role: str, label: str, value: str | None = None) -> Move:
    return Move(instruction="i", detail="", operations=[Operation(kind, Target(role, label),
                                                                  value=value)],
                expect=Expectation(), fields=[], actions=voice.actions("Go"))


async def _on_page(check) -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        await page.goto(PAGE)
        try:
            await check(page)
        finally:
            await browser.close()


def test_a_box_under_a_backdrop_is_typed_into() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("fill", "searchbox", "Find things", "used laptop"),
                                     {}, 0, before)
        assert failure is None
        assert await page.input_value("#q") == "used laptop"

    asyncio.run(_on_page(check))


def test_a_press_under_a_backdrop_is_still_refused() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("click", "button", "Search"), {}, 0, before)
        assert failure is not None and "covered" in failure
        assert await page.evaluate("window.pressed || 0") == 0

    asyncio.run(_on_page(check))


def test_the_way_of_typing_that_clicks_first_is_still_refused() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, move("fill", "searchbox", "Find things", "x"),
                                     {}, 1, before)
        assert failure is not None and "covered" in failure

    asyncio.run(_on_page(check))
