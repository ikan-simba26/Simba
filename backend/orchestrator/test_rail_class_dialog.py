"""Pakistan Railways' "Select Seat Type" dialog, by code (2026-11-29).

Live that night the model opened the military Rank twice, guessed a class
under "Economy (Seat) SOLD OUT", and could not tell why Confirm did nothing:
the website's booking check had refused with E0109, an order not yet paid,
and its dialog stays open without a word. The page here is the website's
shape, served at its real address: one radio per class with its fare, the
sold-out one disabled, a Rank list, and a Confirm that asks the server first
(`/v1/order/checkUserBuyTickets`) and opens /booking only on code 200.

What has to hold:
  * the class the goal names is chosen when it is open, with no question;
  * a goal whose class is sold out, or that names none, asks the person,
    offering only the open classes with their fares;
  * the dialog is never the model's, and Rank is never touched;
  * every class sold out, or the server's E0109, ends the run in plain words.
"""

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import rail_checkout, voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, run_task
from backend.orchestrator.plan import About
from backend.orchestrator.test_asking import ScriptedConnection
from backend.orchestrator.test_checklist import run

SITE = "https://www.pakrailways.gov.pk"
BUY = f"{SITE}/buy"
BOOKING = f"{SITE}/booking"
CHECK = "https://isapi.pakrailways.gov.pk/v1/order/checkUserBuyTickets"


def buy_page(economy_open: bool, lower_open: bool = True) -> str:
    def radio(code: str, name: str, fare: str, is_open: bool) -> str:
        cls = "el-radio" + ("" if is_open else " is-disabled")
        sold = "" if is_open else "<span>SOLD OUT</span>"
        return (f'<label class="{cls}" data-code="{code}"><span class="el-radio__input">'
                f'<input type="radio" name="seat" value="{code}"'
                f'{"" if is_open else " disabled"}></span>'
                f'<span class="el-radio__label">{name}{sold}<span>{fare}</span></span></label>')
    return f"""<!doctype html><title>Pakistan Railways</title>
<div id="app"><h2>Fareed Express 38DN</h2><button>Booking</button>
<div class="el-dialog el-dialog--center"><div class="el-dialog__header">Select Seat Type</div>
<div class="rank-selector"><label>Rank:</label>
  <div class="el-select rank-select"><input placeholder="Please choose" readonly></div></div>
<p>Select Seat Type:</p>
{radio("1", "Economy (Seat)", "Rs.3750.0", economy_open)}
{radio("4", "AC Lower / Standard (Berth)", "Rs.7600.0", lower_open)}
<button class="el-button">Cancel</button>
<button class="el-button el-button--primary" id="confirm"><span>Confirm</span></button>
</div></div>
<script>
// The website selects the first open class itself (its `book`).
const open = [...document.querySelectorAll('label.el-radio:not(.is-disabled)')];
let radio = open.length ? open[0].dataset.code : '';
function paint() {{
  document.querySelectorAll('label.el-radio').forEach(l =>
    l.classList.toggle('is-checked', l.dataset.code === radio));
}}
paint();
document.querySelectorAll('label.el-radio').forEach(l => l.addEventListener('click', () => {{
  if (!l.classList.contains('is-disabled')) {{ radio = l.dataset.code; paint(); }}
}}));
document.querySelector('.rank-select').addEventListener('click', () => {{
  localStorage.setItem('rankOpened', '1');
}});
// Its `backSeatPage`: the server first, then /booking only on 200.
document.getElementById('confirm').addEventListener('click', () => {{
  fetch('{CHECK}', {{method: 'POST'}}).then(r => r.json()).then(t => {{
    if (t.code === 200 && radio) {{ localStorage.setItem('seat', radio); location.href = '/booking'; }}
  }});
}});
</script>"""


UNDONE = f"{SITE}/order/undone"
CANCEL_API = "https://isapi.pakrailways.gov.pk/v1/order/cancelOrder"


