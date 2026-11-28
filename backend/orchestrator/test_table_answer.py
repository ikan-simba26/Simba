"""Answers laid out from a page's own table (2026-11-27), on the passport office's
and NADRA's real fee tables as the reader gives them."""

from backend.orchestrator.table_answer import from_table
from backend.perception.content import Content, Row, Table

PASSPORT_HEADERS = ("Sno.", "Category", "Period", "Normal Fee", "Urgent Fee")
PASSPORT_ROWS = [
    ("1", "36 Pages", "5 Years", "Rs.9,000/-", "Rs.15,000/-"),
    ("1", "36 Pages", "10 Years", "Rs.13,500/-", "Rs.22,500/-"),
    ("2", "72 Pages", "5 Years", "Rs.16,500/-", "Rs.27,000/-"),
    ("2", "72 Pages", "10 Years", "Rs.24,750/-", "Rs.40,500/-"),
]
NADRA_HEADERS = ("Identity Document Type", "Normal", "Urgent", "Executive")
NADRA_ROWS = [
    ("New CNIC", "0/- 15 days", "1,150/- 12 days", "2,150/- 06 days"),
    ("CNIC Modification", "400/- 15 days", "1,150/- 12 days", "2,150/- 06 days"),
    ("New Smart NIC", "750/- 31 days", "1,500/- 23 days", "2,500/- 09 days"),
    ("Smart NIC Renewal", "750/- 31 days", "1,500/- 23 days", "2,500/- 09 days"),
]
DURATIONS = Table(headers=("Sno.", "Category", "Duration"),
                  rows=(Row(cells=(("Sno.", "2"), ("Category", "Urgent"), ("Duration", "5 working days"))),
                        Row(cells=(("Sno.", "3"), ("Category", "Normal"), ("Duration", "21 working days")))))


def table(headers, rows) -> Table:
    return Table(headers=headers, rows=tuple(Row(cells=tuple(zip(headers, r))) for r in rows))


def page(*tables: Table) -> Content:
    return Content(tables=list(tables))


PASSPORT = page(DURATIONS, table(PASSPORT_HEADERS, PASSPORT_ROWS))
NADRA = page(table(NADRA_HEADERS, NADRA_ROWS))


def test_the_urgent_fee_shows_every_passport_beside_its_fee() -> None:
    """The screen of 26 Nov: "36 Pages, 5 Years, Rs.15,000/-, 10 Years and 6 more"."""
    said = ["36 Pages", "5 Years", "Rs.15,000/-", "10 Years", "Rs.22,500/-", "72 Pages",
            "5 Years", "Rs.27,000/-", "10 Years", "Rs.40,500/-"]
    answer = from_table(PASSPORT, said, "How much is the urgent passport fee?")

    assert answer is not None
    assert [f.label for f in answer.findings] == ["Category", "Period", "Urgent Fee"]
    assert answer.findings[0].rows == [
        ["36 Pages", "5 Years", "Rs.15,000/-"], ["36 Pages", "10 Years", "Rs.22,500/-"],
        ["72 Pages", "5 Years", "Rs.27,000/-"], ["72 Pages", "10 Years", "Rs.40,500/-"]]
    assert answer.sentence.startswith("36 Pages, 5 Years: Urgent Fee Rs.15,000/-; 36 Pages, 10 Years: ")


def test_one_urgent_fee_given_still_shows_them_all_when_the_goal_names_no_passport() -> None:
    answer = from_table(PASSPORT, ["Rs.15,000/-"], "How much is the urgent passport fee?")

    assert answer is not None and len(answer.findings[0].rows) == 4


def test_a_goal_that_names_the_passport_gets_that_row_alone() -> None:
    goal = "How much does a normal 36-page passport valid for 10 years cost?"
    answer = from_table(PASSPORT, ["Rs.13,500/-"], goal)

    assert answer is not None
    assert answer.findings[0].rows == [["36 Pages", "10 Years", "Rs.13,500/-"]]
    assert answer.sentence == "36 Pages, 10 Years: Normal Fee Rs.13,500/-."


def test_a_goal_naming_no_fee_column_shows_every_fee_column() -> None:
    answer = from_table(NADRA, ["0/- 15 days"], "What is the fee for a new ID card?")

    assert answer is not None
    assert [f.label for f in answer.findings] == [
        "Identity Document Type", "Normal", "Urgent", "Executive"]
    # "new" picks out the two new cards; the rest are not what was asked.
    assert [row[0] for row in answer.findings[0].rows] == ["New CNIC", "New Smart NIC"]


