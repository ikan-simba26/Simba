"""A page that is a dead end is left by going back (2026-11-19).

Found live on PakWheels: the model pressed "Find More", which opened a launch
countdown with a reminder box and no way back to the ads. It said so, asked
"should I go back?" about element 0 four times (there is no element 0), and
the run stopped. FCCU the same night: a page read blank, then "element 1".

When the model cannot name anything on a page it was taken to, the planner
now goes back one page itself, as a checklist line, at most twice a run. It is
not something the model chooses: what it may answer is unchanged.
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
from backend.orchestrator.llm_loop import MOST_BACKS, OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.test_open_goal import Scripted, answer
from backend.orchestrator.test_verification import FakeConnection

HOME = """<!doctype html><html><head><title>Cars</title></head><body>
<h1>Used cars</h1><p>Suzuki Alto 2019, Rs 2,150,000</p>
<a href="countdown.html">Find More</a></body></html>"""

COUNTDOWN = """<!doctype html><html><head><title>Coming soon</title></head><body>
<h1>Launching in 3 days</h1><label>Email <input name=email></label></body></html>"""


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("cars")
    (folder / "index.html").write_text(HOME, encoding="utf-8")
    (folder / "countdown.html").write_text(COUNTDOWN, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/index.html"
    server.shutdown()


def nowhere(reason: str = "This page is a countdown, should I go back?") -> Action:
    return Action(action="ask", element_id=0, value=None, reasoning=reason)


class Lost(Scripted):
    """Presses Find More on the first page; on the countdown, names nothing
    that is there; back home, reads the price."""

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.pages.append(page)
        self.feedback.append(feedback)
        self.histories = getattr(self, "histories", []) + [list(history or [])]
        if "Launching in 3 days" in page:
            return nowhere()
        if "Rs 2,150,000" in page and len(self.pages) > 1 and any(
                "Launching" in p for p in self.pages):
            return answer("Rs 2,150,000")
        line = next(l for l in page.splitlines() if "'Find More'" in l)
        return Action(action="click", element_id=int(line.split(".")[0]), value=None,
                      reasoning="See more cars.")


def run(site: str, provider) -> tuple[FakeConnection, str]:
    connection = FakeConnection()
    task = Task(goal="Find a used Suzuki Alto", estimated_steps=3, success=None, about=About())

    async def go() -> str:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run = _Run(page, connection, None, None)
                run.teach_site = site
                await run.open(task.goal, task.estimated_steps, site)
                await carry_out(run, OpenGoalPlanner(provider, task), task)
                return page.url
            finally:
                await browser.close()

    return connection, asyncio.run(go())


def test_a_dead_end_is_left_by_going_back_and_the_task_goes_on(site):
    provider = Lost([])
    connection, _ = run(site, provider)
    lines = [s["instruction"] for s in connection.of("step.presented")]
    assert voice.GOING_BACK in lines, lines
    done = connection.payload_of("task.completed")
    assert done["findings"][0]["value"] == "Rs 2,150,000"
    # The model is told it went back.
    assert any(voice.GOING_BACK in " ".join(h) for h in provider.histories)


def test_going_back_is_bounded(site):
    class AlwaysLost(Scripted):
        async def decide(self, system_prompt, page, goal, feedback=None, history=None):
            self.pages.append(page)
            if "Launching in 3 days" in page:
                return nowhere()
            line = next(l for l in page.splitlines() if "'Find More'" in l)
            return Action(action="click", element_id=int(line.split(".")[0]), value=None,
                          reasoning="See more cars.")

    connection, _ = run(site, AlwaysLost([]))
    went_back = sum(1 for name, p in connection.sent
                    if voice.GOING_BACK in str(p))
    assert 1 <= went_back <= MOST_BACKS
    assert connection.of("task.completed") == []


def test_the_first_page_is_never_gone_back_from(site):
    class LostAtOnce(Scripted):
        async def decide(self, system_prompt, page, goal, feedback=None, history=None):
            self.pages.append(page)
            return nowhere("Nothing here helps.")

    connection, url = run(site, LostAtOnce([]))
    assert voice.GOING_BACK not in str(connection.sent)
    assert url.endswith("index.html")
