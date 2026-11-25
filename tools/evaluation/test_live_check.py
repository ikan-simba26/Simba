"""The live checker's judging, on its own (no window needed)."""

import re

from tools.evaluation.live_check import (NEVER, Result, Task, judge, load, stop_sentence,
                                         table)

ORDER = Task(name="o", goal="g", passes_when="final", expect="(?i)place order")
LOOKUP = Task(name="l", goal="g", passes_when="answer", expect="(?i)rs\\.?\\s?[0-9]")


def test_the_task_list_loads_and_every_task_says_how_it_passes():
    tasks = load()
    assert len(tasks) >= 5
    assert all(t.passes_when in ("answer", "final", "handoff") for t in tasks)
    assert all(t.checks in ("answer", "shape") for t in tasks)
    assert any(t.kind == "order" for t in tasks)


def test_a_task_that_checks_the_answer_says_when_it_was_read_off_the_page():
    # A right answer pinned to a live page goes stale when the page changes:
    # the date says when a person last read it there (2026-11-22).
    for task in load():
        if task.checks == "answer":
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", task.checked), task.name


def test_a_task_checked_only_by_shape_says_why():
    for task in load():
        if task.checks == "shape":
            assert task.note, task.name


def test_no_task_passes_on_the_words_of_its_own_goal():
    # Until 2026-11-22 the whole screen was matched, and it holds the goal the
    # checker typed: "Find a used Suzuki Alto" passed "(?i)alto" by itself.
    for task in load():
        if task.passes_when == "answer":
            passed, _, _ = judge(task, task.goal, final=False, closed=True, answer=task.goal)
            assert not passed, task.name


def test_an_order_passes_only_at_its_final_screen():
    assert judge(ORDER, "I'll press Place Order. Nothing happens until you choose.",
                 final=True, closed=False)[:2] == (True, "final")
    assert judge(ORDER, "Here's what I found", final=False, closed=True)[:2] == (False, "answer")


def test_a_look_up_is_judged_on_its_answer_not_the_whole_screen():
    screen = "Find the price of the book The Alchemist\nWhat I found\nBack to start"
    task = Task(name="p", goal="g", passes_when="answer", expect="(?i)alchemist")
    passed, ended, why = judge(task, screen, final=False, closed=True, answer="What I found")
    assert (passed, ended) == (False, "answer")
    assert "alchemist" in why


def test_every_expected_part_must_be_in_the_answer():
    task = Task(name="f", goal="g", passes_when="answer",
                expect=["(?i)nov 24", "(?i)dec 10", "(?i)jan 5"])
    answer = "There are three deadlines: Nov 24, 2026, then Dec 10, 2026, and the last is Jan 5, 2027."
    assert judge(task, answer, final=False, closed=True, answer=answer)[0]
    only_next = "The deadline is Nov 24, 2026."
    passed, _, why = judge(task, only_next, final=False, closed=True, answer=only_next)
    assert not passed and "dec 10" in why


def test_a_wrong_answer_that_looks_right_fails():
    # 2026-11-21: "The Alchemist (Translation)", Rs.1660, passed the old check
    # ("a price") though the goal named The Alchemist itself (BUGS.md R7).
    task = Task(name="r", goal="g", passes_when="answer",
                expect=["(?i)the alchemist", r"(?i)rs\.?\s?2,?065\b"],
                reject="(?i)translation")
    wrong = "The Alchemist (Translation)\nRs.1660"
    passed, _, why = judge(task, wrong, final=False, closed=True, answer=wrong)
    assert not passed and "translation" in why.lower()
    right = "The Alchemist\nRs.2065"
    assert judge(task, right, final=False, closed=True, answer=right)[0]


def test_a_rejected_answer_fails_even_when_everything_expected_is_there():
    task = Task(name="r", goal="g", passes_when="answer", expect=r"(?i)rs\.?\s?[0-9]",
                reject="(?i)translation")
    answer = "The Alchemist (Translation) Rs.2065"
    assert not judge(task, answer, final=False, closed=True, answer=answer)[0]


def test_a_stop_is_never_a_pass_even_when_its_words_match():
    screen = "I couldn't do this on this website. Nothing was changed. Rs 450"
    assert judge(LOOKUP, screen, final=False, closed=True, answer="Rs 450")[:2] == (False, "stopped")


def test_a_step_skipped_on_the_way_is_not_a_stop():
    # The overlay's notice for one step that failed and was carried on from
    # (`copy.ts`, `skipped`) stays in the list of steps; the run went on to an
    # answer (2026-11-19, FCCU live: judged "stopped" though it answered).
    screen = ("Find the price\nI couldn't do that. I'm carrying on.\n"
              "The page says: Rs 450. That's what I found.\nBack to start")
    assert judge(LOOKUP, screen, final=False, closed=True,
                 answer="The page says: Rs 450.")[:2] == (True, "answer")
    assert stop_sentence(screen) == ""


def test_a_run_that_never_ended_is_a_timeout():
    assert judge(LOOKUP, "Thinking", final=False, closed=False)[:2] == (False, "timeout")


def test_only_simbas_own_stopping_sentence_is_kept():
    screen = "Readings\nI pressed “Place Order”, but the website didn't take it.\nBack"
    assert stop_sentence(screen).startswith("I pressed")
    assert stop_sentence("Some website text") == ""


def test_the_final_buttons_are_never_pressed():
    for words in ("Do it", "Pay now", "Place order", "Book it"):
        assert NEVER.match(words)
    assert not NEVER.match("Yes, go ahead")


def test_the_table_counts_passes_per_task():
    rows = [Result("a", 1, True, "answer", 10, "m", True),
            Result("a", 2, False, "stopped", 20, "m", True)]
    assert "| a | 1 of 2 |" in table(rows)


def test_the_table_says_when_only_the_shape_was_checked():
    rows = [Result("a", 1, True, "answer", 10, "m", True, checks="shape")]
    assert "shape only" in table(rows)


def test_a_sign_in_handed_to_the_person_is_its_own_ending() -> None:
    # 2026-11-25: a booking goes as far as the site's sign-in, which SIMBA
    # hands to the person; it is judged on the ticket filled in so far.
    from tools.evaluation.live_check import Task, judge
    task = Task(name="b", goal="g", answers=[], passes_when="handoff",
                expect=["(?i)economy"], checks="shape")
    assert judge(task, "", False, False, answer="Seat Economy Rs.5600", handoff=True) == (
        True, "handoff", "")
    assert judge(task, "", False, False, answer="Seat AC Business", handoff=True)[0] is False


def test_the_unfamiliar_websites_file_loads() -> None:
    from pathlib import Path
    tasks = load(Path(__file__).with_name("unfamiliar_tasks.json"))
    assert len(tasks) == 7
    assert all(t.name.startswith("u-") for t in tasks)


def test_a_website_that_asks_not_to_be_used_is_a_stop() -> None:
    # sbp.org.pk, 2026-11-25: its robots.txt says no and SIMBA refused before
    # opening it; the checker had recorded an empty "answer".
    screen = "sbp.org.pk asks programs like me not to use that page.\nTry another"
    assert judge(LOOKUP, screen, final=False, closed=True, answer="")[1] == "stopped"
