"""The Verified Action Contract, through the real loop (2026-11-24, the
reliability sprint, Mission 2).

A live-looking checkout (served under https://shop.example, so the loop treats
it as a live site), a real Chromium, and only the model scripted. What has to
hold:

* a yes is to what the final screen showed: if the price, the button or the
  website changes between the screen and "Do it", nothing is pressed on the
  old yes; the screen is shown again, updated, saying what changed;
* a page that shows another quantity or edition than the goal asked for gets
  no final screen at all, and nothing is pressed;
* a "Thank you for your order" that was on the page before the press is not
  the site confirming it; and an order press whose outcome is uncertain is
  never made a second time in the run, whatever the model asks.
"""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.test_live_doing import element_id
from backend.orchestrator.test_verification import FakeConnection

ORDER = "Order The Alchemist for me, cash on delivery"

CHECKOUT = """<!doctype html><html><head><title>Book shop</title></head><body>
<h1>Your order</h1>
<p id="item">The Alchemist x 1</p>
<p>Total: <span id="total">Rs. 1450</span>, cash on delivery</p>
<button id="place" onclick="
  window.presses = (window.presses || 0) + 1;
  document.body.innerHTML =
    '<h2>Thank you for your order</h2><p>Your order no. is 4711</p>';">Place order</button>
</body></html>"""


class Shopper:
    """Presses Place order; answers with the order number once it shows."""

    label = "Gemini"

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        if "4711" in page:
            return Action(action="answer", element_id=0, value="Your order no. is 4711",
                          reasoning="The site confirms it.")
        return Action(action="click", element_id=element_id(page, "Place order"),
                      reasoning="Place the order.")


class Person(FakeConnection):
    """Answers each final screen from `answers` in turn; before answering the
    first, runs `meanwhile` on the page (the site changing under the review).
    Records how many orders the page had taken at each final screen."""

    def __init__(self, answers: list[str], meanwhile: str | None = None) -> None:
        super().__init__()
        self.answers = list(answers)
        self.meanwhile = meanwhile
        self.page = None
        self.presses_at_final: list[int] = []

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        payload = response["payload"]
        payload["input_values"] = {}
        if step.get("final"):
            self.presses_at_final.append(await self.page.evaluate("window.presses || 0"))
            if self.meanwhile is not None:
                await self.page.evaluate(self.meanwhile)
                self.meanwhile = None
            payload["action_id"] = self.answers.pop(0) if self.answers else voice.DECLINE_ID
        return response

    def finals(self) -> list[dict]:
        return [s for s in self.of("step.presented") if s.get("final")]


def run(body: str, provider, person: Person, goal: str = ORDER) -> int:
    task = Task(goal=goal, estimated_steps=6, success=None, about=About())
    presses: list[int] = []

    async def go() -> None:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            await page.route("https://shop.example/**", lambda route: route.fulfill(
                status=200, content_type="text/html", body=body))
            person.page = page
            try:
                run_ = _Run(page, person, None, None)
                await run_.open(task.goal, task.estimated_steps, "https://shop.example/order")
                await carry_out(run_, OpenGoalPlanner(provider, task), task)
                presses.append(await page.evaluate("window.presses || 0"))
            finally:
                await browser.close()
    asyncio.run(go())
    return presses[0]


def review_of(final: dict) -> dict[str, str]:
    return {d["label"]: d["value"] for d in final["final"]}


# --- a yes is to what the screen showed ---------------------------------------------

def test_a_price_changed_after_do_it_is_shown_again_and_not_pressed_on_the_old_yes() -> None:
    person = Person([voice.CONFIRM_ID, voice.CONFIRM_ID],
                    meanwhile="document.getElementById('total').textContent = 'Rs. 1650'")
    presses = run(CHECKOUT, Shopper(), person)
    finals = person.finals()
    assert len(finals) == 2, [f["instruction"] for f in finals]
    # Nothing pressed on the first yes.
    assert person.presses_at_final == [0, 0]
    changed = review_of(finals[1])
    assert "1,450" in changed.get(voice.CHANGED_SINCE, ""), changed
    assert "1650" in " ".join(changed.values())
    # Pressed once, on the second yes, to the new price.
    assert presses == 1
    assert "task.completed" in person.types()


def test_dont_on_the_updated_screen_changes_nothing() -> None:
    person = Person([voice.CONFIRM_ID, voice.DECLINE_ID],
                    meanwhile="document.getElementById('total').textContent = 'Rs. 1650'")
    presses = run(CHECKOUT, Shopper(), person)
    assert presses == 0
    assert person.payload_of("task.failed")["reason"] == voice.NOTHING_CHANGED


