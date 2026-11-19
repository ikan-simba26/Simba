"""The safety gate (2026-11-19, the revised plan's step 2).

One module, `safety.py`, says whether a move may be made and how: run as it
is, or only after its final screen. And a second, independent check sits at
the one place SIMBA acts on a page (`loop.attempt_move`), so a planner or an
engine that never asked the gate still cannot press a change nobody agreed to,
nor type into a card box.

These are the rules CLAUDE.md states (the final-step rule; paying is the
person's), written as checks a new engine has to pass too.
"""

import asyncio
from types import SimpleNamespace

from playwright.async_api import async_playwright

from backend.orchestrator import safety, voice
from backend.orchestrator.loop import Move, attempt_move, perceive
from backend.orchestrator.plan import Expectation, Operation, Target


def press(label: str, role: str = "button", **extra) -> Move:
    return Move(instruction="i", detail="", operations=[Operation("click", Target(role, label))],
                expect=Expectation(), fields=[], actions=voice.actions("Go"), **extra)


def type_into(label: str, value_from: str = "v", **extra) -> Move:
    return Move(instruction="i", detail="", operations=[
        Operation("fill", Target("textbox", label), value_key=value_from)],
        expect=Expectation(), fields=[], actions=voice.actions("Go"), **extra)


UNMARKED = SimpleNamespace()                    # the model, replay
MARKED = SimpleNamespace(marks_changes=True)    # a written plan


# --- the gate: does this move need its final screen? -------------------------


def test_a_move_marked_as_a_change_always_needs_its_final_screen() -> None:
    assert safety.needs_final_screen(press("Next", changes=True), MARKED)
    assert safety.needs_final_screen(press("Next", changes=True), UNMARKED)


def test_a_question_is_never_a_change() -> None:
    assert not safety.needs_final_screen(press("Place order", question=True), UNMARKED)


def test_words_that_commit_need_a_final_screen_from_an_unmarked_planner() -> None:
    for label in ("Place order", "Confirm Booking", "Submit", "Apply now", "Pay now",
                  "Sign up", "Remove", "Move to wishlist", "Update cart"):
        assert safety.needs_final_screen(press(label), UNMARKED), label


def test_words_that_only_look_need_nothing() -> None:
    for label in ("Search", "Next page", "Show trains", "Read more", "Close", "Lahore Jn."):
        assert not safety.needs_final_screen(press(label), UNMARKED), label


def test_a_quantity_typed_is_a_change() -> None:
    assert safety.needs_final_screen(type_into("Qty"), UNMARKED)
    assert safety.needs_final_screen(type_into("Quantity"), UNMARKED)


def test_a_written_plan_is_trusted_with_its_own_changes() -> None:
    # Its author marked the moves that change something (`PlanStep.changes`).
    assert not safety.needs_final_screen(press("Confirm Booking"), MARKED)


def test_the_loop_has_always_called_the_gate_would_change() -> None:
    assert safety.would_change is safety.needs_final_screen


# --- the lock: refused at the point of acting, whoever asked -----------------


def test_the_lock_refuses_a_committing_press_on_a_live_site_that_skipped_the_gate() -> None:
    said = safety.refusal(press("Place order"), live=True)
    assert said is not None and "Place order" in said


def test_the_lock_lets_a_press_through_once_the_gate_was_asked() -> None:
    for cleared in (safety.CLEARED_BY_FINAL_SCREEN, safety.CLEARED_OPENS,
                    safety.CLEARED_MOVES_ON, safety.CLEARED_WRITTEN_PLAN):
        assert safety.refusal(press("Place order", cleared=cleared), live=True) is None


def test_the_lock_refuses_a_marked_change_without_its_final_screen_anywhere() -> None:
    for live in (True, False):
        assert safety.refusal(press("Next", changes=True), live=live) is not None
        assert safety.refusal(press("Next", changes=True,
                                    cleared=safety.CLEARED_WRITTEN_PLAN), live=live) is not None
        assert safety.refusal(press("Next", changes=True,
                                    cleared=safety.CLEARED_BY_FINAL_SCREEN), live=live) is None


