"""An answer is tied to what the page says it is (2026-11-22).

FCCU, live, 2026-11-22: the Bachelor's TIMELINE lists three cycles, each with
its own application deadline, test date and merit list. The model was shown
only the timeline's first 200 characters, cut at "Deadline for Dec", said
"the December deadline date is cut off on this page", and went to the
application form instead. Even when it does answer, a bare "Dec 10, 2026" does
not say whether it is the last day to apply or the test (Dec 12): the same
month holds both.

What has to hold now:

  * a timeline split into pieces reaches the model whole around the part that
    is about the goal, and "December" in a goal finds "Dec" on a page;
  * the model may give each value under the page's own name for it,
    "Deadline for Dec applications: Dec 10, 2026"; the name must be on the
    page right before the value, so the application deadline cannot be
    passed off under the test's name or the other way round;
  * the closing screen shows each value under that name, and the final check
    and the proof picture still use the value alone.
"""

from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import (
    about_the_goal,
    answer_sentence,
    render_content,
    tie,
)
from backend.orchestrator.test_calm_planner import Model, go  # noqa: F401 - shop
from backend.perception.content import Content, Heading

# The page's own text as SIMBA read it on 2026-11-22 (backend log), with the
# rest of the page round it so that it is too long to give the model whole.
TIMELINE = (
    "TIMELINE November 2026 FEAT Deadline for Nov applications Nov 24, 2026 FEAT "
    "Accuplacer Dec 5, 2026 (tentative) Merit List to be Displayed Dec 9, 2026 "
    "(tentative) December 2026 FEAT Deadline for Dec applications Dec 10, 2026 FEAT "
    "Accuplacer Dec 12, 2026 (tentative) Merit List to be Displayed Dec 16, 2026 "
    "(tentative) January 2027 FEAT Deadline for Jan applications Jan 5, 2027 FEAT "
    "Accuplacer Jan 7, 2027 (tentative) Merit List to be Displayed Jan 11, 2027 "
    "(tentative) Retake Jan 8, 2027 APPLY NOW")
FILLER = " ".join(
    f"Students who have completed Intermediate, A Level or DAE may apply to programme {n}."
    for n in range(40))
PAGE_TEXT = ("Our Bachelor's program is an American-style four-year degree program. "
             "Admissions are now open for the Spring 2027 Session. " + TIMELINE + " "
             "Admissions for Computer Science are not open for the Spring. " + FILLER)
CONTENT = Content(headings=[Heading(level=1, text="Bachelor's Admissions")], text=PAGE_TEXT)
DECEMBER = "When is the deadline for December Bachelor's admissions at FCCU?"
ANY = "When is the deadline for Bachelor's admissions at FCCU?"


# --- the whole timeline reaches the model -----------------------------------------


def test_the_part_about_december_holds_the_december_deadline() -> None:
    about = about_the_goal(CONTENT, DECEMBER)
    assert "Deadline for Dec applications Dec 10, 2026" in about


def test_every_cycle_reaches_the_model_on_the_general_question() -> None:
    shown = render_content(CONTENT, goal=ANY)
    for said in ("Deadline for Nov applications Nov 24, 2026",
                 "Deadline for Dec applications Dec 10, 2026",
                 "Deadline for Jan applications Jan 5, 2027"):
        assert said in shown, said


# --- each value under the page's own name for it -----------------------------------


def test_a_value_is_tied_to_the_name_right_before_it() -> None:
    assert tie(CONTENT, "Deadline for Dec applications: Dec 10, 2026") == (
        "Deadline for Dec applications", "Dec 10, 2026")
    assert tie(CONTENT, "FEAT Accuplacer: Dec 12, 2026 (tentative)") == (
        "FEAT Accuplacer", "Dec 12, 2026 (tentative)")


def test_the_test_date_cannot_be_given_as_the_deadline_to_apply() -> None:
    # Both on the page, but Dec 12 is the test's: the deadline's name is not
    # right before it.
    assert tie(CONTENT, "Deadline for Dec applications: Dec 12, 2026") is None
    assert tie(CONTENT, "FEAT Accuplacer: Dec 10, 2026") is None


def test_a_value_without_a_name_is_as_before() -> None:
    assert tie(CONTENT, "Dec 10, 2026") == (None, "Dec 10, 2026")
    assert tie(CONTENT, "Dec 11, 2026") is None


def test_a_name_the_page_does_not_have_is_refused() -> None:
    assert tie(CONTENT, "Last date to apply: Dec 10, 2026") is None


def test_a_sentence_may_hold_the_values_without_their_names() -> None:
    said = ("Deadline for Nov applications: Nov 24, 2026 | Deadline for Dec applications: "
            "Dec 10, 2026 | Deadline for Jan applications: Jan 5, 2027")
    sentence = ("There are three deadlines to apply: Nov 24, 2026, then Dec 10, 2026, "
                "and the last is Jan 5, 2027.")
    assert answer_sentence(said, sentence, ANY) == sentence


def _timeline_table() -> Content:
    from backend.perception.content import Row, Table
    rows = [("Deadline for Nov applications", "Nov 24, 2026"),
            ("FEAT Accuplacer", "Dec 5, 2026 (tentative)"),
            ("Deadline for Dec applications", "Dec 10, 2026"),
            ("FEAT Accuplacer", "Dec 12, 2026 (tentative)")]
    table = Table(headers=("", ""), rows=tuple(
        Row(cells=(("", name), ("", date))) for name, date in rows))
    return Content(tables=[table], text=PAGE_TEXT)


