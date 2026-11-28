"""A goal with no plan, done by the AI planner (2026-11-13, the advisor's
direction): through the real loop, a real browser and a page served from this
machine, with only the model scripted.

What has to hold: the model's answer is shown only if the page says it word
for word; it is the answer only when the person says so; "No, keep looking"
goes back to the model; when the model cannot do it, the stuck screen offers a
helper's "Show me once" on that website; and the person is told which
provider worked each move out.
"""

import asyncio
import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OpenGoalPlanner, render_content
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.test_verification import FakeConnection

PAGE = """<!doctype html><html><head><title>Bank holidays</title></head><body>
<h1>UK bank holidays</h1>
<label for="year">Year</label> <input id="year" name="year">
<button id="show" onclick="document.getElementById('more').hidden=false">Show more</button>
<table><thead><tr><th>Date</th><th>Holiday</th></tr></thead><tbody>
<tr><td>25 December</td><td>Christmas Day</td></tr>
<tr><td>26 December</td><td>Boxing Day</td></tr>
</tbody></table>
<p id="more" hidden>More holidays are listed for next year.</p>
</body></html>"""


#: A shop's book page as Readings' was (2026-11-13h): the price in plain text,
#: split over two spans, in no heading, no label/value pair and no large type
#: — so perception's extracted content does not hold it, though the page shows
#: it. A hidden price and a script's are on the page too, and are not shown.
BOOK = """<!doctype html><html><head><title>Atomic Habits</title></head><body>
<h1>Atomic Habits</h1>
<p>by James Clear</p>
<div class="buy"><span>Rs.</span> <span>3896</span> - In Stock</div>
<div style="display:none">Rs. 1999</div>
<script>var listPrice = "Rs. 4999";</script>
<button>Add to Cart</button>
</body></html>"""


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("holidays")
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    (folder / "book.html").write_text(BOOK, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/index.html"
    server.shutdown()


class Scripted:
    """The model: answers from a script, records what it was shown."""

    def __init__(self, script: list[Action], label: str = "Gemini") -> None:
        self.script = list(script)
        self.label = label
        self.pages: list[str] = []
        self.systems: list[str] = []
        self.feedback: list[str | None] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.systems.append(system_prompt)
        self.pages.append(page)
        self.feedback.append(feedback)
        return self.script.pop(0)


class Answering(FakeConnection):
    """Answers each step with the next id in `answers`, then confirms."""

    def __init__(self, answers: list[str]) -> None:
        super().__init__()
        self.answers = list(answers)

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        if self.answers:
            response["payload"]["action_id"] = self.answers.pop(0)
        return response


def answer(text: str) -> Action:
    return Action(action="answer", element_id=0, value=text, reasoning="The page lists it.")


def run(site: str, provider: Scripted, connection: FakeConnection | None = None):
    connection = connection or FakeConnection()
    task = Task(goal="When is Boxing Day?", estimated_steps=3, success=None, about=About())

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run = _Run(page, connection, None, None)
                run.teach_site = site
                await run.open(task.goal, task.estimated_steps, site)
                await carry_out(run, OpenGoalPlanner(provider, task), task)
            finally:
                await browser.close()
    asyncio.run(go())
    return connection


def test_an_answer_the_page_says_is_asked_about_then_shown(site):
    provider = Scripted([answer("26 December")])
    connection = run(site, provider)
    question = connection.of("step.presented")[0]
    assert question["instruction"] == "The page says: 26 December. Is this what you wanted?"
    assert question["worked_out_by"] == "Gemini"
    done = connection.payload_of("task.completed")
    assert done["findings"] == [{"label": voice.WHAT_I_FOUND, "value": "26 December",
                                 "values": [], "rows": []}] or \
        done["findings"][0]["value"] == "26 December"
    # The model saw what the page says, not only what can be pressed.
    assert "What the page says:" in provider.pages[0]
    assert "26 December | Boxing Day" in provider.pages[0]


def test_an_answer_the_page_does_not_say_is_never_shown(site):
    provider = Scripted([answer("27 December"), answer("26 December")])
    connection = run(site, provider)
    # The first was sent back with why, and never reached the person.
    assert "is not on the page word for word" in (provider.feedback[1] or "")
    shown = " ".join(p["instruction"] for p in connection.of("step.presented"))
    assert "27 December" not in shown
    assert connection.payload_of("task.completed")["findings"][0]["value"] == "26 December"


def test_an_answer_the_page_shows_only_in_its_text_is_accepted(site):
    """Readings, 2026-11-13h: the right price, refused twice, because the check
    read only perception's extracted content. It reads the page's text too."""
    book = site.replace("index.html", "book.html")
    provider = Scripted([answer("Rs. 3896")])
    connection = run(book, provider)
    assert "help.requested" not in connection.types()
    assert provider.feedback == [None]
    question = connection.of("step.presented")[0]
    assert question["instruction"] == "The page says: Rs. 3896. Is this what you wanted?"
    assert connection.payload_of("task.completed")["findings"][0]["value"] == "Rs. 3896"


def test_text_the_page_hides_is_still_not_an_answer(site):
    book = site.replace("index.html", "book.html")
    for hidden in ("Rs. 1999", "Rs. 4999"):
        provider = Scripted([answer(hidden), answer(hidden)])
        connection = run(book, provider)
        assert "task.completed" not in connection.types(), hidden
        assert "is not on the page word for word" in (provider.feedback[1] or ""), hidden


def test_an_answer_is_still_word_for_word(site):
    """Words the page does not have are refused, twice, and nothing is kept."""
    book = site.replace("index.html", "book.html")
    provider = Scripted([answer("3,896 rupees"), answer("Rs 3896 only")])
    connection = run(book, provider)
    assert "task.completed" not in connection.types()


def test_an_answer_retyped_loosely_is_kept_in_the_page_s_own_words(site):
    """2026-11-27: "Rs 3896" for the page's "Rs. 3896" is the page's words with a
    dot lost; it is kept as the page writes it, with no second call."""
    book = site.replace("index.html", "book.html")
    provider = Scripted([answer("Rs 3896")])
    connection = run(book, provider, Answering([voice.CONFIRM_ID]))
    assert connection.payload_of("task.completed")["findings"][0]["value"] == "Rs. 3896"
    assert len(provider.feedback) == 1


def test_twice_not_on_the_page_is_stuck_and_offers_a_helper(site):
    provider = Scripted([answer("27 December"), answer("Boxing Day is the 26th")])
    connection = run(site, provider)
    assert "task.completed" not in connection.types()
    help_ = connection.payload_of("help.requested")
    assert help_["reason"] == voice.AI_COULD_NOT
    assert help_["suggestion"] == voice.AI_THEN_TEACH
    assert help_["teach_site"] == site


def test_no_keep_looking_goes_back_to_the_model(site):
    provider = Scripted([answer("25 December"), answer("26 December")])
    connection = run(site, provider, Answering([voice.DECLINE_ID, voice.CONFIRM_ID]))
    assert 'said "25 December" is not what they wanted' in (provider.feedback[1] or "")
    assert connection.payload_of("task.completed")["findings"][0]["value"] == "26 December"


def test_a_move_before_the_answer_is_worked_out_by_the_provider_named(site):
    provider = Scripted([
        Action(action="click", element_id=0, value=None, reasoning="placeholder"),
    ])
    # The id is filled in from the page once it has been read: the button.
    connection = FakeConnection()

    class FindsButton(Scripted):
        async def decide(self, system_prompt, page, goal, feedback=None, history=None):
            self.pages.append(page)
            self.feedback.append(feedback)
            if len(self.pages) == 1:
                line = next(l for l in page.splitlines() if "'Show more'" in l)
                return Action(action="click", element_id=int(line.split(".")[0]),
                              value=None, reasoning="Show the rest.")
            return answer("26 December")

    finder = FindsButton([], label="Groq")
    run(site, finder, connection)
    first = connection.of("step.presented")[0]
    assert first["worked_out_by"] == "Groq"
    assert connection.payload_of("task.completed")["findings"][0]["value"] == "26 December"


def test_what_the_page_says_is_cut_to_fit_a_free_tier():
    from backend.orchestrator.llm_loop import CONTENT_CHARS
    from backend.perception.content import Content, Heading

    long = Content(headings=[Heading(level=2, text="x" * 200) for _ in range(80)])
    rendered = render_content(long)
    assert len(rendered) <= CONTENT_CHARS + len("\n(... the rest is cut)")
    assert rendered.endswith("(... the rest is cut)")
    assert render_content(None) == "(the page says nothing readable)"


# --- the parts of a long page that are about the goal (2026-11-18, BUGS.md W2) ---
#
# Live, dgip.gov.pk's ordinary passport page: 16,044 characters, the delivery
# times at character 4,128 and the fee table at 5,278. The model was shown the
# first 2,400 and said "The fee table is not showing in the text here".

def _passport_page():
    from backend.perception.content import Content, Heading, Row, Table

    # Longer than the planner's budget (6,000 characters since 2026-11-28).
    menu = [Heading(level=3, text=f"Menu item {i}: passport information and services")
            for i in range(150)]
    requirements = " ".join(
        f"Requirement {i}: bring your original passport and one photocopy to the passport office."
        for i in range(60))
    fees = Table(
        headers=("Sno.", "Category", "Period", "Normal Fee", "Urgent Fee"),
        rows=(
            Row(cells=(("Sno.", "1"), ("Category", "36 Pages"), ("Period", "5 Years"),
                       ("Normal Fee", "Rs.9,000/-"), ("Urgent Fee", "Rs.15,000/-"))),
            Row(cells=(("Sno.", ""), ("Category", "36 Pages"), ("Period", "10 Years"),
                       ("Normal Fee", "Rs.13,500/-"), ("Urgent Fee", "Rs.22,500/-"))),
            Row(cells=(("Sno.", "2"), ("Category", "72 Pages"), ("Period", "5 Years"),
                       ("Normal Fee", "Rs.16,500/-"), ("Urgent Fee", "Rs.27,000/-"))),
        ))
    duration = ("Passport shall require following time duration for its delivery after being "
                "successfully processed: Urgent 5 working days. Normal 21 working days.")
    text = requirements + " " + duration + " " + requirements
    return Content(headings=menu, tables=[fees], text=text)


from backend.orchestrator.llm_loop import CONTENT_CHARS  # noqa: E402


def test_a_table_about_the_goal_reaches_the_model_on_a_long_page():
    page = _passport_page()
    goal = "How much does a normal 36-page passport valid for 10 years cost?"
    assert "13,500" not in render_content(page)           # the old cut, kept with no goal
    rendered = render_content(page, goal=goal)
    assert "13,500" in rendered
    assert "Normal Fee" in rendered                         # with the headers it is read by
    assert len(rendered) <= CONTENT_CHARS + len("\n(... the rest is cut)")


def test_a_sentence_about_the_goal_reaches_the_model_on_a_long_page():
    page = _passport_page()
    rendered = render_content(page, goal="How long does an urgent passport take?")
    assert "Urgent 5 working days" in rendered
    assert len(rendered) <= CONTENT_CHARS + len("\n(... the rest is cut)")


def test_a_word_on_every_line_does_not_crowd_out_the_answer():
    # "passport" is in every requirement; "urgent" is in one sentence only.
    page = _passport_page()
    rendered = render_content(page, goal="urgent passport")
    about = rendered.split("The page from the top:")[0]
    assert "Urgent 5 working days" in about
    assert about.count("Requirement") <= 2


def test_an_answer_after_a_run_of_text_with_no_full_stops_is_found():
    # Live, FCCU's /bs-programs/ (18 Nov): the timeline has no full stops, so
    # "...Retake Jan 8, 2027 APPLY NOW Admissions for Computer Science are not
    # open for the Spring." read as one sentence, cut at 300 characters before
    # its end, and the answer never reached the model.
    from backend.perception.content import Content, Heading

    timeline = " ".join(f"Deadline for month {i} applications Dec {i}, 2026 FEAT Accuplacer"
                        f" Dec {i + 2}, 2026 (tentative) Merit List to be Displayed" for i in range(12))
    text = ("Our Bachelor's program is an American-style four-year degree. " * 30 + timeline
            + " APPLY NOW Admissions for Computer Science are not open for the Spring. "
            + "Minimum 50% marks are required for BS Computer Science. " * 20)
    page = Content(headings=[Heading(level=3, text=f"Menu {i}") for i in range(10)], text=text)
    rendered = render_content(page, goal="Is FCCU taking Computer Science admissions for Spring 2027?")
    assert "are not open for the Spring" in rendered.split("The page from the top:")[0]


def test_a_page_that_fits_is_given_whole_and_unchanged():
    from backend.perception.content import Content, Heading

    short = Content(headings=[Heading(level=1, text="Fees")], text="A passport costs Rs 9,000.")
    assert render_content(short, goal="passport fee") == render_content(short)


CHALLENGE = """<!doctype html><html><head><title>Just a moment...</title></head><body>
<h1>Just a moment…</h1><p>Checking your browser before accessing the site.</p></body></html>"""

CAPTCHA_FORM = """<!doctype html><html><head><title>Track your application</title></head>
<body><h1>Track your application</h1>
<label for="ref">Tracking number</label><input id="ref" name="ref">
<label for="cap">Enter the captcha</label><input id="cap" name="captcha">
<button>Track</button></body></html>"""


@pytest.mark.parametrize("html", [CHALLENGE, CAPTCHA_FORM], ids=["bot check", "captcha box"])
def test_a_check_for_a_person_stops_before_the_model_is_asked(tmp_path, html):
    """Found live on 2026-11-13: timeanddate answered with a bot check, and
    the model quoted "Just a moment…" as the answer. A page that wants a
    person is the person's: SIMBA stops and asks no model."""
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    from backend.orchestrator.test_handover import Handing

    try:
        provider = Scripted([answer("Just a moment…")])
        # Since phase 4 the check is handed to the person first; here the
        # person does nothing, so it is still there after two, and SIMBA stops.
        connection = run(f"http://127.0.0.1:{server.server_address[1]}/index.html", provider,
                         Handing())
    finally:
        server.shutdown()
    assert [h["reason"] for h in connection.of("handover")] == ["check", "check"]
    assert connection.of("help.requested")[0]["reason"] == voice.BLOCKED
    assert provider.pages == []
    assert "task.completed" not in connection.types()
