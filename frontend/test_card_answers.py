"""What an answer puts on the card that builds, found in the real window on 2026-11-20.

  * "Yes, that's right" to a journey read back is agreement, not a place: it
    had filled the ticket's To;
  * an answer the backend refuses (the same question back, with a note) comes
    off the card and out of "So far": a bill's "abc12" had stayed as its
    reference;
  * "Bill: AUG 2026" on a final screen is the month, not the amount; and a
    second final screen (the pay screen) keeps what the first one said.

Requires `npm run build` in frontend/ first; skipped otherwise.
"""

from test_build_card import (  # noqa: F401  (fixtures)
    STOP, backend, page, rows, start, started, static_site, step)

READ_BACK = step(4, "Lahore Jn. to Karachi Cantt, tomorrow, 21 November 2026.", actions=[
    {"id": "choice:0", "label": "Yes, that's right", "kind": "primary"},
    {"id": "choice:1", "label": "No, change something", "kind": "secondary"}, STOP])
AFTER = step(5, "Which train would you like?", actions=[
    {"id": "choice:0", "label": "6DN", "kind": "primary", "sub": "20:40"}, STOP])

REFERENCE = step(1, "What is the reference number on your bill?", fields=[
    {"id": "ref", "label": "Reference number", "type": "text", "value": ""}],
    actions=[{"id": "confirm", "label": "Use this number", "kind": "primary"}, STOP])
AGAIN = {**REFERENCE, "step_index": 2, "note": "That doesn't look like a 14-digit reference number."}

BILL_FINAL = step(5, "I'll open the card payment page for this bill.", final=[
    {"label": "Amount", "value": "Rs 14,382"}, {"label": "Bill", "value": "AUG 2026"},
    {"label": "Due", "value": "15 September 2026"},
    {"label": "Reference number", "value": "04141234567890"}],
    actions=[{"id": "confirm", "label": "Go to card payment", "kind": "primary"},
             {"id": "decline", "label": "Don't pay", "kind": "primary"}])
PAY_FINAL = step(6, "You've entered your card. I'll press Pay now.", final=[
    {"label": "Amount", "value": "Rs 14,382"}, {"label": "Website", "value": "127.0.0.1:5100"}],
    actions=[{"id": "confirm", "label": "Pay now", "kind": "primary"},
             {"id": "decline", "label": "Don't pay", "kind": "primary"}])


def test_agreeing_to_a_read_back_is_not_a_place(page, static_site, backend) -> None:
    goal = "Find trains to Karachi tomorrow"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", READ_BACK), ("step.presented", AFTER)], goal=goal)
    page.get_by_role("button", name="Yes, that's right").click()
    page.wait_for_selector("text=Which train would you like?")
    assert rows(page)["to"] == "Karachi"
    assert "Yes, that's right" not in page.locator("[data-testid=the-card]").inner_text()


def test_a_refused_answer_comes_off_the_card(page, static_site, backend) -> None:
    goal = "Check my electricity bill"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", REFERENCE), ("step.presented", AGAIN)], goal=goal)
    page.fill("input[aria-label='Reference number']", "abc12")
    page.get_by_role("button", name="Use this number").click()
    page.wait_for_selector("text=That doesn't look like a 14-digit reference number.")
    assert rows(page)["reference"] in ("", "waiting")
    assert "abc12" not in page.locator("body").inner_text()


def test_the_bill_month_is_not_its_amount_and_the_pay_screen_keeps_the_due_date(
        page, static_site, backend) -> None:
    goal = "Check my electricity bill"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", BILL_FINAL), ("step.presented", PAY_FINAL)],
          goal=goal)
    page.wait_for_selector("text=Go to card payment")
    assert rows(page)["amount"] == "Rs 14,382"
    page.get_by_role("button", name="Go to card payment").click()
    page.wait_for_selector("text=Pay now")
    found = rows(page)
    assert found["amount"] == "Rs 14,382" and found["due"] == "15 September 2026"


STATION = step(2, "Which Lahore station do you mean?", actions=[
    {"id": "choice:0", "label": "Lahore Jn.", "kind": "primary"},
    {"id": "choice:1", "label": "Lahore Cantt", "kind": "primary"}, STOP])


def test_a_station_chosen_for_a_named_city_is_that_place_and_a_train_is_a_train(
        page, static_site, backend) -> None:
    # 2026-11-20, live: "Lahore Jn." filled the line called "Bus" on a train goal.
    goal = "trains from Lahore to Rawalpindi tomorrow"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", STATION), ("step.presented", AFTER)], goal=goal)
    page.get_by_role("button", name="Lahore Jn.").click()
    page.wait_for_selector("text=Which train would you like?")
    found = rows(page)
    assert found["from"] == "Lahore Jn." and found["to"] == "Rawalpindi"
    assert found["ride"] in ("", "waiting")
    assert page.locator("[data-testid=card-row][data-key=ride] dt").inner_text() == "Train"


CLASS_ASK = step(6, "Which seat type would you like?", actions=[
    {"id": "opt:0", "label": "Economy (Seat)", "kind": "primary"},
    {"id": "opt:1", "label": "AC Business", "kind": "primary"}, STOP])
CLASS_AFTER = step(7, "Sign in to Pakistan Railways.", actions=[STOP])


def test_a_class_chosen_from_the_ai_planners_options_fills_the_seat(
        page, static_site, backend) -> None:
    # T5 (2026-11-25): the AI planner's options are "opt:" with no price under
    # them; the class was chosen and the ticket's Seat stayed empty.
    goal = "Book a train from Lahore to Karachi on Friday"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", CLASS_ASK), ("step.presented", CLASS_AFTER)],
          goal=goal)
    page.get_by_role("button", name="Economy (Seat)").click()
    page.wait_for_selector("text=Sign in to Pakistan Railways.")
    assert rows(page)["seat"] == "Economy (Seat)"


KARACHI_ASK = step(3, "Which Karachi station do you want, KARACHI CANTT or KARACHI CITY?",
                   actions=[{"id": "opt:0", "label": "KARACHI CANTT", "kind": "primary"},
                            {"id": "opt:1", "label": "KARACHI CITY", "kind": "primary"}, STOP])
TRAIN_CARDS = step(8, "Which one?", actions=[
    {"id": "card:6", "label": "16DN LAHORE JN. KARACHI CANTT 18:00 13:35 (next day) 19 h 35 min",
     "kind": "primary", "sub": "from Rs.4900"},
    {"id": "card:7", "label": "8UP KARAKORAM EXP 15:00 11:00 (next day)", "kind": "primary",
     "sub": "from Rs.5100"}, STOP])
AFTER_TRAIN = step(9, "Which class would you like?", actions=[STOP])


def test_a_train_chosen_from_cards_is_the_train_not_the_destination(
        page, static_site, backend) -> None:
    # Live Railways, 2026-11-25 (final sprint): the chosen train "16DN LAHORE JN.
    # KARACHI CANTT ..." showed under the ticket's To, and its Train stayed empty.
    goal = "Book me a train from Lahore to Karachi next Friday on Pakistan Railways"
    start(page, static_site, backend,
          [*started(goal), ("step.presented", TRAIN_CARDS), ("step.presented", AFTER_TRAIN)],
          goal=goal)
    page.wait_for_selector("[data-testid=card]")
    page.wait_for_timeout(1500)
    page.locator("[data-testid=card]").first.click()
    page.wait_for_selector("text=Which class would you like?")
    found = rows(page)
    assert "16DN" not in found["to"], found
    assert found["ride"].startswith("16DN"), found
