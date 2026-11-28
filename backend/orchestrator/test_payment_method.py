"""A page that offers more than one way to pay (2026-11-16, Raham: "it should
adapt to the website"): the person chooses, from the page's own words; a goal
that already names a way is not asked; one way only is not a choice."""

import asyncio

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element


class Model:
    label = "test"

    def __init__(self, element_id: int) -> None:
        self.element_id = element_id

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        return Action(action="click", element_id=self.element_id, reasoning="Paying.")


def radio(id: int, label: str) -> Element:
    return Element(id=id, role="radio", label=label, type="click", tag="input", input_type="radio")


def planner(goal: str, element_id: int) -> OpenGoalPlanner:
    task = Task(goal=goal, estimated_steps=5, success=None, about=About())
    return OpenGoalPlanner(Model(element_id), task, ask_answer=False)


CHECKOUT = [radio(1, "Cash on delivery"), radio(2, "Pay online by card")]


def test_two_ways_to_pay_are_asked_not_chosen() -> None:
    move = asyncio.run(planner("Order the kettle", 1).next_move(CHECKOUT, [], None))
    assert move.question and move.instruction == voice.PAY_HOW
    labels = [a.label for a in move.actions if a.id.startswith(voice.PAY_ID_PREFIX)]
    assert labels == ["Cash on delivery", "Pay online by card"]


def test_the_way_the_person_chose_is_the_one_pressed() -> None:
    chooser = planner("Order the kettle", 1)
    asked = asyncio.run(chooser.next_move(CHECKOUT, [], None))
    online = next(a.id for a in asked.actions if a.label == "Pay online by card")
    chooser.answered(online, {})
    move = asyncio.run(chooser.next_move(CHECKOUT, [], None))
    assert not move.question and move.operations[0].element_id == 2


def test_a_goal_that_names_the_way_is_not_asked() -> None:
    move = asyncio.run(
        planner("Order the kettle, cash on delivery", 1).next_move(CHECKOUT, [], None))
    assert not move.question and move.operations[0].element_id == 1


def test_one_way_only_is_not_a_choice() -> None:
    move = asyncio.run(planner("Order the kettle", 1).next_move(CHECKOUT[:1], [], None))
    assert not move.question and move.operations[0].element_id == 1


# --- the way the goal names, whatever shape the page gives it (2026-11-28, live Readings) ----
# "…and pay by credit card": the model pressed the ticked "Cash On Delivery"
# radio, then "Change", then Place Order with cash. Readings' other ways are
# rows with an arrow, not radios.


def button(id: int, label: str) -> Element:
    return Element(id=id, role="button", label=label, type="click", tag="div", input_type=None)


def test_a_press_on_another_way_than_the_goals_presses_the_goals_way() -> None:
    page = [radio(62, "Cash On Delivery Rs.1534"), button(70, "Credit or Debit Card"),
            button(63, "Place Order")]
    move = asyncio.run(planner("Order The Alchemist and pay by credit card", 62)
                       .next_move(page, [], None))
    assert not move.question and move.operations[0].element_id == 70


def test_the_goals_way_not_shown_opens_the_pages_change_once() -> None:
    page = [radio(62, "Cash On Delivery Rs.1534"), button(61, "Change"),
            button(63, "Place Order")]
    move = asyncio.run(planner("Order The Alchemist and pay by credit card", 62)
                       .next_move(page, [], None))
    assert not move.question and move.operations[0].element_id == 61


def test_the_goals_way_nowhere_is_the_persons_to_decide() -> None:
    chooser = planner("Order The Alchemist and pay by credit card", 62)
    page = [radio(62, "Cash On Delivery Rs.1534"), button(61, "Change"),
            button(63, "Place Order")]
    asyncio.run(chooser.next_move(page, [], None))          # presses Change
    move = asyncio.run(chooser.next_move(page, [], None))   # still no card
    assert move.question
    assert move.instruction == voice.pay_way_missing("card")
    labels = [a.label for a in move.actions if a.id.startswith(voice.PAY_ID_PREFIX)]
    assert labels == ["Cash On Delivery Rs.1534"]
    assert any(a.id == voice.stop_choice().id for a in move.actions)
    # The person chooses cash: that is pressed, and is now what they asked for.
    chooser.answered(next(a.id for a in move.actions if a.label == labels[0]), {})
    assert [f.value for f in chooser.take_facts()] == ["Cash On Delivery Rs.1534"]
    move = asyncio.run(chooser.next_move(page, [], None))
    assert not move.question and move.operations[0].element_id == 62


def test_cash_alone_is_a_way_to_pay() -> None:
    from backend.orchestrator.llm_loop import is_payment_method
    assert is_payment_method(radio(1, "Cash"))
    assert not is_payment_method(button(2, "Send Gift Card"))
    assert not is_payment_method(button(3, "Bank Card Discounts"))
