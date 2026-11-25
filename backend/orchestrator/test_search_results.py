"""Results tied to the search that was sent (2026-11-25, the independent
review: "a real web agent should know whether search results belong to its
submitted query").

After SIMBA types a search, an answer is taken only from a page that shows
that search: its address, a box's value or a heading holds the searched
words. A page that shows none of them (the page from before, a home page,
another search's results) is not taken for its results; the model is told
once to search again. Opening a result clears it: a book's own page need not
repeat the search.
"""

from backend.orchestrator.llm_loop import results_for


def test_a_results_page_names_its_search() -> None:
    assert results_for("used laptop", "https://www.olx.com.pk/items/q-used-laptop", [], [])
    assert results_for("The Alchemist", "https://shop.example/search", ["The Alchemist"], [])
    assert results_for("The Alchemist", "https://shop.example/s",
                       [], ["Search results for “The Alchemist”"])


def test_a_page_that_shows_none_of_the_search_is_not_its_results() -> None:
    assert not results_for("The Alchemist", "https://readings.com.pk/", [], ["Bestsellers"])
    assert not results_for("Clean Code", "https://shop.example/search?q=atomic+habits",
                           ["atomic habits"], [])


def test_a_search_of_only_small_words_is_not_held_to_it() -> None:
    assert results_for("the price of a", "https://x.example/", [], [])


def test_a_result_opened_from_which_one_is_not_held_to_the_search() -> None:
    # Packaged app, Readings, 2026-11-25: the person chose the book from "Which
    # one?"; on the book's own page the answer was refused as "not the search's
    # results", and the run stopped. A card chosen clears the search.
    from backend.orchestrator import cards as cardlib
    from backend.orchestrator.llm_loop import OpenGoalPlanner
    from backend.orchestrator.loop import Task
    from backend.orchestrator.plan import About

    planner = OpenGoalPlanner(object(), Task(goal="Find the price of The Alchemist",
                                             estimated_steps=3, about=About()))
    planner._query = "The Alchemist"
    planner._card_options = {"card:0": cardlib.Card(0, "The Alchemist", "Rs.2065", "The Alchemist",
                                                    False, None)}
    planner.answered("card:0", {})
    assert planner._query is None