def test_a_bare_value_takes_the_name_of_the_one_row_that_holds_it() -> None:
    # Live, 2026-11-22: the model answered "Dec 10, 2026" alone; the page's
    # table row says what it is.
    from backend.orchestrator.llm_loop import name_of
    content = _timeline_table()
    assert name_of(content, "Dec 10, 2026") == "Deadline for Dec applications"
    assert name_of(content, "Dec 12, 2026 (tentative)") == "FEAT Accuplacer"
    # Not in a row, or in a cell with more than the value: no name is made up.
    assert name_of(content, "Spring 2027") is None
    assert name_of(content, "2026") is None


# --- through the real loop and a real browser ---------------------------------------

PAGE = f"""<!doctype html><html><head><title>Bachelor's Admissions</title></head><body>
<h1>Bachelor's Admissions</h1>
<p>Admissions are now open for the Spring 2027 Session.</p>
<div><strong>TIMELINE</strong>
<div><p>November 2026 FEAT</p>
 <div><span>Deadline for Nov applications</span>&#9;<span>Nov 24, 2026</span></div>
 <div><span>FEAT Accuplacer</span>&#9;<span>Dec 5, 2026 (tentative)</span></div></div>
<div><p>December 2026 FEAT</p>
 <div><span>Deadline for Dec applications</span>&#9;<span>Dec 10, 2026</span></div>
 <div><span>FEAT Accuplacer</span>&#9;<span>Dec 12, 2026 (tentative)</span></div></div>
<div><p>January 2027 FEAT</p>
 <div><span>Deadline for Jan applications</span>&#9;<span>Jan 5, 2027</span></div>
 <div><span>FEAT Accuplacer</span>&#9;<span>Jan 7, 2027 (tentative)</span></div></div>
</div>
<p>{FILLER}</p>
</body></html>"""


def _site(tmp_path_factory) -> str:
    import functools
    import http.server
    import socketserver
    import threading
    folder = tmp_path_factory.mktemp("fccu")
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/index.html"


def test_the_closing_screen_names_each_value_as_the_page_does(tmp_path_factory) -> None:
    said = ("Deadline for Nov applications: Nov 24, 2026 | Deadline for Dec applications: "
            "Dec 10, 2026 | Deadline for Jan applications: Jan 5, 2027")
    model = Model([Action(action="answer", element_id=0, value=said, reasoning=(
        "There are three deadlines to apply: Nov 24, 2026, then Dec 10, 2026, "
        "and the last is Jan 5, 2027."))])
    person = go(_site(tmp_path_factory), model, goal=ANY)
    done = person.payload_of("task.completed")
    assert [(f["label"], f["value"]) for f in done["findings"]] == [
        ("Deadline for Nov applications", "Nov 24, 2026"),
        ("Deadline for Dec applications", "Dec 10, 2026"),
        ("Deadline for Jan applications", "Jan 5, 2027")]
    assert done["explanation"].startswith("There are three deadlines to apply")


def test_a_test_date_under_the_deadline_s_name_is_sent_back(tmp_path_factory) -> None:
    wrong = Action(action="answer", element_id=0,
                   value="Deadline for Dec applications: Dec 12, 2026 (tentative)",
                   reasoning="The deadline is Dec 12, 2026 (tentative).")
    right = Action(action="answer", element_id=0,
                   value="Deadline for Dec applications: Dec 10, 2026",
                   reasoning="The last day to apply for December is Dec 10, 2026.")
    model = Model([wrong, right])
    person = go(_site(tmp_path_factory), model, goal=DECEMBER)
    assert "Deadline for Dec applications" in (model.feedback[1] or "")
    done = person.payload_of("task.completed")
    assert [(f["label"], f["value"]) for f in done["findings"]] == [
        ("Deadline for Dec applications", "Dec 10, 2026")]


def test_a_sentence_may_carry_a_number_the_page_shows() -> None:
    # Live, OLX, 2026-11-25: "The Lenovo ThinkPad Core i5 laptop, used, is
    # priced at Rs 29,000." was dropped for its "5", and the answer said only
    # "Rs 29,000", not what it was the price of. A number the page itself shows
    # may ride in; one it does not show still may not.
    from backend.orchestrator.llm_loop import answer_sentence
    said = "The Lenovo ThinkPad Core i5 laptop, used, is priced at Rs 29,000."
    goal = "Find the price of a used laptop on OLX"
    assert answer_sentence("Rs 29,000", said, goal, "ThinkPad Core i5 8th gen Rs 29,000") == said
    assert answer_sentence("Rs 29,000", said, goal, "ThinkPad Rs 29,000") is None
    assert answer_sentence("Rs 29,000", "It is Rs 29,000 plus Rs 500 delivery.", goal,
                           "Rs 29,000") is None


def test_a_sentence_never_carries_another_amount_of_money() -> None:
    # Live Readings, 2026-11-25: "Our Price: Rs.2065, down from Rs.2295" put
    # the crossed-out price beside the price. The answer is shown by itself.
    from backend.orchestrator.llm_loop import answer_sentence
    goal = "Find the price of the book The Alchemist on Readings"
    page = "The Alchemist Our Price: Rs.2065 Rs.2295 Paperback 2011"
    said = "The Alchemist (Paperback, 2011 edition) is listed at Our Price: Rs.2065, down from Rs.2295."
    assert answer_sentence("Rs.2065", said, goal, page) is None
    plain = "The Alchemist (Paperback, 2011 edition) is listed at Rs.2065."
    assert answer_sentence("Rs.2065", plain, goal, page) == plain