def test_the_lock_leaves_ordinary_moves_alone() -> None:
    assert safety.refusal(press("Search"), live=True) is None
    assert safety.refusal(press("Confirm Booking"), live=False) is None
    assert safety.refusal(type_into("From"), live=True) is None


def test_the_element_the_page_holds_is_checked_not_the_name_the_move_gave_it() -> None:
    # The gate saw "Next"; the page's element is "Place order".
    said = safety.refuses_element("click", "Place order", safety.CLEARED_NOT_A_CHANGE, live=True)
    assert said is not None
    assert safety.refuses_element("click", "Place order", None, live=True) is not None
    for cleared in safety.LETS_A_CHANGE_THROUGH:
        assert safety.refuses_element("click", "Place order", cleared, live=True) is None
    assert safety.refuses_element("click", "Place order", None, live=False) is None
    assert safety.refuses_element("click", "Search", None, live=True) is None
    assert safety.refuses_element("fill", "Order notes", None, live=True) is None


# --- card boxes ----------------------------------------------------------------


def test_card_boxes_are_known_by_their_words_or_their_autocomplete() -> None:
    assert safety.is_payment_box("Card number")
    assert safety.is_payment_box("CVV")
    assert safety.is_payment_box("Expiry date")
    assert safety.is_payment_box("", name="iban")
    assert safety.is_payment_box("Number", autocomplete="cc-number")
    assert not safety.is_payment_box("Gift card code")
    assert not safety.is_payment_box("Promo code")
    assert not safety.is_payment_box("Full name", autocomplete="name")


# --- the lock in the real loop, in real Chromium --------------------------------

SHOP = """<!doctype html><title>Checkout</title>
<h1>Checkout</h1>
<label>Card number <input id=card autocomplete=cc-number></label>
<label>Name <input id=name></label>
<button onclick="window.ordered = (window.ordered || 0) + 1;
  document.querySelector('h1').textContent = 'Thank you'">Place order</button>
"""


async def _on_shop(check) -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        # A live-looking address: not 127.0.0.1, so the lock treats it as live.
        await page.route("https://shop.example/**", lambda route: route.fulfill(
            status=200, content_type="text/html", body=SHOP))
        await page.goto("https://shop.example/checkout")
        try:
            await check(page)
        finally:
            await browser.close()


def test_attempt_move_will_not_press_an_uncleared_order_on_a_live_site() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        failure = await attempt_move(page, press("Place order"), {}, 0, before)
        assert failure is not None and "Place order" in failure
        assert await page.evaluate("window.ordered || 0") == 0

    asyncio.run(_on_shop(check))


def test_attempt_move_presses_an_order_the_person_agreed_to() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        move = press("Place order", changes=True, cleared=safety.CLEARED_BY_FINAL_SCREEN)
        await attempt_move(page, move, {}, 0, before)
        assert await page.evaluate("window.ordered || 0") == 1

    asyncio.run(_on_shop(check))


def test_attempt_move_never_types_into_a_card_box_whatever_cleared_it() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        move = Move(instruction="i", detail="", operations=[
            Operation("fill", Target("textbox", "Card number"), value_key="card")],
            expect=Expectation(), fields=[], actions=voice.actions("Go"),
            cleared=safety.CLEARED_BY_FINAL_SCREEN)
        failure = await attempt_move(page, move, {"card": "4242424242424242"}, 0, before)
        assert failure is not None
        assert await page.evaluate("document.getElementById('card').value") == ""

    asyncio.run(_on_shop(check))


def test_attempt_move_still_types_an_ordinary_box() -> None:
    async def check(page) -> None:
        _, before, _ = await perceive(page)
        await attempt_move(page, type_into("Name", "name"), {"name": "Ali"}, 0, before)
        assert await page.evaluate("document.getElementById('name').value") == "Ali"

    asyncio.run(_on_shop(check))
