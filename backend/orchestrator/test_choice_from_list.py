"""A station chosen from a list is a move that got on (2026-11-28, live
Pakistan Railways: the From box opened, its station chosen, the To box opened,
its station chosen, and the run stopped as three moves that went nowhere).

Choosing closes the list and brings the page back as it was before it opened;
only the box's value is new. A value never held before is progress; the same
value again, on the same page, is not."""

from dataclasses import replace

from backend.orchestrator.llm_loop import STALL_LIMIT, OpenGoalPlanner, page_signature, page_values
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element


def _box(id_: int, label: str, value: str = "") -> Element:
    return Element(id=id_, role="textbox", label=label, type="textbox", tag="input",
                   input_type="text", value=value)


def _option(id_: int, label: str) -> Element:
    return Element(id=id_, role="option", label=label, type="option", tag="li",
                   input_type=None, overlay=True)


def _turn(planner: OpenGoalPlanner, made: tuple, page: list[Element]) -> int:
    planner._made = made
    planner._weigh(page_signature(page), None, page_values(page))
    return planner._stalled


def _planner() -> OpenGoalPlanner:
    return OpenGoalPlanner(object(), Task(goal="Book a train from Lahore to Karachi",
                                          estimated_steps=6, about=About()))


def test_two_stations_chosen_from_their_lists_are_not_a_stall():
    planner = _planner()
    closed = [_box(11, "From"), _box(12, "To")]
    opened = [*closed, _option(30, "LAHORE JN"), _option(31, "KARACHI CANTT")]
    _turn(planner, None, closed)
    stalls = [
        _turn(planner, ("click", "textbox", "From"), opened),
        _turn(planner, ("click", "option", "LAHORE JN"),
              [replace(closed[0], value="LAHORE JN"), closed[1]]),
        _turn(planner, ("click", "textbox", "To"),
              [replace(o, value="LAHORE JN") if o.label == "From" else o for o in opened]),
        _turn(planner, ("click", "option", "KARACHI CANTT"),
              [replace(closed[0], value="LAHORE JN"), replace(closed[1], value="KARACHI CANTT")]),
    ]
    assert stalls[1] == 0 and stalls[3] == 0
    assert max(stalls) < STALL_LIMIT


def test_the_same_value_again_on_the_same_page_is_still_a_stall():
    planner = _planner()
    empty = [_box(11, "From")]
    full = [_box(11, "From", "LAHORE JN")]
    _turn(planner, None, empty)
    assert _turn(planner, ("click", "option", "LAHORE JN"), full) == 0
    # The person's page goes back and forth between the two: nothing new.
    assert _turn(planner, ("click", "button", "Clear"), empty) == 1
    assert _turn(planner, ("click", "option", "LAHORE JN"), full) == 2
