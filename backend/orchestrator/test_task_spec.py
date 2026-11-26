"""The goal read once by the model (2026-11-26, `task_spec.py`): what the rest
of SIMBA takes from the reading, and that it can only tighten the gate."""

import asyncio

import pytest

from backend.orchestrator import contract, task_spec, voice
from backend.orchestrator.router import route_from_spec
from backend.orchestrator.task_spec import TaskSpec, doing, doing_for_gate, forbids_press

ALCHEMIST = ("Find The Alchemist by Paulo Coelho. Show me the available editions, their "
             "prices, and which paperback is cheapest. Don't order anything.")


def spec(**over) -> TaskSpec:
    base = dict(mode="compare", outcome="Find every edition and order nothing.", domain="shopping",
                builtin="none", changes_allowed=False, forbidden=["order", "pay", "add_to_cart"],
                item="The Alchemist", constraints=[{"name": "format", "value": "paperback"}],
                report=["price", "format"], compare_by="lowest paperback price", decisions=[],
                done_when="the cheapest paperback is named", needs_website=False, question=None)
    base.update(over)
    return TaskSpec.model_validate(base)


def test_a_comparison_that_forbids_ordering_does_nothing_and_compares():
    s = spec()
    assert not s.doing
    assert s.compares
    assert s.forbids_changes
    assert s.intent_kind() == "lookup"


def test_the_keywords_alone_misread_it_which_is_why_the_spec_decides():
    # The failure this module exists for: "order" in "Don't order anything".
    assert contract.intent_of(ALCHEMIST).kind == "shopping"
    assert contract.intent_of(ALCHEMIST, kind=spec().intent_kind()).kind == "lookup"
    # Constraints are still read from the words: the format stays mandatory.
    assert contract.intent_of(ALCHEMIST, kind="lookup").wanted.get("format") == "paperback"


def test_a_reading_mode_never_does_whatever_else_the_model_said():
    assert not spec(mode="lookup", changes_allowed=True, forbidden=[]).doing
    assert not spec(mode="research", changes_allowed=True, forbidden=[]).doing


def test_an_order_the_person_asked_for_does_and_is_shopping():
    s = spec(mode="transact", changes_allowed=True, forbidden=[], compare_by=None)
    assert s.doing and not s.compares
    assert s.intent_kind() == "shopping"
    assert spec(mode="transact", changes_allowed=True, forbidden=[], domain="travel").intent_kind() == "travel"


def test_the_gate_takes_the_stricter_of_the_spec_and_the_words():
    # The words say "order"; the spec says it only reads: the gate still holds.
    assert doing_for_gate(spec(), ALCHEMIST) is True
    # The words say nothing; the spec says it books: the gate holds too.
    assert doing_for_gate(spec(mode="transact", changes_allowed=True, forbidden=[]),
                          "Lahore to Karachi on Friday, economy") is True
    # Behaviour follows the spec alone.
    assert doing(spec(), ALCHEMIST) is False
    # With no spec (a written plan, a test), the words, as before.
    assert doing(None, "order one copy") is True and doing(None, "what is the price") is False


def test_a_forbidden_press_is_named_and_a_reading_task_forbids_any_change():
    s = spec()
    assert forbids_press(s, "Add to Cart") == "add_to_cart"
    assert forbids_press(s, "Place Order") == "order"
    # A reading task with nothing forbidden in words still never changes.
    plain = spec(mode="lookup", forbidden=[], compare_by=None)
    assert forbids_press(plain, "Submit application") == "change"
    # A task the person asked to do is not stopped by this.
    order = spec(mode="transact", changes_allowed=True, forbidden=[])
    assert forbids_press(order, "Place Order") is None
    # "Book, but don't pay": booking goes on, paying is stopped.
    book = spec(mode="transact", changes_allowed=True, forbidden=["pay"], domain="travel")
    assert forbids_press(book, "Confirm booking") is None
    assert forbids_press(book, "Proceed to payment") == "pay"
    assert forbids_press(None, "Place Order") is None


def test_the_route_comes_from_the_reading():
    assert route_from_spec(spec(mode="greeting"), None).kind == "greeting"
    railways = route_from_spec(spec(builtin="railways"), None)
    assert (railways.kind, railways.flow) == ("flow", "railways")
    assert route_from_spec(spec(), None).kind == "unsupported"


def test_the_read_back_is_simbas_sentence_without_an_address():
    said = voice.spec_read_back("Book an economy seat on pakrail.gov.pk for 5 December.",
                                "Pakistan Railways")
    assert said == "I'll book an economy seat on Pakistan Railways for 5 December"
    assert "." not in said.split("Railways")[0].replace("I'll", "")


def test_the_planner_is_told_the_task_with_its_prohibitions():
    text = spec().for_planner()
    assert "NOT to: order, pay, add to cart" in text
    assert "only reads" in text
    assert "Choose by: lowest paperback price" in text


