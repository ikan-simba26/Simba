"""A date the goal names is typed by SIMBA, however the model reached the box
(2026-11-25, live Pakistan Railways, final sprint).

The goal said "next Friday". The model chose to *type* into the Departure Date
box with no value ("Please type the Departure Date ... since I can't tell
today's date"), and SIMBA asked the person to type it: an empty box, a
disabled "Yes, do that", and a person asked again for what the goal already
said. Only a press on a date box was given the goal's date before.
"""

import asyncio
import datetime

from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner, _Choice
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element

GOAL = "Book me a train from Lahore to Karachi next Friday on Pakistan Railways"
BOX = Element(id=12, role="textbox", label="Departure Date", type="textbox", tag="input",
              input_type="text", name="date")


def date_move(action: str, value: str | None, goal: str = GOAL):
    planner = OpenGoalPlanner(object(), Task(goal=goal, estimated_steps=6, about=About()))
    choice = _Choice(action=Action(action=action, element_id=12, value=value, reasoning=""),
                     element=BOX)
    found = planner._date_box(choice, [BOX])
    return asyncio.run(found) if found is not None else None


def friday() -> str:
    from backend.orchestrator.llm_loop import goal_date
    return goal_date(GOAL, "") or ""


def test_a_typed_date_box_with_no_value_gets_the_goals_date() -> None:
    move = date_move("type", None)
    assert move is not None
    values = [o.value for o in move.operations if o.kind == "fill"]
    assert values and values[0] and values[0] == friday(), move
    assert friday() >= datetime.date.today().isoformat()


def test_a_press_on_the_date_box_still_gets_the_goals_date() -> None:
    move = date_move("click", None)
    assert move is not None and [o.value for o in move.operations if o.kind == "fill"][0]


def test_a_date_the_model_typed_itself_is_left_to_the_ordinary_path() -> None:
    assert date_move("type", "27-11-2026") is None


def test_no_date_in_the_goal_is_the_persons_to_type() -> None:
    move = date_move("type", None, goal="Book me a train from Lahore to Karachi")
    assert move is not None
    assert not any(o.value for o in move.operations if o.kind == "fill")


# --- the same for a search box (live Readings, 2026-11-25, 14:18) ---------------------
# The model chose the search box with no words to type; SIMBA asked the person to
# type the search, though the goal said what it was.

from backend.orchestrator.llm_loop import goal_search


def test_a_search_with_no_words_is_the_goals_subject() -> None:
    goal = "Order me Gitanjali Song Offerings on Readings, cash on delivery"
    assert goal_search(goal, {"readings", "www", "com"}) == "Gitanjali Song Offerings"
    assert goal_search("Find the price of the book The Alchemist on Readings",
                       {"readings"}) == "Alchemist"
    assert goal_search("Find the price of something", set()) == "something"
    assert goal_search("Buy it", set()) == ""


def test_an_empty_typed_search_is_filled_from_the_goal() -> None:
    planner = OpenGoalPlanner(object(), Task(
        goal="Order me Gitanjali Song Offerings on Readings, cash on delivery",
        estimated_steps=6, about=About()))
    search = Element(id=6, role="searchbox", label="Search", type="searchbox", tag="input",
                     input_type="search", name="q")

    async def shape():
        async def no_site_words():
            return {"readings"}
        planner._site_words = no_site_words
        return await planner._shape(_Choice(
            action=Action(action="type", element_id=6, value=None, reasoning=""),
            element=search))

    move = asyncio.run(shape())
    values = [o.value for o in move.operations if o.kind == "fill"]
    assert values == ["Gitanjali Song Offerings"], move
    assert not move.fields, "nothing asked of the person"
