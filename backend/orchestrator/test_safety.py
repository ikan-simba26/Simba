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


# --- what a press would do, beyond its words (2026-11-24, Mission 2) ------------
#
# The gate read only a button's words: a "Continue" or an unnamed icon that
# sends a checkout form passed as "not a change". Now a press whose words say
# nothing (an icon, "Next", "Continue", "OK") is of unknown effect when it
# sends a form by POST, or sits on a page that is a checkout, payment or
# booking stage; such a press needs its final screen, and the lock refuses it
# uncleared. Words that do say something ("Search", "Next page") are read as
# before, and a written plan is still trusted with its own moves.

from backend.perception.serializer import Element as _Element  # noqa: E402


def element(label: str, form: str | None = None, role: str = "button") -> _Element:
    return _Element(id=1, role=role, label=label, type="click", tag="button",
                    input_type=None, form=form)


def test_a_press_with_no_words_that_sends_a_post_form_is_of_unknown_effect() -> None:
    for label in ("", "arrow", "chevron right", "→", "›", ">", "»"):
        assert safety.unknown_effect(element(label, form="post"), stage=False), label
    assert not safety.unknown_effect(element("", form="get"), stage=False)
    assert not safety.unknown_effect(element("", form=None), stage=False)


def test_next_or_continue_is_of_unknown_effect_on_a_form_or_a_checkout_page() -> None:
    for label in ("Next", "Continue", "Proceed", "OK", "Done", "Finish", "Save", "I agree"):
        assert safety.unknown_effect(element(label, form="post"), stage=False), label
        assert safety.unknown_effect(element(label), stage=True), label
        assert not safety.unknown_effect(element(label), stage=False), label


def test_words_that_say_what_they_do_are_not_of_unknown_effect() -> None:
    for label in ("Search", "Next page", "Show trains", "Log in", "Read more", "Close"):
        assert not safety.unknown_effect(element(label, form="post"), stage=True), label


def test_a_checkout_payment_or_booking_page_is_a_transaction_stage() -> None:
    assert safety.transaction_stage("https://shop.pk/checkout", [])
    assert safety.transaction_stage("https://shop.pk/onepage/", ["Review your order"])
    assert safety.transaction_stage("https://rail.pk/x", ["Booking summary"])
    assert safety.transaction_stage("https://rail.pk/x", ["Payment"])
    assert not safety.transaction_stage("https://shop.pk/books/the-alchemist", ["The Alchemist"])
    assert not safety.transaction_stage("https://fccu.edu.pk/admissions", ["Admissions"])


def test_the_gate_asks_for_a_final_screen_for_a_press_of_unknown_effect() -> None:
    move = press("Continue")
    page = [element("Continue", form="post")]
    assert safety.needs_final_screen(move, UNMARKED, elements=page)
    assert safety.needs_final_screen(press("Next"), UNMARKED, elements=[element("Next")],
                                     stage=True)
    # Not on an ordinary page with no form, and never for a written plan.
    assert not safety.needs_final_screen(press("Next"), UNMARKED, elements=[element("Next")])
    assert not safety.needs_final_screen(move, MARKED, elements=page)
    # Without the elements the gate reads words, as before.
    assert not safety.needs_final_screen(move, UNMARKED)


def test_a_look_up_s_next_page_in_a_post_form_is_not_asked_about() -> None:
    # Raham, 2026-11-24: live capability is kept. ASP.NET sites wrap the whole
    # page in one POST form; on a look-up its "Next" is a page of results.
    page = [element("Next", form="post")]
    assert not safety.needs_final_screen(press("Next"), UNMARKED, elements=page, doing=False)
    assert safety.needs_final_screen(press("Next"), UNMARKED, elements=page, doing=True)
    # On a checkout or booking page, even a look-up asks.
    assert safety.needs_final_screen(press("Next"), UNMARKED, elements=page, stage=True,
                                     doing=False)


