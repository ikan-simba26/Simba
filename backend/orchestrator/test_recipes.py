"""Recipes: a run that worked is done again with no model call where the page
is the same (2026-11-18, "learn from success").

Through the real loop, a real browser and a shop served from this machine,
with only the model scripted:

  * a run that ends with its answer keeps the moves the model chose;
  * the same goal on the same website then takes those moves from the recipe:
    the model is asked only for the answer, which is always read afresh;
  * a page that is no longer the same hands the rest of the run to the model,
    and the run that then works replaces the recipe;
  * nothing the person typed, and no password, is ever kept in a recipe;
  * a recipe's press that orders still gets its final screen and "Do it".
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
from backend.orchestrator.llm_loop import OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.recipes import RecipeStep, RecipeStore, goal_key
from backend.orchestrator.test_live_doing import Person, element_id
from backend.orchestrator.vault import VaultUnavailable, encrypt

try:
    encrypt(b"x")
    HAS_VAULT = True
except VaultUnavailable:
    HAS_VAULT = False
pytestmark = pytest.mark.skipif(not HAS_VAULT, reason="DPAPI is Windows only")

SHOP = """<!doctype html><html><head><title>Book shop</title></head><body>
<h1>Book shop</h1>
<label for="q">Search books</label>
<input id="q" name="q" type="search" onkeydown="if (event.key === 'Enter') {
  document.getElementById('results').hidden = false; }">
<div id="results" hidden>
  <h2>Results</h2>
  <a href="#" onclick="document.body.innerHTML =
    '<h1>{TITLE}</h1><p>Price: Rs 1450</p><label for=nm>Full name</label> <input id=nm name=nm>' +
    '<button onclick=&quot;document.body.innerHTML = \\'<h2>Thank you for your order</h2><p>Your order no. is 77</p>\\'&quot;>Place order</button>';
    return false;">{TITLE}</a>
