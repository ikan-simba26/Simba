"""A website that signs the person out before an agreed press (2026-11-28, R25).

Pakistan Railways ends a session after about 30 minutes and says so over the
page. Until now the agreed press was refused as covered and the run ended
("I didn't press it"). Now the sign-in is handed to the person on the real
page, the run goes on with the choices kept, and the press gets a fresh final
screen: never pressed on a yes given to a page that has since gone."""

import asyncio
import functools
import http.server
import socketserver
import threading

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.test_calm_planner import Model, Person, go

PAGE = """<!doctype html><html><head><title>Checkout</title></head><body>
<h1>Your order</h1><p id="state">Atomic Habits, 1 copy. Total: Rs. 3,221</p>
<button id="order" onclick="fetch('ordered');
  document.getElementById('state').textContent = 'Thank you for your Order. Your Order No. is 4711.';
  this.remove();">Place order</button>
<div id="gone" hidden style="position:fixed;inset:0;z-index:2022;background:rgba(0,0,0,.5)">
 <div style="background:#fff;width:400px;margin:150px auto;padding:20px">
 <p>Your session has expired. Please log in again!</p>
 <button onclick="document.getElementById('form').hidden = false;
   setTimeout(() => { document.getElementById('gone').hidden = true; }, 1500);">Re-login</button>
 <form id="form" hidden onsubmit="return false"><input type="email" aria-label="Email">
 <input type="password" aria-label="Password"></form></div></div>
<script>setTimeout(() => { document.getElementById('gone').hidden = false; }, 5000);</script>
</body></html>"""

REQUESTED: list[str] = []


class _Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - the standard library's name
        REQUESTED.append(self.path)
        super().do_GET()

    def log_message(self, *args) -> None:  # noqa: ARG002 - quiet
        pass


class SignsInAgain(Person):
    """Reads the first final screen slowly (the session ends meanwhile), signs
    in when asked, and says Do it."""

    def __init__(self) -> None:
        super().__init__()
        self.finals = 0

    async def receive(self, message_type, step_index=None, on_other=None):
        if isinstance(message_type, tuple) and "handover.done" in message_type:
            await asyncio.sleep(2)  # the page's own sign-in finishes meanwhile
            return {"type": "handover.done", "payload": {"action": "done"}}
        shown = self.of("step.presented")
        if shown and shown[-1].get("final"):
            self.finals += 1
            if self.finals == 1:
                await asyncio.sleep(6)
        return await super().receive(message_type, step_index, on_other)


def test_a_session_ended_before_the_press_is_signed_in_again_and_asked_again(
        tmp_path_factory) -> None:
    folder = tmp_path_factory.mktemp("ended")
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    server = socketserver.TCPServer(("127.0.0.1", 0),
                                    functools.partial(_Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    REQUESTED.clear()
    person = SignsInAgain()
    done = Action(action="answer", element_id=0, value="Your Order No. is 4711",
                  reasoning="Your order is placed: Your Order No. is 4711.")
    go(f"http://127.0.0.1:{server.server_address[1]}/index.html",
       Model([("click", "Place order", None), ("click", "Place order", None), done, done]),
       person, goal="Order Atomic Habits")
    server.shutdown()
    handovers = person.of("handover")
    assert any(h.get("sentence") == voice.HELP_SIGN_IN_AGAIN for h in handovers), handovers
    assert sum(1 for s in person.of("step.presented") if s.get("final")) >= 2
    assert sum(1 for path in REQUESTED if path.startswith("/ordered")) == 1