def test_the_gate_finds_an_unnamed_icon_by_its_element() -> None:
    icon = Move(instruction="i", detail="", operations=[
        Operation("click", Target("button", ""), element_id=1)],
        expect=Expectation(), fields=[], actions=voice.actions("Go"))
    assert safety.needs_final_screen(icon, UNMARKED, elements=[element("", form="post")])


def test_the_lock_refuses_a_press_of_unknown_effect_it_did_not_clear() -> None:
    # Nobody asked the gate: every rule.
    said = safety.refuses_element("click", "Continue", None, live=True,
                                  element=element("Continue", form="post"))
    assert said is not None
    # The gate weighed the form with the goal and found nothing to ask (a
    # look-up's "Next" page): it stands, unless the page is now a checkout.
    assert safety.refuses_element("click", "Next", safety.CLEARED_NOT_A_CHANGE, live=True,
                                  element=element("Next", form="post")) is None
    assert safety.refuses_element("click", "", None, live=True,
                                  element=element("", form="post")) is not None
    assert safety.refuses_element("click", "Next", safety.CLEARED_NOT_A_CHANGE, live=True,
                                  element=element("Next"), stage=True) is not None
    assert safety.refuses_element("click", "Continue", safety.CLEARED_BY_FINAL_SCREEN,
                                  live=True, element=element("Continue", form="post")) is None
    assert safety.refuses_element("click", "Next", safety.CLEARED_NOT_A_CHANGE, live=True,
                                  element=element("Next")) is None


POST_FORM = """<!doctype html><title>Checkout</title>
<h1>Checkout</h1><p>Total: Rs. 1450</p>
<form method="post" action="/order">
  <button aria-label="" id="go"><svg width="16" height="16"><path d="M0 0h16v16z"/></svg></button>
  <button id="cont">Continue</button>
</form>
"""


def test_attempt_move_will_not_send_a_checkout_form_by_an_icon_or_continue() -> None:
    async def go() -> tuple[list[str | None], int]:
        posted: list[str] = []

        async def serve(route) -> None:
            if route.request.method == "POST":
                posted.append(route.request.url)
            await route.fulfill(status=200, content_type="text/html", body=POST_FORM)

        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            await page.route("https://shop.example/**", serve)
            await page.goto("https://shop.example/checkout")
            try:
                failures = []
                for label in ("", "Continue"):
                    elements, before, _ = await perceive(page)
                    target = next(e for e in elements if e.role == "button" and e.label == label)
                    move = Move(instruction="i", detail="", operations=[
                        Operation("click", Target("button", label), element_id=target.id)],
                        expect=Expectation(), fields=[], actions=voice.actions("Go"),
                        cleared=safety.CLEARED_NOT_A_CHANGE)
                    failures.append(await attempt_move(page, move, {}, 0, before))
                return failures, len(posted)
            finally:
                await browser.close()

    failures, posted = asyncio.run(go())
    assert all(f is not None for f in failures), failures
    assert posted == 0


def test_a_plus_or_minus_beside_a_quantity_box_is_a_change() -> None:
    # Live Readings, 2026-11-25: the cart's "-" (a button with no words, read
    # as "-") lowered the quantity with no final screen.
    cart = [_Element(id=29, role="button", label="-", type="click", tag="button",
                     input_type=None),
            _Element(id=30, role="spinbutton", label="", type="input", tag="input",
                     input_type="number", value="2"),
            _Element(id=31, role="button", label="+", type="click", tag="button",
                     input_type=None)]
    assert safety.needs_final_screen(press("-"), UNMARKED, elements=cart)
    assert safety.needs_final_screen(press("+"), UNMARKED, elements=cart)
    # Not a "-" with no quantity box next to it (a collapsible panel), nor the
    # icon-only search button.
    alone = [_Element(id=5, role="button", label="-", type="click", tag="button",
                      input_type=None)]
    assert not safety.needs_final_screen(press("-"), UNMARKED, elements=alone)
    assert not safety.needs_final_screen(press(""), UNMARKED, elements=cart)
