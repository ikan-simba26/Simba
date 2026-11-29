"""Look-ups that failed live, and what they do now (2026-11-22).

  * FCCU (BUGS.md C2): the site's own "Bachelors Programs" link gives "Page
    not found". SIMBA goes back, tells the model that link is broken, and
    never presses it again; the model finds the page another way.
  * Passports (W3): the home page's "Fee" opens a picture of the fee table.
    A link whose address is a picture is refused: its words cannot be read or
    checked. The fee is then read from the page that states it in text.
  * OLX (O4): a price read off the suggestions under a search box, before the
    search was sent, is sent back once: search, then answer from the results.
"""

import functools
import http.server
import socketserver
import threading

import pytest

from backend.orchestrator.llm import Action
from backend.orchestrator.test_calm_planner import Model, go

EDITIONS_PAGE = """<!doctype html><html><head><title>Search results</title></head><body>
<h1>Results for alchemist</h1>
<div class="grid">
 <div class="item"><h3><a href="alchemist.html">The Alchemist</a></h3><p>Our Price Rs.2065</p></div>
 <div class="item"><h3><a href="translation.html">The Alchemist (Translation)</a></h3><p>Our Price Rs.1660</p></div>
 <div class="item"><h3><a href="anniversary.html">The Alchemist 25th Anniversary</a></h3><p>Our Price Rs.2295</p></div>
</div></body></html>"""
BOOK_PAGE = """<!doctype html><html><head><title>The Alchemist</title></head><body>
<h1>The Alchemist</h1><p>Paperback</p><p>Our Price Rs.2065</p></body></html>"""


# Live Readings, 29 Nov: only the translation listed, and the book above it
# ends "You Save: Rs.549", which Haiku read as the translation's price.
ONE_EDITION_PAGE = """<!doctype html><html><head><title>Search results</title></head><body>
<h1>Results for the alchemist</h1>
<div class="grid">
 <div class="item"><h3><a href="laws.html">Laws (Readings Classics)</a></h3>
  <p>Our Price Rs.2195 Rs.1646</p><p>You Save: Rs.549</p></div>
 <div class="item"><h3><a href="translation.html">The Alchemist (Translation)</a></h3>
  <p>Our Price Rs.1845 Rs.1384</p><p>You Save: Rs.461</p></div>
</div></body></html>"""
TRANSLATION_PAGE = """<!doctype html><html><head><title>The Alchemist (Translation)</title></head>
<body><h1>The Alchemist (Translation)</h1><p>Our Price Rs.1384</p></body></html>"""


