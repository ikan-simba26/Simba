"""A choice the site asks as radio buttons is asked of the person (2026-11-22).

Pakistan Railways, live, 2026-11-22 (BUGS.md R8): after "Booking" on the 6DN
Green Line the site opens a dialog, "Please choose", with one radio button per
class (Economy Rs.5600 up to AC Business Rs.14600) and Confirm. The model
rightly asked the person which class. SIMBA sent the question back three
times, "There is nothing on this page to choose between yet", because it only
looked for a drop-down's options and for result cards, and the run stopped
there, before sign-in.

What has to hold now:

  * the radio buttons of the dialog are the buttons of the question, and
    nothing behind the dialog (the day radios of the results page) is;
  * the question is asked in its own words, without the list of options the
    buttons already give;
  * the class the person presses is the one pressed on the page, and the run
    goes on from there.
"""

import functools
import http.server
import socketserver
import threading

from backend.orchestrator.llm import Action
from backend.orchestrator.test_calm_planner import Model, Person, go

PAGE = """<!doctype html><html><head><title>Results</title>
<style>
#dialog{display:none;position:fixed;inset:0;z-index:1000;background:rgba(0,0,0,.5)}
#dialog .box{background:#fff;width:420px;margin:120px auto;padding:20px}
</style></head><body>
<h1>Trains, Lahore to Karachi</h1>
<p><label><input type="radio" name="day" value="27">11/27</label>
<label><input type="radio" name="day" value="28">11/28</label>
<label><input type="radio" name="day" value="29">11/29</label></p>
<table><tr><th>Train No.</th><th>Time</th><th>Remark</th></tr>
<tr><td>6DN Green Line</td><td>20:40</td>
<td><button onclick="document.getElementById('dialog').style.display='block'">Booking</button></td>
</tr></table>
<div id="dialog" role="dialog" aria-modal="true"><div class="box">
<input type="text" readonly placeholder="Please choose" aria-label="Please choose">
<p><label><input type="radio" name="cls" value="Economy">Economy (Seat) Rs.5600.0</label></p>
<p><label><input type="radio" name="cls" value="AC Standard">AC Lower / Standard (Berth) Rs.11650.0</label></p>
<p><label><input type="radio" name="cls" value="AC Parlor">AC Parlor Rs.13200.0</label></p>
<button onclick="document.getElementById('dialog').style.display='none'">Cancel</button>
<button onclick="var c=document.querySelector('input[name=cls]:checked');
location.href='summary.html?c='+encodeURIComponent(c?c.value:'none')">Confirm</button>
</div></div>
</body></html>"""

SUMMARY = """<!doctype html><html><head><title>Summary</title></head><body>
<h1>Your journey</h1><p id="chosen"></p><a href="index.html">Back to search</a>
<script>document.getElementById('chosen').textContent =
  'Class chosen: ' + new URLSearchParams(location.search).get('c');</script>
</body></html>"""

GOAL = "Book me a train from Lahore to Karachi next Friday on Pakistan Railways"
QUESTION = ("Which class would you like: Economy (Seat) Rs.5600.0, AC Lower / Standard "
            "(Berth) Rs.11650.0, or AC Parlor Rs.13200.0?")


#: Every address the site was asked for: what the page itself sent, not what
#: SIMBA showed.
REQUESTED: list[str] = []


class _Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - the standard library's name
        REQUESTED.append(self.path)
        super().do_GET()

    def log_message(self, *args) -> None:  # noqa: ARG002 - quiet
        pass


