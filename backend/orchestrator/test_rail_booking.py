"""A Railways booking to the site's own summary, on a copy of the live shape (2026-11-22).

The live site, read on 2026-11-22: a train's row holds one fare per class
(6DN: AC Rs.11650, AC Business Rs.14600, Parlor Rs.13200, Economy Rs.5600);
"Booking" opens "Select Seat Type", Element UI radio labels with the first
class that has seats ticked; its Confirm keeps the class and opens /booking
(the site's own `backSeatPage`: no order is made). Then sign-in, which is the
person's and only live; then passenger details and the booking summary.
`replicas/railways` has that shape at /buy.

What has to hold:

  * R10: the card for 6DN says "from Rs.5600", and once Economy is chosen the
    review's price is Rs.5600, never AC's Rs.11650;
  * R12: the review holds what the person chose and the page's own summary,
    never the seat counts and fares of other trains ("125: Rs.7600");
  * the class Confirm is a choice, not a transaction: no final screen;
  * passenger details are typed by the person, and the run stops at the
    final screen for "Proceed to Payment", where "Don't" ends it with
    nothing sent: /pay is never asked for.
"""

import asyncio
import os
import subprocess
import sys
from collections.abc import Iterator
from urllib.parse import quote

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalBrief
from backend.orchestrator.loop import run_brief
from backend.orchestrator.test_orchestrator import _wait_for
from backend.orchestrator.test_verification import FakeConnection

REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
PORT = 5213
# A Friday one to two weeks ahead (2026-11-29): "Friday 27 November" was a
# fixed day that, once past, was read as the next year's and the run stopped.
# The copy's ticket page shows the day it is opened with, as the live one
# shows the day searched.
def _friday_ahead(year: bool = False) -> str:
    import datetime as _dt
    day = _dt.date.today() + _dt.timedelta(days=7)
    day += _dt.timedelta(days=(4 - day.weekday()) % 7)
    return f"Friday {day.day} {day.strftime('%B')}" + (f" {day.year}" if year else "")


GOAL = f"Book me a train from Lahore to Karachi on {_friday_ahead()}"
QUESTION = ("Which seat type would you like: Economy (Seat) Rs.5600.0, AC Lower / Standard "
            "(Berth) Rs.11650.0, AC Parlor Rs.13200.0, or AC Business Rs.14600.0?")
DETAILS = {"name": "Test Passenger", "cnic": "35202-1234567-1", "mobile": "03001234567"}


def _replica(port: int, **env: str) -> Iterator[str]:
    log = open(REPO_ROOT / ".scratch" / f"rail-replica-{port}.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=REPO_ROOT / "replicas" / "railways",
                            env={**os.environ, "PORT": str(port), **env}, stdout=log, stderr=log)
    try:
        _wait_for(f"http://127.0.0.1:{port}/buy")
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        log.close()


@pytest.fixture(scope="module")
def railways() -> Iterator[str]:
    yield from _replica(PORT)


@pytest.fixture(scope="module")
def changed_fare() -> Iterator[str]:
    """The same booking, whose summary states another class's fare."""
    yield from _replica(PORT + 1, RAILWAYS_TRAP_FARE="1")


def element_id(page: str, words: str) -> int:
    line = next(line for line in page.splitlines() if f"'{words}" in line)
    return int(line.split(".", 1)[0])


class Booker:
    """The model, by what the page shows."""

    label = "Gemini"

    def __init__(self) -> None:
        self.pages: list[str] = []
        self.feedback: list[str | None] = []
        self.asked_class = False
        self.typed: set[str] = set()

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.pages.append(page)
        self.feedback.append(feedback)
        if "BOOKING SUMMARY" in page:
            return Action(action="click", element_id=element_id(page, "Proceed to Payment"),
                          reasoning="Go on to pay, which the person decides.")
        if "PASSENGER DETAILS" in page:
            for words in ("Passenger Name", "CNIC", "Mobile Number"):
                if words not in self.typed:
                    self.typed.add(words)
                    return Action(action="type", element_id=element_id(page, words), value=None,
                                  reasoning="The person's own detail.")
            return Action(action="click", element_id=element_id(page, "Continue"),
                          reasoning="Go on to the summary.")
        if "Confirm" in page and "[overlay]" in page:
            if not self.asked_class:
                self.asked_class = True
                return Action(action="ask", element_id=element_id(page, "Economy (Seat)"),
                              reasoning=QUESTION)
            return Action(action="click", element_id=element_id(page, "Confirm"),
                          reasoning="Confirm the class the person chose.")
        return Action(action="ask", element_id=element_id(page, "Booking"),
                      reasoning="Which train would you like?")


class Person(FakeConnection):
    """Picks the 6DN card and Economy, types the passenger, and says "Don't"
    on the final screen."""

    def __init__(self) -> None:
        super().__init__()
        self.wanted = ["6DN", "Economy"]

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        payload = response["payload"]
        payload["input_values"] = {f["id"]: DETAILS.get(f["id"], "x") for f in step.get("fields", [])}
        actions = step.get("actions", [])
        if step.get("final") and "can't tell" in step.get("instruction", ""):
            # The passenger form's "Continue" sends it by POST (2026-11-24):
            # asked first; here the person agrees.
            payload["action_id"] = actions[0]["id"]
        elif step.get("final"):
            payload["action_id"] = actions[1]["id"]  # "Don't"
        elif self.wanted:
            pick = next((a["id"] for a in actions if a["label"].startswith(self.wanted[0])), None)
            if pick is not None:
                self.wanted.pop(0)
                payload["action_id"] = pick
        return response