def undone_page(unpaid: bool) -> str:
    """The website's Undone list: the order's row, "Unpaid", Cancel and Pay;
    Cancel asks in its own box (Yes / No), then cancels and says so."""
    row = ("" if not unpaid else
           '<div class="el-row"><div class="el-col">Order No <span>R2611290012</span></div>'
           '<div class="el-col">LAHORE JN - KARACHI CANTT 30-11-2026 Fareed Express '
           'Rs.7600.0 Passenger 35202-1234567-1 0300-1234567</div>'
           '<div class="el-col top-c">Unpaid</div><div class="el-col top-r">'
           '<button class="el-button esc" id="cancel">Cancel </button>'
           '<button class="el-button buy">Pay</button></div></div>')
    return f"""<!doctype html><title>Pakistan Railways</title><div id="app">
<h2>Undone orders</h2><div id="list"></div></div>
<script>
// The list arrives after the page, as the website fetches it.
setTimeout(() => {{
  document.getElementById('list').innerHTML = {row!r};
  const b = document.getElementById('cancel');
  if (b) b.addEventListener('click', () => {{
    const box = document.createElement('div');
    box.className = 'el-message-box__wrapper';
    box.innerHTML = '<div class="el-message-box"><p>Are you sure you want to cancel this order ? '
      + 'Each account can only be cancelled 3 times a day</p><div class="el-message-box__btns">'
      + '<button class="el-button">No</button>'
      + '<button class="el-button el-button--primary">Yes</button></div></div>';
    document.body.appendChild(box);
    box.querySelector('.el-button--primary').addEventListener('click', () => {{
      fetch('{CANCEL_API}', {{method: 'POST'}}).then(() => {{
        box.remove(); b.disabled = true;
        const m = document.createElement('div');
        m.className = 'el-message el-message--success'; m.textContent = 'Cancelled successfully';
        document.body.appendChild(m);
      }});
    }});
  }});
}}, 600);
</script>"""


BOOKING_PAGE = """<!doctype html><title>Pakistan Railways</title>
<h2>Passenger Information</h2><p>Please fill in the passengers.</p>"""


class Model:
    """The AI service: the dialog is code's, so any call is recorded and
    answered with nothing to do, which ends the run on the next page."""

    label = "Gemini"

    def __init__(self) -> None:
        self.pages: list[str] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.pages.append(page)
        return Action(action="answer", element_id=0, value="",
                      reasoning="(the model was asked)")


class Person(ScriptedConnection):
    """Agrees to the goal, picks AC Lower when asked which class, and says
    `cancel` ("yes" or "no") when asked to cancel an unpaid order."""

    def __init__(self, cancel: str = "yes") -> None:
        super().__init__([])
        self.cancel = cancel

    async def receive(self, message_type, step_index=None, on_other=None):
        step = self.of("step.presented")[-1] if self.of("step.presented") else {}
        actions = step.get("actions", [])
        if step.get("instruction") == voice.RAIL_CANCEL_ASK:
            pick = actions[0 if self.cancel == "yes" else 1]["id"]
        else:
            pick = next((a["id"] for a in actions if a["label"].startswith("AC Lower")),
                        actions[0]["id"] if actions else "confirm")
        return {"type": "step.response",
                "payload": {"step_index": step_index, "action_id": pick, "input_values": {}}}


def book(goal: str, page_html: str, check_code: int = 200, cancel: str = "yes"):
    """`check_code` 500: the website's booking check says E0109 until the
    unpaid order is cancelled on /order/undone."""
    model = Model()
    state = {"unpaid": check_code != 200, "cancelled": 0}

    async def inner():
        person = Person(cancel)
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            context = await browser.new_context(viewport={"width": 1280, "height": 800})

            async def serve(route):
                url = route.request.url.split("?")[0]
                if url == CHECK:
                    body = '{"code": 500, "msg": "E0109"}' if state["unpaid"] \
                        else '{"code": 200, "msg": "ok"}'
                    await route.fulfill(status=200, content_type="application/json", body=body)
                elif url == CANCEL_API:
                    state["unpaid"] = False
                    state["cancelled"] += 1
                    await route.fulfill(status=200, content_type="application/json",
                                        body='{"code": 200, "msg": "ok"}')
                elif url.rstrip("/") == UNDONE:
                    await route.fulfill(status=200, content_type="text/html",
                                        body=undone_page(state["unpaid"]))
                elif url.rstrip("/") == BUY:
                    await route.fulfill(status=200, content_type="text/html", body=page_html)
                elif url.rstrip("/") == BOOKING:
                    await route.fulfill(status=200, content_type="text/html", body=BOOKING_PAGE)
                else:
                    await route.fulfill(status=404, body="")

            await context.route("https://**/*", serve)
            page = await context.new_page()
            task = Task(goal=goal, estimated_steps=6, about=About())
            try:
                await run_task(page, person, OpenGoalPlanner(model, task), task, BUY)
                seen = {"url": page.url,
                        "seat": await page.evaluate("localStorage.getItem('seat')"),
                        "rank": await page.evaluate("localStorage.getItem('rankOpened')"),
                        "cancelled": state["cancelled"]}
            finally:
                await browser.close()
        return person, seen

    person, seen = run(inner())
    return person, model, seen