def test_a_fee_given_without_its_days_is_found_in_its_cell() -> None:
    """Live NADRA, 27 Nov: the model gave "750/-" of the cell "750/- 31 days"."""
    answer = from_table(NADRA, ["750/-"], "What is the fee for a new ID card on nadra.gov.pk?")

    assert answer is not None
    assert [f.label for f in answer.findings] == [
        "Identity Document Type", "Normal", "Urgent", "Executive"]
    assert answer.findings[0].rows == [
        ["New CNIC", "0/- 15 days", "1,150/- 12 days", "2,150/- 06 days"],
        ["New Smart NIC", "750/- 31 days", "1,500/- 23 days", "2,500/- 09 days"]]


def test_a_history_by_year_shows_the_answer_s_year_alone() -> None:
    history = table(("Year", "Pop.", "±%"), [("1941", "671,659", "+67.9%"),
                                            ("2017", "11,126,285", "+113.6%"),
                                            ("2023", "13,004,135", "+16.9%")])
    answer = from_table(page(history), ["13,004,135"], "What is the population of Lahore?")

    assert answer is not None and answer.findings[0].rows == [["2023", "13,004,135"]]


def test_a_value_in_no_table_is_left_to_the_ordinary_answer() -> None:
    assert from_table(PASSPORT, ["Rs.99,999"], "urgent fee") is None
    assert from_table(PASSPORT, ["Rs.15,000/-", "5 working days"], "urgent fee") is None
    assert from_table(None, ["Rs.15,000/-"], "urgent fee") is None


def test_every_value_shown_is_a_cell_of_the_page() -> None:
    answer = from_table(PASSPORT, ["Rs.15,000/-"], "urgent passport fee")
    cells = {v for r in PASSPORT_ROWS for v in r}

    assert answer is not None and set(answer.values) <= cells


# --- an answer retyped loosely, kept in the page's own words (2026-11-27) ---

def shown_page(text: str) -> Content:
    return Content(text=text)


def test_a_loosely_retyped_amount_is_kept_as_the_page_writes_it() -> None:
    page_ = shown_page("Urgent Fee Rs.15,000/- for 36 pages; 10 years Rs.22,500/-")

    assert page_.as_shown("Rs 15,000") == "Rs.15,000"
    assert page_.as_shown("rs. 22500") == "Rs.22,500"


def test_a_number_inside_a_longer_number_is_not_the_answer() -> None:
    assert shown_page("Total Rs.115,000").as_shown("15,000") is None
    assert shown_page("Rs.15,0001").as_shown("Rs 15,000") is None


def test_words_not_on_the_page_are_not_found() -> None:
    page_ = shown_page("The population is 13,004,135 (2023)")

    assert page_.as_shown("13,004,135") == "13,004,135"
    assert page_.as_shown("14 million") is None
    assert page_.as_shown("1") is None


# --- the planner's rules marked for the provider's cache (2026-11-27) -------

def test_only_the_system_prompt_is_marked_for_the_cache() -> None:
    from backend.orchestrator.llm import cached
    sent = cached([{"role": "system", "content": "rules"}, {"role": "user", "content": "page"}])

    assert sent[0]["content"] == [{"type": "text", "text": "rules",
                                   "cache_control": {"type": "ephemeral"}}]
    assert sent[1] == {"role": "user", "content": "page"}


# --- facts in what the model is shown, beside sentences (2026-11-27) --------

def test_facts_and_sentences_about_the_goal_are_shown_without_breaking() -> None:
    """Live NADRA: facts placed among the sentences broke the joining of
    sentences, and the run died with an IndexError while the spinner turned."""
    from backend.orchestrator.llm_loop import about_the_goal
    from backend.perception.content import Pair
    pairs = [Pair(label=f"Fee for card {n}", value=f"{n},150/-") for n in range(12)]
    pairs.append(Pair(label="Population (2023) — Megacity", value="13,004,135"))
    text = " ".join(f"Sentence {n} says the fee is here. And the fee again." for n in range(40))
    page_ = Content(pairs=pairs, text=text)

    about_the_goal(page_, "What is the fee for a new card?", 1200)  # no IndexError
    shown = about_the_goal(page_, "What is the population of Lahore?", 1200)
    assert "Population (2023) — Megacity: 13,004,135" in shown