PAGES = {
    "index.html": """<!doctype html><html><head><title>College</title></head><body>
<h1>Admissions</h1>
<a href="bs-programs.html">Bachelors Programs</a>
<a href="programmes.html">All programmes</a>
<a href="fee.jpg">Fee</a>
<a href="ordinary.html">Ordinary passport</a>
</body></html>""",
    "programmes.html": """<!doctype html><html><head><title>Programmes</title></head><body>
<h1>Programmes</h1><p>BS Computer Science: Spring intake closed.</p></body></html>""",
    "ordinary.html": """<!doctype html><html><head><title>Ordinary passport</title></head><body>
<h1>Ordinary passport</h1><table><tr><th>Pages</th><th>Normal</th></tr>
<tr><td>36 pages, 10 years</td><td>Rs.13,500/-</td></tr></table></body></html>""",
    "search.html": """<!doctype html><html><head><title>Ads</title></head><body>
<h1>Find anything</h1>
<div><input type="search" name="q" aria-label="Search ads"
 oninput="document.getElementById('hint').hidden = !this.value"></div>
<p>Popular today</p>
<button onclick="location.href='results.html'">Search</button>
<ul id="hint" hidden><li>used laptop Rs 11,000</li></ul>
</body></html>""",
    "editions.html": EDITIONS_PAGE,
    "one-edition.html": ONE_EDITION_PAGE,
    "translation.html": TRANSLATION_PAGE,
    "alchemist.html": BOOK_PAGE,
    "home.html": """<!doctype html><html><head><title>Ads</title></head><body>
<h1>Buy and sell anything</h1><p>Featured: Honda City 2019, Lahore, Rs 5.70 Lac</p>
<p>Sell your car, your house or your phone in minutes. Sell your car, your house or your phone in minutes. Sell your car, your house or your phone in minutes. Sell your car, your house or your phone in minutes. Sell your car, your house or your phone in minutes. Sell your car, your house or your phone in minutes. </p>
<a href="results.html">All laptops</a></body></html>""",
    "results.html": """<!doctype html><html><head><title>Results</title></head><body>
<h1>Results for used laptop</h1><p>Dell Latitude, used laptop, Rs 45,000</p></body></html>""",
}


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder = tmp_path_factory.mktemp("lookups")
    for name, body in PAGES.items():
        (folder / name).write_text(body, encoding="utf-8")
    (folder / "fee.jpg").write_bytes(b"\xff\xd8\xff\xe0 not really a picture")

    class Handler(http.server.SimpleHTTPRequestHandler):
        def send_error(self, code, message=None, explain=None):  # a site's own 404 page
            if code != 404:
                return super().send_error(code, message, explain)
            body = b"<!doctype html><title>Page not found</title><h1>Page not found</h1>" \
                   b"<a href='index.html'>Home</a>"
            self.send_response(404)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # noqa: ARG002
            pass

    server = socketserver.TCPServer(("127.0.0.1", 0),
                                    functools.partial(Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_a_page_not_found_is_left_and_its_link_never_pressed_again(site) -> None:
    model = Model([("click", "Bachelors Programs", None),
                   ("click", "All programmes", None),
                   Action(action="answer", element_id=0,
                          value="BS Computer Science: Spring intake closed.",
                          reasoning="The Spring intake is closed.")])
    person = go(f"{site}/index.html", model, goal="Is BS Computer Science open for Spring?")
    assert any("Page not found" in (f or "") and "Bachelors Programs" in (f or "")
               for f in model.feedback), model.feedback
    done = person.payload_of("task.completed")
    assert "Spring intake closed" in " ".join(f["value"] for f in done["findings"])


def test_a_link_that_opens_a_picture_is_refused(site) -> None:
    model = Model([("click", "Fee", None),
                   ("click", "Ordinary passport", None),
                   Action(action="answer", element_id=0, value="Rs.13,500/-",
                          reasoning="A 36-page passport for 10 years costs Rs.13,500.")])
    person = go(f"{site}/index.html", model,
                goal="How much is a 36 page passport for 10 years?")
    assert any("opens a picture" in (f or "") for f in model.feedback), model.feedback
    done = person.payload_of("task.completed")
    assert "13,500" in " ".join(f["value"] for f in done["findings"])


def test_a_price_is_not_read_before_the_search_is_sent(site) -> None:
    model = Model([("type", "Search ads", "used laptop"),
                   Action(action="answer", element_id=0, value="Rs 11,000",
                          reasoning="A used laptop is Rs 11,000."),
                   ("click", "Search'", None),
                   Action(action="answer", element_id=0, value="Rs 45,000",
                          reasoning="A used Dell Latitude is Rs 45,000.")])
    person = go(f"{site}/search.html", model, goal="Find the price of a used laptop")
    assert any("have not searched yet" in (f or "") for f in model.feedback), model.feedback
    done = person.payload_of("task.completed")
    assert "45,000" in " ".join(f["value"] for f in done["findings"])


def test_a_card_that_only_says_price_is_not_about_the_book() -> None:
    """Readings, 2026-11-20: twelve cards for "The Alchemist", among them
    "Watch Hollow", whose card text says "Our Price" like every card."""
    from backend.orchestrator.cards import Card
    from backend.orchestrator.llm_loop import cards_about
    cards = [Card(0, "The Alchemist Our Price", "Rs.2065", "The Alchemist", False, None),
             Card(1, "Watch Hollow Our Price", "Rs.1450", "Watch Hollow", False, None),
             Card(2, "The Alchemist (Translation) Our Price", "Rs.1660", "x", False, None)]
    kept = cards_about(cards, "Find the price of the book The Alchemist", set())
    assert [c.index for c in kept] == [0, 2]


def test_a_price_off_a_list_of_editions_is_read_on_the_exact_one_s_page(site) -> None:
    model = Model([Action(action="answer", element_id=0, value="Our Price Rs.1660",
                          reasoning="The Alchemist costs Rs.1660."),
                   Action(action="answer", element_id=0, value="Our Price Rs.2065",
                          reasoning="The Alchemist costs Rs.2065.")])
    person = go(f"{site}/editions.html", model,
                goal="Find the price of the book The Alchemist")
    done = person.payload_of("task.completed")
    words = " ".join(f["value"] for f in done["findings"])
    assert "2065" in words and "1660" not in words, words


def test_a_lone_match_s_price_that_its_card_does_not_show_is_read_on_its_page(site) -> None:
    model = Model([Action(action="answer", element_id=0, value="Rs.549",
                          reasoning="The Alchemist (Translation) is Rs.549."),
                   Action(action="answer", element_id=0, value="Our Price Rs.1384",
                          reasoning="The Alchemist (Translation) is Rs.1384.")])
    person = go(f"{site}/one-edition.html", model,
                goal="Find the price of the book The Alchemist")
    done = person.payload_of("task.completed")
    words = " ".join(f["value"] for f in done["findings"])
    assert "1384" in words and "549" not in words, words


def test_a_price_not_next_to_what_the_goal_names_is_sent_back(site) -> None:
    """A price that the page does not put next to what the goal names (here a
    featured car) is not the price of a used laptop."""
    model = Model([Action(action="answer", element_id=0, value="Rs 5.70 Lac",
                          reasoning="A used laptop is Rs 5.70 Lac."),
                   ("click", "All laptops", None),
                   Action(action="answer", element_id=0, value="Rs 45,000",
                          reasoning="A used Dell Latitude laptop is Rs 45,000.")])
    person = go(f"{site}/home.html", model, goal="Find the price of a used laptop")
    assert any("not next to what the goal names" in (f or "") for f in model.feedback)
    done = person.payload_of("task.completed")
    assert "45,000" in " ".join(f["value"] for f in done["findings"])