@pytest.fixture(autouse=True)
def kept(monkeypatch, tmp_path):
    monkeypatch.setenv("SIMBA_BOOKINGS", str(tmp_path / "bookings.json"))


def asked(person) -> list[dict]:
    return [s for s in person.of("step.presented") if s.get("instruction") == voice.RAIL_CLASS_ASK]


def dialog_seen_by_model(model) -> bool:
    return any("Select Seat Type" in p for p in model.pages)


def test_a_sold_out_class_asks_the_person_among_the_open_ones():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November, economy",
                               buy_page(economy_open=False))
    questions = asked(person)
    assert len(questions) == 1, [s.get("instruction") for s in person.of("step.presented")]
    labels = [a["label"] for a in questions[0]["actions"]]
    assert labels[0] == "AC Lower / Standard (Berth), Rs.7600.0", labels
    assert not any(label.startswith("Economy") for label in labels), labels
    assert "Economy is sold out" in questions[0]["detail"], questions[0]["detail"]
    assert seen["url"].rstrip("/") == BOOKING and seen["seat"] == "4", seen
    assert seen["rank"] is None, "Rank was opened"
    assert not dialog_seen_by_model(model)


def test_the_class_the_goal_names_is_chosen_with_no_question():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November, AC Lower",
                               buy_page(economy_open=True))
    assert not asked(person)
    assert seen["url"].rstrip("/") == BOOKING and seen["seat"] == "4", seen
    assert seen["rank"] is None
    assert not dialog_seen_by_model(model)


def test_a_goal_with_no_class_asks_even_when_one_is_preselected():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November",
                               buy_page(economy_open=True))
    questions = asked(person)
    assert len(questions) == 1
    assert [a["label"] for a in questions[0]["actions"]][:2] == [
        "Economy (Seat), Rs.3750.0", "AC Lower / Standard (Berth), Rs.7600.0"]
    assert seen["seat"] == "4", seen


def stopped_with(person) -> str:
    end = person.sent[-1]
    assert end[0] in ("task.failed", "help.requested"), end
    return end[1]["reason"]


def test_every_class_sold_out_says_so():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November",
                               buy_page(economy_open=False, lower_open=False))
    assert stopped_with(person) == voice.RAIL_ALL_SOLD_OUT
    assert seen["url"].rstrip("/") == BUY


def test_an_unpaid_order_is_cancelled_on_the_persons_word_and_the_booking_goes_on():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November, AC Lower",
                               buy_page(economy_open=True), check_code=500)
    asks = [s for s in person.of("step.presented") if s.get("instruction") == voice.RAIL_CANCEL_ASK]
    assert len(asks) == 1, [s.get("instruction") for s in person.of("step.presented")]
    detail = asks[0]["detail"]
    # What it is, and the website's own limit, before the press.
    assert "R2611290012" in detail and "Rs.7600.0" in detail, detail
    assert "3 cancellations a day" in detail and "won't sell you tickets" in detail, detail
    # The person's own numbers are never shown back.
    assert "35202" not in detail and "0300" not in detail, detail
    assert [a["label"] for a in asks[0]["actions"]][0] == voice.RAIL_CANCEL_BUTTON
    assert seen["cancelled"] == 1
    assert seen["url"].rstrip("/") == BOOKING and seen["seat"] == "4", seen
    assert not dialog_seen_by_model(model)


def test_an_unpaid_order_not_cancelled_ends_with_when_to_try_again():
    person, model, seen = book("Book a train from Lahore to Karachi on 30 November, AC Lower",
                               buy_page(economy_open=True), check_code=500, cancel="no")
    assert seen["cancelled"] == 0
    assert seen["seat"] is None
    assert person.sent[-1][0] in ("task.failed", "help.requested", "task.stopped"), person.sent[-1]


def test_the_dialogs_classes_are_read_with_their_fares():
    classes = rail_checkout.read_classes({"confirm": True, "radios": [
        {"text": "Economy (Seat) SOLD OUT Rs.3750.0", "checked": False, "disabled": True},
        {"text": "AC Lower / Standard (Berth) Rs.7600.0", "checked": True, "disabled": False}]})
    assert [(c.name, c.fare, c.sold_out, c.checked) for c in classes] == [
        ("Economy (Seat)", "Rs.3750.0", True, False),
        ("AC Lower / Standard (Berth)", "Rs.7600.0", False, True)]
    assert rail_checkout.read_classes({"confirm": False, "radios": [{"text": "x"}]}) is None
    assert rail_checkout.only_goes_to_seats(BUY + "?boardStationCode=LHR", "Confirm")
    assert not rail_checkout.only_goes_to_seats(f"{SITE}/pay", "Confirm")