def test_a_button_that_changed_its_words_loses_the_yes() -> None:
    person = Person([voice.CONFIRM_ID, voice.DECLINE_ID], meanwhile=(
        "document.getElementById('place').textContent = 'Place order and pay by card'"))
    presses = run(CHECKOUT, Shopper(), person)
    assert presses == 0
    assert len(person.finals()) == 2
    assert "Place order" in review_of(person.finals()[1]).get(voice.CHANGED_SINCE, "")


def test_a_page_that_keeps_changing_stops_the_run() -> None:
    script = ("window.n = (window.n || 1450) + 100;"
              "document.getElementById('total').textContent = 'Rs. ' + window.n;")

    class Fickle(Person):
        async def receive(self, message_type, step_index=None, on_other=None):
            self.meanwhile = script
            return await super().receive(message_type, step_index, on_other)

    person = Fickle([voice.CONFIRM_ID] * 5)
    presses = run(CHECKOUT, Shopper(), person)
    assert presses == 0
    help_ = person.payload_of("help.requested")
    assert "kept changing" in help_["reason"]


# --- the page against what was asked ---------------------------------------------------

def test_a_cart_with_two_copies_gets_no_final_screen() -> None:
    body = CHECKOUT.replace("The Alchemist x 1", "The Alchemist Qty: 2")
    person = Person([voice.CONFIRM_ID])
    presses = run(body, Shopper(), person)
    assert presses == 0
    assert person.finals() == []
    reason = person.payload_of("help.requested")["reason"]
    assert "2 where you asked for 1" in reason, reason


def test_another_edition_gets_no_final_screen() -> None:
    body = CHECKOUT.replace("The Alchemist x 1", "Clean Code, 3rd Edition x 1")
    person = Person([voice.CONFIRM_ID])
    presses = run(body, Shopper(), person, goal="Order the 2nd edition of Clean Code")
    assert presses == 0
    assert person.finals() == []
    assert "edition" in person.payload_of("help.requested")["reason"]


# --- what came of the press ----------------------------------------------------------

BANNER = """<!doctype html><html><head><title>Book shop</title></head><body>
<p>Thank you for your order! 10% off your next one with code AGAIN.</p>
<h1>Your order</h1>
<p>The Alchemist x 1</p>
<p>Total: Rs. 1450, cash on delivery</p>
<button onclick="window.presses = (window.presses || 0) + 1;
  document.title = 'Book shop ' + window.presses;">Place order</button>
</body></html>"""


class Insistent:
    """The model that presses Place order whatever the page says."""

    label = "Gemini"

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        if "Place order" in page:
            return Action(action="click", element_id=element_id(page, "Place order"),
                          reasoning="Place the order.")
        return Action(action="answer", element_id=0, value="Thank you for your order",
                      reasoning="It says thank you.")


def test_a_thank_you_banner_from_before_the_press_is_not_a_confirmation() -> None:
    person = Person([voice.CONFIRM_ID] * 4)
    presses = run(BANNER, Insistent(), person)
    # Pressed once; never a second time on an uncertain outcome.
    assert presses == 1
    assert len(person.finals()) == 1
    assert "task.completed" not in person.types()
    assert person.payload_of("help.requested")["unconfirmed"] is True


# --- the independent review of 2026-11-25 (C, D, E), through the real loop --------------

FARE = CHECKOUT.replace('<p>Total: <span id="total">Rs. 1450</span>, cash on delivery</p>',
                        '<p>Price of one: Rs. 1450</p>'
                        '<p>Total: <span id="total">Rs. 1450</span>, cash on delivery</p>')


def test_a_changed_total_is_caught_though_the_old_amount_is_still_on_the_page() -> None:
    # C: "Rs. 1450" stays on the page (the price of one); the total becomes 1650.
    person = Person([voice.CONFIRM_ID, voice.DECLINE_ID],
                    meanwhile="document.getElementById('total').textContent = 'Rs. 1650'")
    presses = run(FARE, Shopper(), person)
    assert presses == 0
    assert len(person.finals()) == 2
    assert "1,650" in review_of(person.finals()[1]).get(voice.CHANGED_SINCE, "")


SWAP = ("const old = document.getElementById('place');"
        "const form = document.createElement('form');"
        "form.method = 'post'; form.action = '/subscribe';"
        "const b = document.createElement('button'); b.textContent = 'Place order';"
        "form.appendChild(b); old.replaceWith(form);")


def test_another_button_with_the_same_words_loses_the_yes() -> None:
    # D: the agreed button is replaced by one with the same words that sends
    # another form. Nothing is pressed on the old yes.
    person = Person([voice.CONFIRM_ID, voice.DECLINE_ID], meanwhile=SWAP)
    presses = run(CHECKOUT, Shopper(), person)
    assert presses == 0
    assert len(person.finals()) == 2
    assert "not the one you agreed to" in review_of(person.finals()[1]).get(
        voice.CHANGED_SINCE, "")