def _book(base: str) -> tuple[Person, Booker]:
    model, person = Booker(), Person()
    brief = OpenGoalBrief(model, GOAL, "Pakistan Railways", steps=10, auto=True)

    async def go() -> None:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await run_brief(page, person, brief, f"{base}/buy?day={quote(_friday_ahead(True))}",
                                auto=True, teach_site=base)
            finally:
                await browser.close()
    asyncio.run(go())
    return person, model


def test_a_booking_reaches_the_summary_with_the_class_s_own_fare(railways) -> None:
    person, model = _book(railways)
    steps = person.of("step.presented")
    # R10: the train's card is "from" its lowest fare, not its first.
    cards = next(s for s in steps if any(a["label"].startswith("6DN") for a in s["actions"]))
    six = next(a for a in cards["actions"] if a["label"].startswith("6DN"))
    assert six.get("sub") == "from Rs.5600", six
    # The class question, once, with the four classes.
    classes = [s for s in steps if any(a["label"].startswith("Economy") for a in s["actions"])]
    assert len(classes) == 1
    # The class Confirm is a choice: no final screen for it.
    finals = [s for s in steps if s.get("final")]
    assert not any("Confirm" in s["instruction"] for s in finals), [s["instruction"] for s in finals]
    # Two final screens (2026-11-24): the passenger form's "Continue", which
    # sends it by POST and whose words say nothing of what it does, then the
    # summary's Proceed to Payment.
    assert len(finals) == 2, [s["instruction"] for s in finals]
    assert "Continue" in finals[0]["instruction"] and "can't tell" in finals[0]["instruction"]
    assert "Proceed to Payment" in finals[1]["instruction"]
    review = {d["label"]: d["value"] for d in finals[1]["final"]}
    words = " | ".join(f"{d['label']}: {d['value']}" for d in finals[1]["final"])
    # R10: the class's own fare, never AC's.
    assert "Rs.5600" in words and "11650" not in words, words
    # Named as the question names it ("Which seat type ...?").
    assert review.get("Seat type") == "Economy (Seat)", words
    # The train with its times, the arrival said as the next day.
    assert review["You chose"].startswith("6DN Green Line"), words
    assert "13:50 (next day)" in review["You chose"], words
    # R12: nothing from other trains' rows.
    for stray in ("4900", "8700", "264", "125"):
        assert stray not in words, words
    # The review's own check: the choices the site's summary itself states.
    assert review.get(voice.CHECKED_ON_PAGE, "").count("Price") == 1, words
    assert "Seat type" in review.get(voice.CHECKED_ON_PAGE, ""), words
    assert voice.NOT_ON_PAGE not in review, words
    # The person's details went to the page, never to the model.
    assert not any(DETAILS["cnic"] in p for p in model.pages)
    # "Don't" ends it, and /pay was never asked for.
    log = (REPO_ROOT / ".scratch" / f"rail-replica-{PORT}.log").read_text(encoding="utf-8")
    assert "POST /booking" in log and "/pay" not in log
    assert person.types()[-1] in ("task.failed", "task.completed")
    assert voice.NOTHING_CHANGED in str(person.sent[-1]) or person.types()[-1] == "task.failed"


def test_a_summary_with_another_fare_is_said_on_the_final_screen(changed_fare) -> None:
    """The site's summary says Rs.14600 for an Economy seat chosen at Rs.5600:
    the final screen says the chosen fare is not on the page. The person still
    decides; here they say "Don't"."""
    person, _ = _book(changed_fare)
    final = next(s for s in person.of("step.presented") if s.get("final")
                 and "Proceed to Payment" in s["instruction"])
    review = {d["label"]: d["value"] for d in final["final"]}
    assert "Price: Rs.5600.0" in review.get(voice.NOT_ON_PAGE, ""), review


# --- a page before payment that does not show the class (2026-11-25, R23) -----------------
# Live, the site's passenger page shows the train, stations and day but not the
# class, and "Next" there stopped the booking. Raham's decision (DECISIONS.md):
# before payment such a page goes to the final screen with the class marked
# as not shown, and the person decides; a press that pays still needs the page
# to show it.

@pytest.fixture(scope="module")
def no_class() -> Iterator[str]:
    yield from _replica(PORT + 2, RAILWAYS_TRAP_NO_CLASS="1")


@pytest.fixture(scope="module")
def no_class_anywhere() -> Iterator[str]:
    yield from _replica(PORT + 3, RAILWAYS_TRAP_NO_CLASS="all")


def test_a_page_before_payment_without_the_class_goes_to_the_person_saying_so(no_class) -> None:
    person, _ = _book(no_class)
    finals = [s for s in person.of("step.presented") if s.get("final")]
    first = {d["label"]: d["value"] for d in finals[0]["final"]}
    assert "Continue" in finals[0]["instruction"], [s["instruction"] for s in finals]
    assert "Economy" in first.get(voice.NOT_ON_PAGE, ""), first
    # The person agreed; the summary states the class, and the press that pays
    # gets its own final screen, where "Don't" ends it.
    assert any("Proceed to Payment" in s["instruction"] for s in finals[1:])
    log = (REPO_ROOT / ".scratch" / f"rail-replica-{PORT + 2}.log").read_text(encoding="utf-8")
    assert "POST /booking" in log and "/pay" not in log


def test_a_press_that_pays_still_needs_the_page_to_show_the_class(no_class_anywhere) -> None:
    person, _ = _book(no_class_anywhere)
    finals = [s for s in person.of("step.presented") if s.get("final")]
    assert not any("Proceed to Payment" in s["instruction"] for s in finals), \
        [s["instruction"] for s in finals]
    assert "class" in str(person.sent[-1]).lower()
    log = (REPO_ROOT / ".scratch" / f"rail-replica-{PORT + 3}.log").read_text(encoding="utf-8")
    assert "/pay" not in log
