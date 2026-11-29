"""FCCU, 2026-11-21: the menu link to the Bachelor's page is covered and another
leads to "Page not found", so the AI planner went round until it stopped. It may
now open a page of the same website at an address the site's notes write — that
one only, once, and never another website."""

import asyncio
from types import SimpleNamespace

from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner, _Choice
from backend.orchestrator.loop import Move, Task, attempt_move
from backend.orchestrator.plan import About, Expectation, Operation, Target

NOTES = ("Bachelor's admission deadlines are in the TIMELINE table on the Bachelor's "
         "admissions page (Admissions menu, then Bachelor's Programs: /bs-programs/).")


def planner(url: str = "https://www.fccollege.edu.pk/admissions/") -> OpenGoalPlanner:
    task = Task(goal="When is the deadline for Bachelor's admissions at FCCU?",
                estimated_steps=6, success=None, about=About())
    made = OpenGoalPlanner(None, task)  # type: ignore[arg-type]
    made.notes = NOTES
    # `evaluate`: the planner starts watching what the page flashes (R31).
    async def evaluate(*_args: object) -> None:
        return None
    made.page = SimpleNamespace(url=url, evaluate=evaluate)
    return made


def test_only_an_address_the_notes_write_may_be_opened() -> None:
    p = planner()
    assert p._may_open("/bs-programs/")
    assert not p._may_open("/tuition-fee/")            # not in these notes
    assert not p._may_open("/bs-programs")             # not exactly as written
    assert not p._may_open("https://evil.example/bs-programs/")
    assert not p._may_open("")


def test_an_address_is_opened_once_a_run() -> None:
    p = planner()
    choice = _Choice(action=Action(action="open", element_id=0, value="/bs-programs/",
                                   reasoning="The menu link is covered."), element=None)

    async def run():
        async def choose(*args, **kwargs):
            return choice
        p._choose = choose  # type: ignore[method-assign]
        p._which_one = lambda *a, **k: _none()  # type: ignore[method-assign]
        p._from_recipe = lambda *a, **k: _none()  # type: ignore[method-assign]
        return await p.next_move([], [], None)

    move = asyncio.run(run())
    assert [op.kind for op in move.operations] == ["open"]
    assert move.operations[0].value == "/bs-programs/" and move.safe and not move.changes
    assert not p._may_open("/bs-programs/")


async def _none():
    return None


class Page:
    def __init__(self, url: str) -> None:
        self.url = url
        self.went: list[str] = []

    async def goto(self, url: str, **kwargs) -> None:
        self.went.append(url)


def open_move(address: str) -> Move:
    return Move(instruction="Opening", detail="", fields=[], actions=[],
                operations=[Operation("open", Target("page", "Opening"), value=address)],
                expect=Expectation(), safe=True, kind="read")


def test_the_loop_opens_this_website_only() -> None:
    page = Page("https://www.fccollege.edu.pk/admissions/")
    elsewhere = asyncio.run(attempt_move(page, open_move("https://evil.example/x"), {}, 0,
                                         None))  # type: ignore[arg-type]
    assert elsewhere == "that page is not on this website" and page.went == []