def _site(tmp_path_factory, page: str = PAGE) -> str:
    folder = tmp_path_factory.mktemp("rail")
    (folder / "index.html").write_text(page, encoding="utf-8")
    (folder / "summary.html").write_text(SUMMARY, encoding="utf-8")
    handler = functools.partial(_Handler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/index.html"


class Asker(Model):
    """The script's ("ask", words, question) asks about that element in the
    model's own words; everything else is as `Model`."""

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        step = self.script[0] if self.script else None
        if isinstance(step, tuple) and step[0] == "ask":
            self.script.pop(0)
            self.systems.append(system_prompt)
            self.pages.append(page)
            self.feedback.append(feedback)
            line = next(line for line in page.splitlines() if f"'{step[1]}" in line)
            return Action(action="ask", element_id=int(line.split(".", 1)[0]), value=None,
                          reasoning=step[2])
        return await super().decide(system_prompt, page, goal, feedback, history)


class Chooser(Person):
    """Presses the button whose words start with `wanted` when one is
    offered, and confirms everything else."""

    def __init__(self, wanted: str) -> None:
        super().__init__()
        self.wanted = wanted

    async def receive(self, message_type, step_index=None, on_other=None):
        shown = self.of("step.presented")
        actions = shown[-1]["actions"] if shown else []
        pick = next((a["id"] for a in actions if a["label"].startswith(self.wanted)), "confirm")
        return {"type": "step.response",
                "payload": {"step_index": step_index, "action_id": pick, "input_values": {}}}


def _run(tmp_path_factory) -> tuple[Person, Asker]:
    model = Asker([
        ("click", "Booking", None),
        ("ask", "Please choose", QUESTION),
        ("click", "Confirm", None),
        # Past Confirm a real site asks for a sign-in; the run here need not
        # go further than what the site received.
        Action(action="answer", element_id=0, value="Class chosen: AC Standard",
               reasoning="You chose AC Standard."),
    ])
    REQUESTED.clear()
    person = Chooser("AC Lower")
    go(_site(tmp_path_factory), model, person, goal=GOAL)
    return person, model


# Live, 2026-11-22 after the fix: the site's dialog has Economy ticked when it
# opens. The person chose Economy, the press was rightly skipped ("choice
# already made"), and the model, shown no sign of the tick, asked again.
TICKED = PAGE.replace('value="Economy">', 'value="Economy" checked>')


def test_a_choice_made_is_not_asked_again_and_the_tick_is_shown(tmp_path_factory) -> None:
    model = Asker([
        ("click", "Booking", None),
        ("ask", "Please choose", QUESTION),
        ("ask", "Please choose", "Which seat class would you like?"),
        ("click", "Confirm", None),
        Action(action="answer", element_id=0, value="Class chosen: Economy",
               reasoning="You chose Economy."),
    ])
    REQUESTED.clear()
    person = Chooser("Economy")
    go(_site(tmp_path_factory, TICKED), model, person, goal=GOAL)
    asked = [step for step in person.of("step.presented")
             if any(a["label"].startswith("Economy") for a in step["actions"])]
    assert len(asked) == 1
    assert any("already chose" in (f or "") for f in model.feedback)
    assert any("'Economy (Seat) Rs.5600.0' [checked]" in page for page in model.pages)
    assert "/summary.html?c=Economy" in REQUESTED


# The live dialog's own build, read off the page on 2026-11-22 (Element UI):
# each choice is a `<label role="radio" aria-checked="true">` round a hidden
# input. The reading lists the label, and a label holds no tick of its own, so
# the second question reached the person after all.
CLASSES = [("1", "Economy (Seat) Rs.5600.0"), ("4", "AC Lower / Standard (Berth) Rs.11650.0"),
           ("5", "AC Parlor Rs.13200.0")]
LABELS = "".join(
    f'<p><label role="radio" class="el-radio{" is-checked" if v == "1" else ""}"'
    f'{" aria-checked=" + chr(34) + "true" + chr(34) if v == "1" else ""} tabindex="0">'
    f'<input type="radio" aria-hidden="true" tabindex="-1" value="{v}"'
    f'{" checked" if v == "1" else ""} style="display:none">{words}</label></p>'
    for v, words in CLASSES)
TICK = """<script>
document.querySelectorAll('label[role=radio]').forEach(l => l.addEventListener('click', () => {
  document.querySelectorAll('label[role=radio]').forEach(o => {
    const on = o === l; o.querySelector('input').checked = on;
    if (on) o.setAttribute('aria-checked', 'true'); else o.removeAttribute('aria-checked');
  });
}));
function chosen() { const i = document.querySelector('label[role=radio] input:checked');
  return i ? i.value : 'none'; }
</script>"""
ELEMENT_UI = (PAGE.split('<p><label><input type="radio" name="cls"')[0] + LABELS
              + '<button onclick="document.getElementById(\'dialog\').style.display=\'none\'">'
              + 'Cancel</button><button onclick="location.href=\'summary.html?c=\'+chosen()">'
              + "Confirm</button></div></div>" + TICK + "</body></html>")


def test_a_choice_made_on_aria_radios_is_not_asked_again(tmp_path_factory) -> None:
    model = Asker([
        ("click", "Booking", None),
        ("ask", "Please choose", QUESTION),
        ("ask", "Please choose", "Which seat class would you like?"),
        ("click", "Confirm", None),
        Action(action="answer", element_id=0, value="Class chosen: 1",
               reasoning="You chose Economy."),
    ])
    REQUESTED.clear()
    person = Chooser("Economy")
    go(_site(tmp_path_factory, ELEMENT_UI), model, person, goal=GOAL)
    asked = [step for step in person.of("step.presented")
             if any(a["label"].startswith("Economy") for a in step["actions"])]
    assert len(asked) == 1
    assert any("already chose" in (f or "") for f in model.feedback)
    assert "/summary.html?c=1" in REQUESTED


def test_the_dialog_s_radio_buttons_are_asked_and_the_one_pressed_is_chosen(
        tmp_path_factory) -> None:
    person, model = _run(tmp_path_factory)
    asked = [step for step in person.of("step.presented")
             if any(a["label"].startswith("Economy") for a in step["actions"])]
    assert asked, "the class question was never asked"
    labels = [a["label"] for a in asked[0]["actions"]]
    assert labels[:3] == ["Economy (Seat) Rs.5600.0", "AC Lower / Standard (Berth) Rs.11650.0",
                          "AC Parlor Rs.13200.0"]
    assert not any(label.startswith("11/") for label in labels)
    # The question, without the options the buttons already give.
    assert asked[0]["instruction"] == "Which class would you like?"
    # Never sent back as "nothing to choose between", nor the press of the
    # class taken for a move that changed nothing.
    assert not any("nothing on this page to choose" in (f or "") for f in model.feedback)
    assert not any("changed nothing" in (f or "") for f in model.feedback)
    # Confirm on the site's dialog still waits for the person.
    assert any("Confirm" in step["instruction"] and step["requires_confirmation"]
               for step in person.of("step.presented"))
    # The class the person pressed is the one the site was sent.
    assert "/summary.html?c=AC%20Standard" in REQUESTED


# --- which radio buttons, when there is no dialog -----------------------------

from backend.orchestrator.llm_loop import _Choice, _question_alone, _radio_choices  # noqa: E402
from backend.perception.serializer import Element  # noqa: E402


def _radio(id_: int, label: str, name: str) -> Element:
    return Element(id=id_, role="radio", label=label, type="radio", tag="input",
                   input_type="radio", name=name)


def _ask(reasoning: str, element: Element | None = None) -> "_Choice":
    return _Choice(action=Action(action="ask", element_id=element.id if element else 0,
                                 value=None, reasoning=reasoning), element=element)


PAGE_RADIOS = [_radio(1, "11/27", "day"), _radio(2, "11/28", "day"),
               _radio(3, "Economy (Seat) Rs.5600.0", "cls"),
               _radio(4, "AC Parlor Rs.13200.0", "cls")]


def test_the_group_the_question_names_is_the_one_asked() -> None:
    chosen = _radio_choices(_ask("Which class: Economy or AC Parlor?"), PAGE_RADIOS)
    assert [e.id for e in chosen] == [3, 4]


def test_the_group_of_the_radio_asked_about_is_the_one_asked() -> None:
    chosen = _radio_choices(_ask("Which day?", PAGE_RADIOS[0]), PAGE_RADIOS)
    assert [e.id for e in chosen] == [1, 2]


def test_two_groups_and_a_question_naming_neither_asks_nothing() -> None:
    assert _radio_choices(_ask("Which one would you like?"), PAGE_RADIOS) == []


def test_the_question_loses_the_options_the_buttons_give() -> None:
    assert _question_alone("Which class: Economy Rs.5600, or AC Parlor?") == "Which class?"
    assert _question_alone("Which class would you like?") == "Which class would you like?"
