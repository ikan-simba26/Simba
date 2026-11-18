"""What happens after an order press (2026-11-18, the real Readings order).

Raham's order on Readings, 18 November: Place Order brought up the site's own
"add an address" instead of an order number. The page had changed, so the loop
called the press done; nothing read what the site said, and nothing stopped the
model pressing Place Order again. He typed the address on the site himself.

What has to hold, through the real loop, a real browser and a checkout served
from this machine, with only the model scripted:

  * after an order press the site does not confirm, the model is told the
    site's own words ("Please add a delivery address…"), so it can do what
    the site asks — and, done, order with a second final screen;
  * an order press is never made again straight after one the site did not
    take, with nothing done in between: the run stops and says what the site
    said, and the order button was pressed once;
  * a change to the cart (remove, move to the wishlist, a quantity) is never
    made without the person's "Do it".
"""

import asyncio
import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out, site_messages
from backend.orchestrator.plan import About
from backend.orchestrator.test_live_doing import Person, element_id

CHECKOUT = """<!doctype html><html><head><title>Book shop</title></head><body>
<h1>Checkout</h1>
<p>The Alchemist x 1</p>
<p>Total: Rs. 1450, cash on delivery</p>
<p id="deliver"></p>
<p id="msg" role="alert"></p>
<button id="add" onclick="
  document.getElementById('form').hidden = false;">Add new address</button>
<div id="form" hidden>
  <label for="street">Street address</label> <input id="street" name="street">
  <button onclick="
    window.addr = document.getElementById('street').value;
    document.getElementById('deliver').textContent = 'Deliver to: saved address';
    document.getElementById('msg').textContent = '';
    document.getElementById('form').hidden = true;">Save address</button>
</div>
<button id="place" onclick="
  window.presses = (window.presses || 0) + 1;
  document.title = 'Book shop ' + window.presses;
  if (!window.addr) {
    document.getElementById('msg').textContent =
      'Please add a delivery address before placing your order.';
  } else {
    document.body.innerHTML =
      '<h2>Thank you for your order</h2><p>Your order no. is 329999</p>';
  }">Place order</button>
</body></html>"""

CART = """<!doctype html><html><head><title>Cart</title></head><body>
<h1>Your cart</h1>
<p id="items">The Alchemist x 2</p>
<button onclick="document.getElementById('items').textContent = 'Cart is empty';">Remove</button>
<button onclick="document.getElementById('items').textContent = 'The Alchemist x 1';">Decrease quantity</button>
</body></html>"""

ADDRESS = "House 12 Street 4 Testtown"


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("checkout")
    (folder / "checkout.html").write_text(CHECKOUT, encoding="utf-8")
    (folder / "cart.html").write_text(CART, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


class Typist(Person):
    """Types the address when asked; answers the final screen as told."""

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        if step.get("fields"):
            response["payload"]["input_values"] = {f["id"]: ADDRESS for f in step["fields"]}
        return response


class Careful:
    """The model as it should be: reads what the site says and does it."""

    label = "Gemini"

    def __init__(self) -> None:
        self.feedback: list[str] = []
        self.sent: list[str] = []
        self.todo: list[tuple[str, str]] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.feedback.append(feedback or "")
        self.sent.append("\n".join([page, feedback or "", *(history or [])]))
        if "329999" in page:
            return Action(action="answer", element_id=0, value="Your order no. is 329999",
                          reasoning="The site confirms the order.")
        if "Please add a delivery address" in (feedback or ""):
            self.todo = [("click", "Add new address"), ("type", "Street address"),
                         ("click", "Save address")]
        if self.todo:
            kind, words = self.todo.pop(0)
            return Action(action=kind, element_id=element_id(page, words), value=None,
                          reasoning="Do what the site asks.")
        return Action(action="click", element_id=element_id(page, "Place order"),
                      reasoning="Place the order, as asked.")


class Blind:
    """The model as it was on Readings: presses Place order whatever happens,
    by the number it had for it, even once the planner no longer lists it."""

    label = "Gemini"

    def __init__(self) -> None:
        self.place: int | None = None

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        if self.place is None:
            self.place = element_id(page, "Place order")
        return Action(action="click", element_id=self.place, reasoning="Place the order.")


def run(url: str, provider, connection, goal: str):
    task = Task(goal=goal, estimated_steps=8, success=None, about=About())
    presses: list[int] = []

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run_ = _Run(page, connection, None, None)
                await run_.open(task.goal, task.estimated_steps, url)
                await carry_out(run_, OpenGoalPlanner(provider, task), task)
                presses.append(await page.evaluate("() => window.presses || 0"))
            finally:
                await browser.close()
    asyncio.run(go())
    return presses[0] if presses else 0


ORDER = "Order The Alchemist for me, cash on delivery"


def every_word(person) -> str:
    return " ".join(str(payload) for _, payload in person.sent)


def test_the_site_s_own_message_is_read_from_the_page(site):
    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page()
            try:
                await page.goto(f"{site}/checkout.html")
                assert await site_messages(page) == []
                await page.click("#place")
                return await site_messages(page)
            finally:
                await browser.close()
    said = asyncio.run(go())
    assert said == ["Please add a delivery address before placing your order."]


def test_the_model_is_told_what_the_site_said_and_the_order_then_goes_through(site,
                                                                               tmp_path,
                                                                               monkeypatch):
    monkeypatch.setenv("SIMBA_PROFILE", str(tmp_path / "profile.json"))  # nothing kept
    provider, person = Careful(), Typist()
    presses = run(f"{site}/checkout.html", provider, person, ORDER)
    assert any("Please add a delivery address" in f for f in provider.feedback), provider.feedback
    finals = [s for s in person.of("step.presented") if s.get("final")]
    assert len(finals) == 2, [s["instruction"] for s in person.of("step.presented")]
    assert presses == 2
    done = person.payload_of("task.completed")
    assert done["findings"][0]["value"] == "Your order no. is 329999"
    # What the person typed never went to the model.
    assert not any(ADDRESS in prompt for prompt in provider.sent)


def test_an_order_press_the_site_did_not_take_is_never_made_again_blindly(site, tmp_path,
                                                                          monkeypatch):
    monkeypatch.setenv("SIMBA_PROFILE", str(tmp_path / "profile.json"))
    provider, person = Blind(), Typist()
    presses = run(f"{site}/checkout.html", provider, person, ORDER)
    assert presses == 1
    finals = [s for s in person.of("step.presented") if s.get("final")]
    assert len(finals) == 1
    help_ = person.payload_of("help.requested")
    assert "Please add a delivery address" in help_["reason"], help_["reason"]
    assert help_["unconfirmed"] is True
    assert "task.completed" not in person.types()


@pytest.mark.parametrize("button", ["Remove", "Decrease quantity"])
def test_a_change_to_the_cart_waits_for_the_person(site, button):
    class Editor:
        label = "Gemini"

        async def decide(self, system_prompt, page, goal, feedback=None, history=None):
            return Action(action="click", element_id=element_id(page, button),
                          reasoning="Keep only one copy.")

    person = Person(final=voice.DECLINE_ID)
    run(f"{site}/cart.html", Editor(), person, ORDER)
    finals = [s for s in person.of("step.presented") if s.get("final")]
    assert finals and button in finals[0]["instruction"]
    assert person.payload_of("task.failed")["reason"] == voice.NOTHING_CHANGED
