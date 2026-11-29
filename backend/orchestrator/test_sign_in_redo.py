"""After a sign-in the site may start over; SIMBA redoes the search without
asking the person again, and does not give up for the asks it was refused
before (2026-11-25, BUGS.md R21 and R22).

Pakistan Railways, live, 2026-11-25 evening: the booking reached the site's
sign-in, Raham signed in, and the site went back to its home page with the
search gone. SIMBA typed the search again, but

  * asked "Which Lahore station?" and "Which Karachi station?" again (R21),
    though the person had chosen from the same lists minutes before; and
  * stopped with "I couldn't work out how to do this on this website" after
    the date (R22): the model's refused "ask" moves were counted over the
    whole run, two at most, and one had been spent before the sign-in.
"""

import functools
import http.server
import socketserver
import threading

from backend.orchestrator.llm import Action
from backend.orchestrator.test_calm_planner import PRICE, Model, Person, go, shop  # noqa: F401
from backend.orchestrator.test_class_choice import Asker

PAGE = """<!doctype html><html><head><title>Trains</title></head><body>
<h1>Book a train</h1>
<label>From <input id="from" aria-label="From"
  oninput="document.getElementById('list').hidden = !this.value"></label>
<ul id="list" hidden style="position:absolute;top:60px;left:10px;background:#fff;list-style:none;margin:0;padding:4px;border:1px solid #999">
<li style="cursor:pointer;padding:4px" onclick="pick(this)">LAHORE JN</li>
<li style="cursor:pointer;padding:4px" onclick="pick(this)">LAHORE CANTT</li>
</ul>
<a href="index.html?again=1">Back to search</a>
<p id="said"></p>
<script>
// Signed in, the site shows its account link (a different page from the first).
if (location.search) document.body.insertAdjacentHTML('afterbegin', '<a href="#">My bookings</a>');
function pick(li) {
  document.getElementById('from').value = li.textContent;
  document.getElementById('list').hidden = true;
  document.getElementById('said').innerHTML = 'From: ' + li.textContent + ' <button>Search</button>';
  fetch('picked?s=' + encodeURIComponent(li.textContent));
}
</script>
</body></html>"""

REQUESTED: list[str] = []


class _Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - the standard library's name
        REQUESTED.append(self.path)
        super().do_GET()

    def log_message(self, *args) -> None:  # noqa: ARG002 - quiet
        pass


def _site(tmp_path_factory) -> str:
    folder = tmp_path_factory.mktemp("redo")
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    handler = functools.partial(_Handler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/index.html"


class Picker(Person):
    """Presses the offered button whose words are `wanted`, else confirms."""

    def __init__(self, wanted: str) -> None:
        super().__init__()
        self.wanted = wanted

    async def receive(self, message_type, step_index=None, on_other=None):
        shown = self.of("step.presented")
        actions = shown[-1]["actions"] if shown else []
        pick = next((a["id"] for a in actions if a["label"] == self.wanted), "confirm")
        return {"type": "step.response",
                "payload": {"step_index": step_index, "action_id": pick, "input_values": {}}}


def ended(person: Person) -> str:
    return next(name for name, _ in reversed(person.sent)
                if name in ("task.completed", "task.failed", "help.requested"))


QUESTION = "Which Lahore station do you want, Lahore Jn. or Lahore Cantt?"
DONE = Action(action="answer", element_id=0, value="From: LAHORE CANTT",
              reasoning="You are leaving from LAHORE CANTT.")


def test_a_list_the_person_answered_is_not_asked_again_after_the_site_starts_over(
        tmp_path_factory):
    model = Asker([
        ("type", "From", "Lahore"),
        ("ask", "LAHORE JN", QUESTION),
        ("click", "Back to search", None),
        ("type", "From", "Lahore"),
        ("ask", "LAHORE JN", QUESTION),
        DONE,
    ])
    REQUESTED.clear()
    person = Picker("LAHORE CANTT")
    go(_site(tmp_path_factory), model, person,
       goal="Find a train from Lahore on Pakistan Railways")
    questions = [step for step in person.asked()
                 if any(a["label"] == "LAHORE CANTT" for a in step["actions"])]
    # Asked once; the second time the person's own answer is pressed.
    assert len(questions) == 1
    picked = [path for path in REQUESTED if path.startswith("/picked")]
    assert picked == ["/picked?s=LAHORE%20CANTT"] * 2
    assert ended(person) == "task.completed"


def test_refused_asks_are_counted_in_a_row_not_over_the_whole_run(shop):  # noqa: F811
    # Three refused asks, each after a move that did something: none is a
    # run of three, so the model is sent back each time and the run answers.
    model = Model([("ask", "Keyword", None), ("click", "Toggle panel", None),
                   ("ask", "Keyword", None), ("click", "Toggle panel", None),
                   ("ask", "Keyword", None), ("type", "Keyword", "Atomic Habits"),
                   PRICE])
    person = go(shop, model)
    sent_back = [f for f in model.feedback if f and "nothing here to choose between" in f]
    assert len(sent_back) == 3
    assert ended(person) == "task.completed"


def test_three_refused_asks_in_a_row_still_stop(shop):  # noqa: F811
    model = Model([("ask", "Keyword", None), ("ask", "Keyword", None),
                   ("ask", "Keyword", None)])
    person = go(shop, model)
    assert ended(person) == "help.requested"
