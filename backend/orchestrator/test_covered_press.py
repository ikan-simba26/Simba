"""A final press the site covered is said as not pressed (2026-11-25, evening, live R24).

Pakistan Railways: the person pressed "Do it" for "Next" on the passenger page,
but while they read the final screen the site had put "Your session has
expired. Please log in again!" over the whole page. SIMBA rightly did not
click through it, then said "I pressed 'Next' once, but I can't confirm it
went through", which was not true: nothing was pressed and nothing was sent.
"""

import asyncio
import functools
import http.server
import socketserver
import threading

from backend.orchestrator import voice
from backend.orchestrator.test_calm_planner import Model, Person, go

PAGE = """<!doctype html><html><head><title>Checkout</title></head><body>
<h1>Your order</h1><p>Atomic Habits, 1 copy. Total: Rs. 3,221</p>
<button onclick="fetch('ordered')">Place order</button>
<div id="gone" hidden style="position:fixed;inset:0;z-index:2022;background:rgba(0,0,0,.5)">
 <div style="background:#fff;width:400px;margin:150px auto;padding:20px">
 <p>Your session has expired. Please log in again!</p>
 <button>Cancel</button><button>Re-login</button></div></div>
<script>setTimeout(() => { document.getElementById('gone').hidden = false; }, 5000);</script>
</body></html>"""

REQUESTED: list[str] = []


class _Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - the standard library's name
        REQUESTED.append(self.path)
        super().do_GET()

    def log_message(self, *args) -> None:  # noqa: ARG002 - quiet
        pass


class SlowToDecide(Person):
    """Reads the final screen for a while, as a person does, then says Do it."""

    async def receive(self, message_type, step_index=None, on_other=None):
        if isinstance(message_type, tuple) and "handover.done" in message_type:
            return {"type": "task.cancel", "payload": {}}  # does not sign in again
        shown = self.of("step.presented")
        if shown and shown[-1].get("final"):
            await asyncio.sleep(6)
        return await super().receive(message_type, step_index, on_other)


def test_a_press_the_site_covered_is_not_said_as_pressed(tmp_path_factory) -> None:
    folder = tmp_path_factory.mktemp("covered")
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    server = socketserver.TCPServer(("127.0.0.1", 0),
                                    functools.partial(_Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    REQUESTED.clear()
    person = SlowToDecide()
    go(f"http://127.0.0.1:{server.server_address[1]}/index.html",
       Model([("click", "Place order", None)]), person, goal="Order Atomic Habits")
    server.shutdown()
    assert any(s.get("final") for s in person.of("step.presented"))
    said = str(person.sent[-1])
    assert "I pressed" not in said, said
    # Since 2026-11-28 (R25) a session the site ended is handed to the person
    # as a sign-in, not ended on: this person does not sign in again.
    assert any(h.get("sentence") == voice.HELP_SIGN_IN_AGAIN for h in person.of("handover"))
    assert not any(path.startswith("/ordered") for path in REQUESTED)
