"""What a goal may carry to a model (2026-11-24, the reliability sprint,
Mission 4).

`LLMPlanner._decide` redacted the page, the feedback and the history, and
sent the person's goal as they typed it; the router and the read-back sent it
raw too. A goal can hold the person's own details ("deliver to House 12 …",
"my CNIC is 35202-…", a phone, an email, a card number): those never reach a
model, by pattern and by the details the person keeps, whatever the prompt
says. What the task needs to be understood (places, dates, a book's title) is
left as it is.
"""

import asyncio

from backend.orchestrator import privacy
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import LLMPlanner
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About


def test_identity_numbers_contacts_and_cards_are_taken_out_of_a_goal() -> None:
    goal = ("Book a seat from Lahore to Karachi on 28 November for CNIC 35202-1234567-1, "
            "phone 0300-1234567, email zainab@example.com, card 4111 1111 1111 1111, "
            "IBAN PK36SCBL0000001123456702")
    said = privacy.redact_goal(goal)
    for secret in ("35202-1234567-1", "0300-1234567", "zainab@example.com",
                   "4111 1111 1111 1111", "PK36SCBL0000001123456702"):
        assert secret not in said, secret
    for kept in ("Lahore", "Karachi", "28 November", "Book a seat"):
        assert kept in said, kept


def test_what_the_task_needs_is_left_alone() -> None:
    for goal in ("Find the price of the book The Alchemist",
                 "Order 2 copies of Atomic Habits, cash on delivery",
                 "When is the deadline for December Bachelor's admissions at FCCU?",
                 "Trains from Lahore to Rawalpindi on 2026-11-28 in AC Business",
                 "Find a Suzuki Alto 2019 under 2500000 on PakWheels"):
        assert privacy.redact_goal(goal) == goal, goal


def test_kept_details_and_values_typed_this_run_are_taken_out() -> None:
    goal = "Send the book to House 12 Street 4 Testtown for Zainab Testwala"
    said = privacy.redact_goal(goal, private=["House 12 Street 4 Testtown", "Zainab Testwala"])
    assert "House 12" not in said and "Zainab" not in said
    assert "Send the book to" in said


def test_a_short_or_common_kept_value_does_not_blank_the_goal() -> None:
    # A city kept as a detail is a place a goal names on purpose.
    assert privacy.redact_goal("Trains from Lahore to Karachi",
                               private=["Lahore", "No"]) == "Trains from Lahore to Karachi"


class Recorder:
    label = "Gemini"

    def __init__(self) -> None:
        self.goals: list[str] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.goals.append(goal)
        return Action(action="answer", element_id=0, value="x", reasoning="")


def test_the_planner_never_sends_the_raw_goal() -> None:
    goal = "Order The Alchemist to House 12 Street 4 Testtown, phone 0300-1234567"
    provider = Recorder()
    planner = LLMPlanner(provider, Task(goal=goal, estimated_steps=3, about=About()))
    planner.keep_private(["House 12 Street 4 Testtown"])
    asyncio.run(planner._decide("system", "page", None, None))
    sent = provider.goals[0]
    assert "0300-1234567" not in sent and "House 12" not in sent
    assert "The Alchemist" in sent


# --- kept private, still typed (2026-11-25, the independent review) -----------------------

def test_each_value_has_its_own_mark_and_comes_back_only_in_the_backend() -> None:
    goal = "Track my parcel for phone 0300-1234567 and CNIC 35202-1234567-1"
    masked, marks = privacy.mask_goal(goal)
    assert "0300-1234567" not in masked and "35202-1234567-1" not in masked
    assert "[your detail 1]" in masked and "[your detail 2]" in masked
    assert sorted(marks.values()) == ["0300-1234567", "35202-1234567-1"]
    for key, value in marks.items():
        assert privacy.unmask(key, marks) == value


def test_the_model_types_a_mark_and_the_backend_types_the_value() -> None:
    # The phone in the goal is needed on the page: the model sees only its
    # mark, says to type the mark, and the backend types the number.
    goal = "Track my parcel on the courier site, phone 0300-1234567"
    provider = Recorder()
    planner = LLMPlanner(provider, Task(goal=goal, estimated_steps=3, about=About()))
    asyncio.run(planner._decide("system", "page", None, None))
    sent = provider.goals[0]
    assert "0300-1234567" not in sent
    assert "[your detail 1]" in sent and "give the mark itself" in sent
    assert planner._unmask("[your detail 1]") == "0300-1234567"
    # And from then on it is private: the page showing it back is redacted.
    assert "0300-1234567" not in (planner._redacted("Your phone: 0300-1234567") or "")

