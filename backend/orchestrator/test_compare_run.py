"""A comparison settled by code on a results page (2026-11-27), through the real
loop, a real browser and a page served from this machine. The model is scripted
to choose the battery, as it did on OLX on 26 Nov; it is never asked."""

import asyncio
import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.task_spec import TaskSpec
from backend.orchestrator.llm import Action
from backend.orchestrator.test_open_goal import Scripted, answer
from backend.orchestrator.test_verification import FakeConnection

CARD = ('<div class="tile"><a href="/item/{n}"><h3>{name}</h3></a><img alt="" width="80" '
        'height="80" src="data:image/gif;base64,R0lGODlhAQABAAAAACw="><span class="price">{price}'
        '</span><button>View</button></div>')
LISTED = [("HP EliteBook 840 G5 used laptop", "Rs 65,000"),
          ("Dell used laptop battery 4 cell", "Rs 3,500"),
          ("Lenovo ThinkPad T480 used laptop", "Rs 58,000"),
          ("MacBook Air 2017 used laptop", "Rs 95,000")]
RESULTS = ("<!doctype html><html><head><title>Results</title></head><body><h1>used laptop</h1>"
           "<div class=\"grid\">" + "".join(CARD.format(n=i, name=n, price=p)
                                            for i, (n, p) in enumerate(LISTED)) + "</div></body></html>")
GOAL = "Compare used laptops under 80,000 in Lahore and tell me the cheapest"


@pytest.fixture(scope="module")
def shop(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("shop")
    (folder / "search.html").write_text(RESULTS, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/search.html?q=used+laptop"
    server.shutdown()


def compare_spec() -> TaskSpec:
    return TaskSpec.model_validate(dict(
        mode="compare", outcome="Compare used laptops and order nothing.", domain="shopping",
        builtin="none", changes_allowed=False, forbidden=["order", "pay", "add_to_cart"],
        item="used laptop", constraints=[], report=["price"], compare_by="lowest price",
        decisions=[], done_when="the cheapest is named", needs_website=False, question=None))


def test_the_cheapest_within_the_limit_is_chosen_by_code_not_the_battery(shop) -> None:
    provider = Scripted([answer("Dell used laptop battery 4 cell | Rs 3,500")])
    connection = FakeConnection()
    task = Task(goal=GOAL, estimated_steps=3, success=None, about=About(), spec=compare_spec())

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run = _Run(page, connection, None, None)
                await run.open(task.goal, task.estimated_steps, shop)
                await carry_out(run, OpenGoalPlanner(provider, task), task)
            finally:
                await browser.close()
    asyncio.run(go())

    assert provider.feedback == []  # the model was never asked
    done = connection.payload_of("task.completed")
    assert done["explanation"].startswith(
        "The cheapest I found is Lenovo ThinkPad T480 used laptop, at Rs 58,000")
    rows = done["findings"][0]["rows"]
    assert [row[0] for row in rows] == ["Lenovo ThinkPad T480 used laptop",
                                        "HP EliteBook 840 G5 used laptop",
                                        "MacBook Air 2017 used laptop"]


# --- a pop-up in the way, closed by code (2026-11-27) ------------------------

FEES = """<!doctype html><html><head><title>Fees</title></head><body>
<h1>Passport fees</h1><table><thead><tr><th>Category</th><th>Urgent Fee</th></tr></thead>
<tbody><tr><td>36 Pages</td><td>Rs.15,000/-</td></tr><tr><td>72 Pages</td><td>Rs.27,000/-</td></tr></tbody></table>
<div id="ad" style="position:fixed;inset:0;z-index:1000;background:#fff">
<p>Apply for your passport online now!</p>
<button onclick="document.getElementById('ad').remove()">Close</button></div>
</body></html>"""


def test_a_pop_up_in_the_way_of_a_look_up_is_closed_without_the_model(shop) -> None:
    folder_url = shop.split("/search.html")[0]
    provider = Scripted([answer("Rs.15,000/- | Rs.27,000/-")])
    connection = FakeConnection()
    task = Task(goal="How much is the urgent passport fee?", estimated_steps=3, success=None,
                about=About())

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await page.route("**/fees.html", lambda route: route.fulfill(
                    status=200, content_type="text/html", body=FEES))
                run = _Run(page, connection, None, None)
                await run.open(task.goal, task.estimated_steps, f"{folder_url}/fees.html")
                await carry_out(run, OpenGoalPlanner(provider, task), task)
                assert await page.locator("#ad").count() == 0
            finally:
                await browser.close()
    asyncio.run(go())

    assert len(provider.pages) == 1  # one model call, for the answer; none for the pop-up
    done = connection.payload_of("task.completed")
    assert [f["label"] for f in done["findings"]] == ["Category", "Urgent Fee"]


# --- a search the box would not take, sent by the form's address (2026-11-27) --

SEARCH_HOME = """<!doctype html><html><head><title>Encyclopedia</title></head><body>
<h1>The encyclopedia</h1>
<form action="/results.html" method="get"><input type="hidden" name="title" value="Special:Search">
<input type="search" name="search" aria-label="Search" readonly><button>Search</button></form>
</body></html>"""
SEARCH_RESULTS = """<!doctype html><html><head><title>Lahore</title></head><body>
<h1>Lahore</h1><table><tr><th>Population (2023)</th><td>13,004,135</td></tr></table>
</body></html>"""


class TypesThenAnswers(Scripted):
    """Types into the search box the page lists, then answers from what it sees."""

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        await super().decide(system_prompt, page, goal, feedback, history)
        if "13,004,135" in page:
            return answer("13,004,135")
        box = next(line for line in page.splitlines() if "Search" in line and "searchbox" in line)
        return Action(action="type", element_id=int(box.split(".")[0].strip("[] ")),
                      value="Lahore", reasoning="I'll search for Lahore.")


def test_a_search_the_box_will_not_take_is_sent_by_the_form_s_address(shop) -> None:
    base = shop.split("/search.html")[0]
    provider = TypesThenAnswers([answer("unused")] * 6)
    connection = FakeConnection()
    task = Task(goal="What is the population of Lahore?", estimated_steps=4, success=None,
                about=About())
    asked: list[str] = []

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                await page.route("**/home.html", lambda route: route.fulfill(
                    status=200, content_type="text/html", body=SEARCH_HOME))

                async def results(route):
                    asked.append(route.request.url)
                    await route.fulfill(status=200, content_type="text/html", body=SEARCH_RESULTS)
                await page.route("**/results.html*", results)
                run = _Run(page, connection, None, None)
                await run.open(task.goal, task.estimated_steps, f"{base}/home.html")
                await carry_out(run, OpenGoalPlanner(provider, task), task)
            finally:
                await browser.close()
    asyncio.run(go())

    assert asked and asked[0].endswith("/results.html?title=Special%3ASearch&search=Lahore")
    done = connection.payload_of("task.completed")
    assert "13,004,135" in str(done["findings"])