</div>
</body></html>"""

FIND = "Find the price of The Alchemist"
NAME = "Zainab Testwala"


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("recipes")
    (folder / "shop.html").write_text(SHOP.replace("{TITLE}", "The Alchemist"), encoding="utf-8")
    (folder / "moved.html").write_text(SHOP.replace("{TITLE}", "The Alchemist (new edition)"),
                                       encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


class Reader:
    """Searches, opens the book, reads its price; counts its calls."""

    label = "Gemini"

    def __init__(self, order: bool = False) -> None:
        self.calls = 0
        self.order = order
        self.sent: list[str] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.calls += 1
        self.sent.append(page)
        if "Your order no. is 77" in page:
            return Action(action="answer", element_id=0, value="Your order no. is 77",
                          reasoning="Done.")
        if "Price: Rs 1450" in page:
            if self.order:
                if "Full name" in page and not any("name" in h.lower() for h in history or []):
                    return Action(action="type", element_id=element_id(page, "Full name"),
                                  value=None, reasoning="The person's name.")
                return Action(action="click", element_id=element_id(page, "Place order"),
                              reasoning="Order it.")
            return Action(action="answer", element_id=0, value="Price: Rs 1450",
                          reasoning="The price.")
        if "Results" in page:
            return Action(action="click", element_id=element_id(page, "link 'The Alchemist"),
                          reasoning="The book.")
        return Action(action="type", element_id=element_id(page, "Search books"),
                      value="The Alchemist", reasoning="Search for it.")


class Namer(Person):
    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        if step.get("fields"):
            response["payload"]["input_values"] = {f["id"]: NAME for f in step["fields"]}
        return response


def run(url, provider, connection, goal, store):
    task = Task(goal=goal, estimated_steps=8, success=None, about=About())
    planners: list[OpenGoalPlanner] = []

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run_ = _Run(page, connection, None, None)
                await run_.open(task.goal, task.estimated_steps, url)
                planner = OpenGoalPlanner(provider, task, ask_answer=False, recipes=store)
                planners.append(planner)
                await carry_out(run_, planner, task)
            finally:
                await browser.close()
    asyncio.run(go())
    return planners[0]


def test_a_run_that_worked_is_done_again_with_only_the_answer_asked(site, tmp_path):
    store = RecipeStore(tmp_path / "recipes.json")
    first, person = Reader(), Person()
    run(f"{site}/shop.html", first, person, FIND, store)
    assert [person.payload_of("task.completed")["findings"][0][k] for k in ("label", "value")] == ["Price", "Rs 1450"]
    kept = store.find(FIND, f"{site}/shop.html")
    assert [s.kind for s in kept] == ["type", "click"]
    assert kept[0].value == "The Alchemist"      # the goal's own words, kept

    second, again = Reader(), Person()
    planner = run(f"{site}/shop.html", second, again, FIND, store)
    assert [again.payload_of("task.completed")["findings"][0][k] for k in ("label", "value")] == ["Price", "Rs 1450"]
    assert planner.recipe_steps == 2
    assert second.calls == 1                   # the answer, read afresh
    assert first.calls == 3
    worked = [s.get("worked_out_by") for s in again.of("step.presented")]
    assert voice.FROM_RECIPE in worked or again.payload_of("task.completed")["replayed"]


def test_a_page_that_moved_on_hands_the_rest_to_the_model_and_the_recipe_is_mended(
        site, tmp_path):
    store = RecipeStore(tmp_path / "recipes.json")
    # A recipe from a page whose result was called something else.
    store.save(FIND, f"{site}/moved.html", [
        RecipeStep("type", "searchbox", "Search books", "The Alchemist"),
        RecipeStep("click", "link", "The Alchemist (old edition)")])
    model, person = Reader(), Person()
    planner = run(f"{site}/moved.html", model, person, FIND, store)
    assert [person.payload_of("task.completed")["findings"][0][k] for k in ("label", "value")] == ["Price", "Rs 1450"]
    assert planner.recipe_steps == 1           # the search; then the model
    assert model.calls == 2
    # Until 2026-11-24 the recipe was "mended" with the press on "The Alchemist
    # (new edition)". That is a variant of the goal's item (R7): it is not
    # learned, and the old recipe is gone. The next run asks the model.
    assert store.find(FIND, f"{site}/moved.html") == []


def test_a_recipe_whose_link_moved_is_mended_with_the_same_item(site, tmp_path):
    # Restored coverage (2026-11-25, the review of the tests changed on
    # 2026-11-24): the test above now covers a *variant*, which is never
    # learned; mending itself — the same item under a link that changed — must
    # still work.
    store = RecipeStore(tmp_path / "recipes.json")
    store.save(FIND, f"{site}/shop.html", [
        RecipeStep("type", "searchbox", "Search books", "The Alchemist"),
        RecipeStep("click", "link", "Old link to the book")])
    model, person = Reader(), Person()
    planner = run(f"{site}/shop.html", model, person, FIND, store)
    assert [person.payload_of("task.completed")["findings"][0][k]
            for k in ("label", "value")] == ["Price", "Rs 1450"]
    assert planner.recipe_steps == 1           # the search; then the model
    mended = store.find(FIND, f"{site}/shop.html")
    assert [s.label for s in mended][-1] == "The Alchemist", mended


def test_nothing_the_person_typed_is_kept_and_an_order_still_waits_for_do_it(site, tmp_path):
    store = RecipeStore(tmp_path / "recipes.json")
    goal = "Order The Alchemist for me"
    run(f"{site}/shop.html", Reader(order=True), Namer(), goal, store)
    kept = store.find(goal, f"{site}/shop.html")
    assert kept and all(NAME not in (s.value or "") for s in kept)
    assert NAME not in (tmp_path / "recipes.json").read_text(encoding="utf-8")
    assert any(s.label == "Place order" for s in kept)
    # Done again from the recipe: the order press still has its final screen,
    # and "Don't do it" stops it with nothing changed.
    again = Namer(final=voice.DECLINE_ID)
    planner = run(f"{site}/shop.html", Reader(order=True), again, goal, store)
    finals = [s for s in again.of("step.presented") if s.get("final")]
    assert finals and "Place order" in finals[0]["instruction"]
    assert again.payload_of("task.failed")["reason"] == voice.NOTHING_CHANGED
    assert planner.recipe_steps >= 2


def test_the_same_goal_however_written():
    assert goal_key("Find the price of The Alchemist!") == goal_key("find the price of the alchemist")


def test_a_recipe_can_be_forgotten_and_only_that_one(tmp_path):
    # 2026-11-20, live Readings: a recipe whose first move no longer worked was
    # replayed at the start of every run; now a failing recipe is forgotten.
    from backend.orchestrator.recipes import RecipeStep, RecipeStore
    store = RecipeStore(tmp_path / "recipes.json")
    step = RecipeStep(kind="click", role="link", label="Books", value=None)
    assert store.save("Find the price of X", "https://shop.test/", [step])
    assert store.save("Find the price of Y", "https://shop.test/", [step])
    assert store.forget("find the price of x!", "https://shop.test/a")
    assert store.find("Find the price of X", "https://shop.test/") == []
    assert store.find("Find the price of Y", "https://shop.test/") == [step]
    assert not store.forget("Find the price of X", "https://shop.test/")


# --- R7: a wrong entity is never learned or replayed (2026-11-24) ----------------
#
# Live, 2026-11-21: a run priced "The Alchemist (Translation)" for "The
# Alchemist"; its recipe was kept, and the next run replayed the press and
# priced the Translation again. Now a press on a variant of the goal's item
# (named with the goal's words and more: an edition, a translation, words in
# brackets the goal does not say) is never kept in a recipe nor taken from
# one; a recipe kept before it carried its provenance is not replayed.

from backend.orchestrator import recipes as recipelib  # noqa: E402

GOAL_R7 = "Find the price of the book The Alchemist"


def test_a_variant_of_the_goal_s_item_is_known() -> None:
    assert recipelib.entity_mismatch("The Alchemist (Translation)", GOAL_R7)
    assert recipelib.entity_mismatch("The Alchemist - Special Edition", GOAL_R7)
    assert recipelib.entity_mismatch(
        "The Alchemist (Translation)", "Find the price of The Alchemist by Paulo Coelho")
    assert not recipelib.entity_mismatch("The Alchemist", GOAL_R7)
    assert not recipelib.entity_mismatch("Books", GOAL_R7)
    assert not recipelib.entity_mismatch("Advanced Search", GOAL_R7)
    # Navigation that shares a word with the goal is not a variant of it.
    fccu = "When is the deadline for December Bachelor's admissions at FCCU?"
    assert not recipelib.entity_mismatch("Bachelor's Programs", fccu)
    assert not recipelib.entity_mismatch("Admissions", fccu)


def test_a_recipe_kept_before_provenance_is_not_replayed(tmp_path) -> None:
    import json
    from backend.orchestrator.vault import encrypt as seal
    path = tmp_path / "recipes.json"
    old = {f"shop.test|{goal_key(GOAL_R7)}": [
        {"kind": "click", "role": "link", "label": "The Alchemist (Translation)", "value": None}]}
    path.write_text(json.dumps({"recipes": seal(json.dumps(old).encode()).hex()}),
                    encoding="utf-8")
    assert RecipeStore(path).find(GOAL_R7, "https://shop.test/") == []


def test_a_recipe_keeps_its_provenance_and_its_start(tmp_path) -> None:
    store = RecipeStore(tmp_path / "recipes.json")
    steps = [RecipeStep("click", "link", "The Alchemist")]
    assert store.save(GOAL_R7, "https://shop.test/search", steps, entity="The Alchemist")
    kept = store.recipe(GOAL_R7, "https://shop.test/search")
    assert kept is not None and kept.entity == "The Alchemist" and kept.saved
    assert kept.start == "/search"
    # Started somewhere else on the website: not the same precondition.
    assert store.find(GOAL_R7, "https://shop.test/other") == []


def test_a_run_that_opened_a_variant_keeps_no_recipe(site, tmp_path):
    store = RecipeStore(tmp_path / "recipes.json")

    class Wrong(Reader):
        async def decide(self, system_prompt, page, goal, feedback=None, history=None):
            if "Results" in page and "Price" not in page:
                self.calls += 1
                return Action(action="click",
                              element_id=element_id(page, "link 'The Alchemist"),
                              reasoning="The book.")
            return await super().decide(system_prompt, page, goal, feedback, history)

    run(f"{site}/moved.html", Wrong(), Person(), FIND, store)
    assert store.find(FIND, f"{site}/moved.html") == []


def test_a_variant_in_a_recipe_is_not_replayed_and_the_model_decides(site, tmp_path):
    store = RecipeStore(tmp_path / "recipes.json")
    # As a buggy run before the fix would have kept it, in today's format.
    store.save(FIND, f"{site}/moved.html", [
        RecipeStep("type", "searchbox", "Search books", "The Alchemist"),
        RecipeStep("click", "link", "The Alchemist (new edition)")])
    model, person = Reader(), Person()
    planner = run(f"{site}/moved.html", model, person, FIND, store)
    assert planner.recipe_steps == 1           # the search only
    assert model.calls >= 2                    # the press was the model's, checked as its own
