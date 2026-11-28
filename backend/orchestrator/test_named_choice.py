"""A question the model asks about the page's own buttons (2026-11-28, live
Readings). Written before the code.

On The Alchemist's page the model asked "This Alchemist is listed as Paperback
at Rs.1046 and Hardback at Rs.184; which format would you like me to order?".
The two were buttons, not radios or a list, so the question was refused as
"nothing to choose between", and the model then added the paperback itself:
the person's choice, made for them. Now buttons the question names are the
person's buttons, and the one they choose is pressed."""

import asyncio

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OPTION_ID_PREFIX, OpenGoalPlanner
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element

QUESTION = ("This Alchemist is listed as Paperback at Rs.1046 and Hardback at Rs.184; "
            "which format would you like me to order?")


class Asks:
    label = "test"

    def __init__(self, reasoning: str = QUESTION, element_id: int = 31) -> None:
        self.reasoning, self.element_id = reasoning, element_id
        self.calls = 0

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.calls += 1
        return Action(action="ask", element_id=self.element_id, reasoning=self.reasoning)


def button(id: int, label: str) -> Element:
    return Element(id=id, role="button", label=label, type="click", tag="button",
                   input_type=None)


PAGE = [button(5, "Home"), button(31, "Paperback Rs.1046"), button(32, "Hardback Rs.184"),
        button(40, "Add to Cart"), button(41, "About Paulo Coelho")]


def planner(model) -> OpenGoalPlanner:
    task = Task(goal="Order The Alchemist by Paulo Coelho", estimated_steps=5, success=None,
                about=About())
    return OpenGoalPlanner(model, task, ask_answer=False)


def test_buttons_the_question_names_are_the_persons_choice():
    chooser = planner(Asks())
    move = asyncio.run(chooser.next_move(PAGE, [], None))
    assert move.question
    assert move.instruction == QUESTION
    options = [a.label for a in move.actions if a.id.startswith(OPTION_ID_PREFIX)]
    assert options == ["Paperback Rs.1046", "Hardback Rs.184"]
    assert any(a.id == voice.stop_choice().id for a in move.actions)


def test_the_button_chosen_is_the_one_pressed_and_kept():
    chooser = planner(Asks())
    move = asyncio.run(chooser.next_move(PAGE, [], None))
    hardback = next(a.id for a in move.actions if a.label == "Hardback Rs.184")
    chooser.answered(hardback, {})
    assert [(f.value) for f in chooser.take_facts()] == ["Hardback Rs.184"]
    move = asyncio.run(chooser.next_move(PAGE, [], None))
    assert not move.question and move.operations[0].element_id == 32


def test_a_question_naming_one_button_is_not_a_choice():
    chooser = planner(Asks("Shall I press Add to Cart?", 40))
    move = asyncio.run(chooser.next_move(PAGE, [], None))
    assert not (move and move.question and any(
        a.label == "Add to Cart" for a in move.actions))


def test_buttons_of_another_kind_are_not_mixed_in():
    """Live Readings, second run: "Which edition, 'The alchemist (Translation)' or
    'The alchemist'? … the payment list only shows 'Cash On Delivery'" became
    three buttons, the ticked "Cash On Delivery" radio among the books."""
    page = [Element(id=25, role="link", label="The alchemist (Translation)", type="click",
                    tag="a", input_type=None),
            Element(id=26, role="link", label="The alchemist", type="click", tag="a",
                    input_type=None),
            Element(id=70, role="radio", label="Cash On Delivery Rs.3255", type="click",
                    tag="input", input_type="radio")]
    question = ("Which edition do you want, 'The alchemist (Translation)' [Paperback - 2002] or "
                "'The alchemist' [Paperback - 2011]? Your cart holds both, and the payment "
                "list so far only shows 'Cash On Delivery', not a credit card.")
    move = asyncio.run(planner(Asks(question, 25)).next_move(page, [], None))
    options = [a.label for a in move.actions if a.id.startswith(OPTION_ID_PREFIX)]
    assert options == ["The alchemist (Translation)", "The alchemist"]


def test_which_of_the_carts_books_to_keep_keeps_only_that_one():
    """Live Readings, run 6: "Your cart has two editions … which one would you
    like to keep?" — the answer pressed the book's link, which opened its page,
    and the question came back. Now it is "keep only that one"."""
    page = [Element(id=25, role="link", label="The alchemist (Translation)", type="click",
                    tag="a", input_type=None),
            Element(id=26, role="link", label="The alchemist", type="click", tag="a",
                    input_type=None),
            button(30, "Remove"), button(31, "Remove"), button(40, "Checkout")]
    question = ("Your cart has two editions of The Alchemist: 'The alchemist (Translation)' and "
                "'The alchemist'. Which one would you like to keep for the order?")
    chooser = planner(Asks(question, 25))
    move = asyncio.run(chooser.next_move(page, [], None))
    keep = next(a.id for a in move.actions if a.label == "The alchemist")
    chooser.answered(keep, {})
    assert chooser._cart_only == "The alchemist"
    assert chooser._named_chosen is None


def test_an_edition_question_offers_the_editions_not_the_author():
    """Live Readings, run 8: "two editions of The Alchemist by Paulo Coelho: a 2011
    paperback … and a 2002 translation paperback" gave three odd buttons (the
    author's link among them) and missed "The Alchemist (Translation)"."""
    page = [Element(id=45, role="link", label="The Alchemist (Translation)", type="click",
                    tag="a", input_type=None),
            Element(id=53, role="link", label="The Alchemist", type="click", tag="a",
                    input_type=None),
            Element(id=60, role="link", label="Paulo Coelho", type="click", tag="a",
                    input_type=None),
            Element(id=49, role="link", label="Eleven Minutes (Translation)", type="click",
                    tag="a", input_type=None)]
    question = ("Readings has two editions of The Alchemist by Paulo Coelho: a 2011 paperback "
                "(Rs. 424 list) and a 2002 translation paperback (Rs. 299 list). Which one would "
                "you like?")
    move = asyncio.run(planner(Asks(question, 53)).next_move(page, [], None))
    options = [a.label for a in move.actions if a.id.startswith(OPTION_ID_PREFIX)]
    assert sorted(options) == ["The Alchemist", "The Alchemist (Translation)"]
