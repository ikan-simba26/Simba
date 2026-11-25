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
    # A box that keeps the words is not, by itself, results (2026-11-25, the
    # second review): a result that names them is.
    assert results_for("The Alchemist", "https://shop.example/search", ["The Alchemist"], [],
                       links=["The Alchemist (Paperback)"])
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


# --- the second independent review of 2026-11-25 ---------------------------------------
# 3: the query's words left in the search box were taken as its results.

from backend.orchestrator.llm_loop import search_state


def test_the_words_left_in_the_search_box_are_not_results() -> None:
    assert not results_for("The Alchemist", "https://readings.com.pk/", ["The Alchemist"],
                           ["Bestsellers"], links=["Atomic Habits", "Ikigai"])
    assert search_state("The Alchemist", "https://readings.com.pk/", ["The Alchemist"],
                        ["Bestsellers"], links=["Atomic Habits"],
                        typed_on="https://readings.com.pk/") == "entered"


def test_a_page_that_names_the_search_but_shows_no_matching_result_is_not_results() -> None:
    state = search_state("The Alchemist", "https://shop.example/search?q=the+alchemist", [],
                         ["Search results for The Alchemist"], links=["Atomic Habits", "Ikigai"])
    assert state == "unmatched"


def test_results_that_name_the_search_are_results() -> None:
    assert search_state("The Alchemist", "https://shop.example/search?q=the+alchemist", [],
                        [], links=["The Alchemist (Paperback)", "Ikigai"]) == "results"


def test_a_site_that_says_it_found_nothing() -> None:
    assert search_state("Zxqv Book", "https://shop.example/search?q=zxqv+book", [], [],
                        links=[], text="Your search returned no results.") == "no_results"


def test_a_listing_from_before_the_search_is_not_its_results() -> None:
    # The same address (a page that searches in place); "The Alchemist" was
    # already in the bestsellers before anything was searched.
    before = ["The Alchemist", "Atomic Habits"]
    assert search_state("The Alchemist", "https://shop.example/", ["The Alchemist"], [],
                        links=before, typed_on="https://shop.example/",
                        links_before=before) == "entered"
    # Results drawn in place: a new link that names it.
    assert search_state("The Alchemist", "https://shop.example/", ["The Alchemist"], [],
                        links=before + ["The Alchemist (Hardcover) by Paulo Coelho"],
                        typed_on="https://shop.example/", links_before=before) == "results"


def test_a_failed_search_page() -> None:
    assert search_state("The Alchemist", "https://shop.example/search?q=the+alchemist", [], [],
                        links=[], text="500 Internal Server Error") == "failed"


def test_results_written_as_text_on_a_page_that_names_the_search() -> None:
    # A results page whose result is a paragraph, not a link.
    assert search_state("Atomic Habits", "https://books.example/results.html?q=Atomic+Habits",
                        [], ["Results"], links=["Place order"],
                        text="Results\nAtomic Habits by James Clear. Our Price: Rs. 3,221",
                        typed_on="https://books.example/") == "results"
    # Only the page's own "Results for ..." line: not a result.
    assert search_state("Atomic Habits", "https://books.example/results.html?q=Atomic+Habits",
                        [], [], links=["Place order"],
                        text="Search results for Atomic Habits\nIkigai Rs. 1,200",
                        typed_on="https://books.example/") == "unmatched"