def test_a_reading_out_of_shape_is_an_error_not_a_guess():
    class Bad:
        async def interpret(self, system, request):
            return {"mode": "shopping"}

    reading = asyncio.run(task_spec.interpret(Bad(), "anything"))
    assert reading.spec is None and reading.error == "shape"


def test_a_refused_model_name_is_said_as_such():
    class Refusing:
        async def interpret(self, system, request):
            raise RuntimeError("Error code: 400 - anthropic/x is not a valid model ID")

    assert asyncio.run(task_spec.interpret(Refusing(), "anything")).error == "model"


@pytest.mark.parametrize("text,kind", [("Error code: 403 - Key limit exceeded", "key"),
                                       ("timed out", "slow")])
def test_provider_failures_are_told_apart(text, kind):
    assert task_spec.error_kind(text) == kind


# --- the comparison memory (`llm_loop.OpenGoalPlanner`, 2026-11-26) ---------------

def _planner(s: TaskSpec):
    from backend.orchestrator.llm_loop import OpenGoalPlanner
    from backend.orchestrator.loop import Task
    from backend.orchestrator.plan import About

    task = Task(goal=ALCHEMIST, estimated_steps=6, about=About(), spec=s)
    return OpenGoalPlanner(provider=None, task=task, ask_answer=False)


def _page(text: str):
    from backend.perception.content import Content
    return Content(text=text)


def test_a_note_is_kept_only_where_the_page_shows_it_word_for_word():
    from backend.orchestrator.llm import Note, NoteFact

    planner = _planner(spec())
    planner.look(_page("The Alchemist Paperback Rs. 1,295 The Alchemist Hardcover Rs. 3,100"))
    planner._keep_notes([
        Note(item="The Alchemist Paperback", facts=[NoteFact(name="price", value="Rs. 1,295")]),
        Note(item="The Alchemist Hardcover", facts=[NoteFact(name="price", value="Rs. 2,999")]),
        Note(item="The Alchemist (Deluxe)", facts=[NoteFact(name="price", value="Rs. 5,000")]),
    ])
    assert list(planner.options) == ["the alchemist paperback", "the alchemist hardcover"]
    assert planner.options["the alchemist paperback"]["Price"] == "Rs. 1,295"
    # A price the page does not show is not kept: never a guess.
    assert "Price" not in planner.options["the alchemist hardcover"]
    assert "Rs. 2,999" not in planner.remembered


def test_kept_options_close_as_rows_one_column_per_fact():
    planner = _planner(spec())
    planner._keep("Paperback, 2011", [("Price", "Rs. 1,295"), ("Format", "Paperback")])
    planner._keep("Hardcover, 2014", [("Price", "Rs. 3,100")])
    table = planner._comparison()
    assert [f.label for f in table] == ["Option", "Price", "Format"]
    assert table[0].rows == [["Paperback, 2011", "Rs. 1,295", "Paperback"],
                             ["Hardcover, 2014", "Rs. 3,100", ""]]


def test_a_comparison_never_asks_which_one_and_states_its_rules():
    planner = _planner(spec())
    assert planner._compares() and not planner._doing()
    system = planner._system()
    assert "This task compares" in system
    assert "SIMBA shows the matches and the person chooses" not in system
    assert "NOT to: order, pay, add to cart" in system
    # An order is not a comparison: the one-answer rules stay.
    order = _planner(spec(mode="transact", changes_allowed=True, forbidden=[], compare_by=None))
    assert not order._compares()
    assert "This task compares" not in order._system()


def test_a_comparisons_sentence_may_name_the_other_options_amounts():
    from backend.orchestrator.llm_loop import answer_sentence

    said = "The alchemist (Translation) | Rs.1660"
    sentence = ("The cheapest paperback is The alchemist (Translation) at Rs.1660, compared "
                "with The alchemist at Rs.2065.")
    # Alone, another amount is refused, as before (2026-11-25).
    assert answer_sentence(said, sentence, ALCHEMIST, "") is None
    # With the options read on the website's pages, it may be named.
    evidence = "1. The alchemist — Price: Rs.2065"
    assert answer_sentence(said, sentence, ALCHEMIST, "", evidence=evidence) == sentence


def test_the_option_the_answer_chose_is_the_first_row():
    planner = _planner(spec())
    planner._keep("The alchemist", [("Price", "Rs.2065")])
    planner._keep("The alchemist (Translation)", [("Price", "Rs.1660")])
    table = planner._comparison("The alchemist (Translation)")
    assert table[0].rows[0][0] == "The alchemist (Translation)"


def test_a_named_value_read_on_an_earlier_page_is_evidence():
    planner = _planner(spec())
    planner._keep("Suzuki Alto 2003 VXR", [("Price", "PKR 8.75")])
    assert planner._from_evidence("Price: PKR 8.75") == ("Price", "PKR 8.75")
    assert planner._from_evidence("Suzuki Alto 2003 VXR") == (None, "Suzuki Alto 2003 VXR")
    assert planner._from_evidence("PKR 9.99") is None
