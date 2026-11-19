"""The live checker's judging, on its own (no window needed)."""

from tools.evaluation.live_check import NEVER, Result, Task, judge, load, stop_sentence, table

ORDER = Task(name="o", goal="g", passes_when="final", expect="(?i)place order")
LOOKUP = Task(name="l", goal="g", passes_when="answer", expect="(?i)rs\\.?\\s?[0-9]")


def test_the_task_list_loads_and_every_task_says_how_it_passes():
    tasks = load()
    assert len(tasks) >= 5
    assert all(t.passes_when in ("answer", "final") for t in tasks)
    assert any(t.kind == "order" for t in tasks)


def test_an_order_passes_only_at_its_final_screen():
    assert judge(ORDER, "I'll press Place Order. Nothing happens until you choose.",
                 final=True, closed=False) == (True, "final")
    assert judge(ORDER, "Here's what I found", final=False, closed=True) == (False, "answer")


def test_a_stop_is_never_a_pass_even_when_its_words_match():
    screen = "I couldn't do this on this website. Nothing was changed. Rs 450"
    assert judge(LOOKUP, screen, final=False, closed=True) == (False, "stopped")


def test_a_step_skipped_on_the_way_is_not_a_stop():
    # The overlay's notice for one step that failed and was carried on from
    # (`copy.ts`, `skipped`) stays in the list of steps; the run went on to an
    # answer (2026-11-19, FCCU live: judged "stopped" though it answered).
    screen = ("Find the price\nI couldn't do that. I'm carrying on.\n"
              "The page says: Rs 450. That's what I found.\nBack to start")
    assert judge(LOOKUP, screen, final=False, closed=True) == (True, "answer")
    assert stop_sentence(screen) == ""


def test_a_run_that_never_ended_is_a_timeout():
    assert judge(LOOKUP, "Thinking", final=False, closed=False) == (False, "timeout")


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