def test_the_same_button_drawn_again_keeps_the_yes() -> None:
    # A page that re-draws the very same button (a new node, the same effect).
    redraw = ("const old = document.getElementById('place');"
              "old.replaceWith(old.cloneNode(true));")
    person = Person([voice.CONFIRM_ID], meanwhile=redraw)
    presses = run(CHECKOUT, Shopper(), person)
    assert presses == 1
    assert len(person.finals()) == 1
    assert "task.completed" in person.types()


BARE = CHECKOUT.replace(
    "'<h2>Thank you for your order</h2><p>Your order no. is 4711</p>'",
    "'<h2>Thank you for your order</h2>'")


def test_a_bare_thank_you_is_not_said_to_be_done() -> None:
    # E: a new "Thank you for your order", no number, no item: not "done".
    person = Person([voice.CONFIRM_ID])
    presses = run(BARE, Insistent(), person)
    assert presses == 1
    assert "task.completed" not in person.types()
    help_ = person.payload_of("help.requested")
    assert help_["unconfirmed"] is True
    assert "can't be sure" in help_["reason"], help_["reason"]


# --- what an order's final screen says (2026-11-25, live Readings) ------------------------

FULL = """<!doctype html><html><head><title>Book shop</title></head><body>
<h1>Your order</h1>
<p id="item">The Alchemist</p>
<label>Qty <select id="qty" aria-label="Qty"><option>1</option><option>2</option></select></label>
<fieldset><legend>Payment</legend>
  <label><input type="radio" name="pay" checked> Cash On Delivery</label>
  <label><input type="radio" name="pay"> Credit card</label></fieldset>
<p>Delivery charges: Rs. 150</p>
<p>Total: <span id="total">Rs. 1450</span></p>
<button id="place" onclick="
  window.presses = (window.presses || 0) + 1;
  document.body.innerHTML =
    '<h2>Thank you for your order</h2><p>Your order no. is 4711</p>';">Place order</button>
</body></html>"""


def test_an_orders_final_screen_says_how_many_how_paid_and_delivery() -> None:
    # Live, 2026-11-25: Readings' final screen said the item and the total, not
    # how many, how it is paid, nor what delivery costs. Read off the page.
    person = Person([voice.DECLINE_ID])
    presses = run(FULL, Shopper(), person)
    assert presses == 0
    review = review_of(person.finals()[0])
    assert review.get("Quantity") == "1", review
    assert "Cash On Delivery" in review.get(voice.FACT_PAYING, ""), review
    assert "150" in review.get("Delivery", ""), review


def test_cash_on_delivery_with_the_total_is_not_a_delivery_charge() -> None:
    # Live Readings, 2026-11-25: the payment box says "Cash On Delivery
    # Rs.465 - Change" (the order's total); it was shown as "Delivery: Rs.465".
    from backend.orchestrator.loop import _DELIVERY_LINE
    assert _DELIVERY_LINE.search("Cash On Delivery Rs.465 - Change") is None
    assert _DELIVERY_LINE.search("Delivery charges: Rs. 150").group("amount") == "Rs. 150"
    assert _DELIVERY_LINE.search("Shipping Rs.150").group("amount") == "Rs.150"



# --- a difference SIMBA can put right before the final screen (2026-11-28) -----------------
# Live Readings, run 4: the checkout opened with "Cash On Delivery" ticked, the
# model went straight for Place Order, and the run stopped with "The page has
# cash on delivery chosen, not card". Now the planner chooses the goal's way
# first; the final screen follows, with card.

PAYS_BY_CASH = """<!doctype html><html><head><title>Book shop</title></head><body>
<h1>Your order</h1>
<p id="item">The Alchemist x 1</p>
<p>Total: <span id="total">Rs. 1450</span></p>
<div id="way"><label><input type="radio" name="pm" checked> Cash On Delivery Rs. 1450</label></div>
<button id="card" onclick="
  window.cardChosen = (window.cardChosen || 0) + 1;
  document.getElementById('way').innerHTML =
    '<label><input type=radio name=pm checked> Credit or Debit Card</label>';">Credit or Debit Card</button>
<button id="place" onclick="
  window.presses = (window.presses || 0) + 1;
  document.body.innerHTML =
    '<h2>Thank you for your order</h2><p>Your order no. is 4711</p>';">Place order</button>
</body></html>"""


def test_another_way_to_pay_on_the_page_is_put_right_before_the_final_screen() -> None:
    person = Person([voice.DECLINE_ID])
    presses = run(PAYS_BY_CASH, Shopper(), person,
                  goal="Order The Alchemist for me and pay by credit card")
    finals = person.finals()
    assert presses == 0
    assert not any("not what you asked" in str(p) for p in person.of("help.requested")), \
        person.of("help.requested")
    assert len(finals) == 1
    assert "Credit or Debit Card" in " ".join(review_of(finals[0]).values()) or \
        "card" in str(finals[0]).lower()
