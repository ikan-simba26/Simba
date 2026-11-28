"""The planner sees the page (2026-11-28). Written with the code.

The planner read pages as a list and a few thousand characters, and missed
what a person sees at once: Readings' payment rows without names, a warning
that flashed in a corner, a pop-up over the checkout. It is now shown a
picture, each element numbered on it, with nothing private in it; its
questions name their options by id; and the way to pay is asked, behind the
page's "Change" when that is where the ways are."""

import asyncio
import json

from playwright.async_api import async_playwright

from backend.orchestrator import browser, llm, voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import OPTION_ID_PREFIX, OpenGoalPlanner
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element

CHECKOUT = """<html><body>
<p id="who">Deliver to Ayesha Khan, House 12, Gulberg</p>
<input id="phone" value="03001234567">
<button id="go">Place Order</button>
</body></html>"""

CARD = """<html><body><input autocomplete="cc-number"><button>Pay</button></body></html>"""


def shoot(html: str, secrets: list[str]):
    async def run():
        async with async_playwright() as p:
            chromium = await p.chromium.launch()
            page = await chromium.new_page(viewport=browser.VIEWPORT)
            await page.set_content(html)
            box = await page.locator("#go").bounding_box() if "go" in html else None
            marks = [[7, box["x"], box["y"], box["width"], box["height"]]] if box else []
            shot = await browser.picture_for_model(page, marks, secrets)
            left = await page.evaluate("() => document.querySelectorAll('[data-simba-mask]').length")
            await chromium.close()
            return shot, left
    return asyncio.run(run())


def test_a_checkout_is_photographed_and_left_as_it_was():
    shot, left = shoot(CHECKOUT, ["Ayesha Khan", "House 12, Gulberg"])
    assert shot is not None and shot[:2] == b"\xff\xd8"  # a JPEG
    assert left == 0


def test_a_page_with_a_card_box_gets_no_picture():
    shot, _ = shoot(CARD, [])
    assert shot is None


def test_the_painting_covers_details_and_filled_boxes():
    """What `MARK_JS` paints: the person's words where the page writes them,
    the filled phone box, and a tag with the element's number."""
    async def run():
        async with async_playwright() as p:
            chromium = await p.chromium.launch()
            page = await chromium.new_page(viewport=browser.VIEWPORT)
            await page.set_content(CHECKOUT)
            await page.evaluate(browser.MARK_JS, [[[7, 10, 100, 80, 20]],
                                                  ["Ayesha Khan"], "#555555"])
            boxes = await page.evaluate("""() => [...document.querySelectorAll('[data-simba-mask]')]
                .map(b => [b.textContent, b.style.background])""")
            await chromium.close()
            return boxes
    boxes = asyncio.run(run())
    painted = [b for b in boxes if b[1]]
    assert any(text == "7" for text, _ in boxes)              # the tag
    assert len([b for b in painted if "85, 85, 85" in b[1] or "#555555" in b[1]]) >= 2


class FakeCompletions:
    def __init__(self) -> None:
        self.sent: list = []

    async def create(self, **kwargs):
        self.sent.append(kwargs["messages"])
        content = json.dumps({"action": "click", "element_id": 7, "value": None,
                              "reasoning": "Go on.", "notes": None, "options": None})

        class Message:
            pass
        message = Message()
        message.content = content

        class Choice:
            pass
        choice = Choice()
        choice.message = message

        class Completion:
            choices = [choice]
            usage = None
        return Completion()


def provider(base_url: str, model: str, tmp_path):
    made = llm.OpenAICompatibleProvider(api_key="test", base_url=base_url, model=model,
                                        transcript=llm.Transcript(tmp_path / "t.jsonl"))
    fake = FakeCompletions()
    made._client.chat.completions = fake  # type: ignore[assignment]
    return made, fake


def test_openrouter_claude_gets_the_picture_and_the_log_does_not(tmp_path):
    made, fake = provider("https://openrouter.ai/api/v1", "anthropic/claude-sonnet-5.5", tmp_path)
    token = llm.PICTURE.set(b"\xff\xd8picture")
    try:
        asyncio.run(made.decide("system", "7. button 'Place Order'", "Order a book"))
    finally:
        llm.PICTURE.reset(token)
    user = fake.sent[0][1]["content"]
    assert isinstance(user, list) and user[1]["type"] == "image_url"
    assert "A picture of the page" in user[0]["text"]
    log = (tmp_path / "t.jsonl").read_text(encoding="utf-8")
    assert "base64" not in log and '"picture_bytes": 9' in log


def test_a_free_fallback_gets_text_alone(tmp_path):
    made, fake = provider("https://api.groq.com/openai/v1", "llama-3.3-70b", tmp_path)
    token = llm.PICTURE.set(b"\xff\xd8picture")
    try:
        asyncio.run(made.decide("system", "7. button 'Place Order'", "Order a book"))
    finally:
        llm.PICTURE.reset(token)
    assert isinstance(fake.sent[0][1]["content"], str)


# --- questions that name their options ------------------------------------------

def element(id: int, label: str, role: str = "button") -> Element:
    return Element(id=id, role=role, label=label, type="click", tag="button",
                   input_type=None)


class Says:
    label = "test"

    def __init__(self, *actions: Action) -> None:
        self.actions = list(actions)

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        return self.actions.pop(0) if len(self.actions) > 1 else self.actions[0]


def planner(model, goal: str = "Order The Alchemist") -> OpenGoalPlanner:
    task = Task(goal=goal, estimated_steps=5, success=None, about=About())
    return OpenGoalPlanner(model, task, ask_answer=False)


def test_options_the_model_names_are_the_persons_buttons():
    """Not matched by words: the question says "which one?" and nothing else."""
    page = [element(3, "The Alchemist (Translation) Rs.1046", "link"),
            element(4, "The Alchemist Rs.950", "link"), element(9, "Home", "link")]
    chooser = planner(Says(Action(action="ask", element_id=3, reasoning="Which one?",
                                  options=[3, 4])))
    move = asyncio.run(chooser.next_move(page, [], None))
    assert move.question
    assert [a.label for a in move.actions if a.id.startswith(OPTION_ID_PREFIX)] == [
        "The Alchemist (Translation) Rs.1046", "The Alchemist Rs.950"]


def test_ways_to_pay_named_as_options_ask_how_to_pay():
    page = [element(20, "Cash On Delivery", "radio"), element(21, "Credit or Debit Card"),
            element(22, "JazzCash", "radio"), element(30, "Place Order")]
    chooser = planner(Says(Action(action="ask", element_id=20,
                                  reasoning="How would you like to pay?", options=[20, 21, 22])))
    move = asyncio.run(chooser.next_move(page, [], None))
    assert move.question and move.instruction == voice.PAY_HOW
    assert len([a for a in move.actions if a.id.startswith(voice.PAY_ID_PREFIX)]) == 3


def test_an_order_pressed_with_one_way_in_sight_opens_change_first():
    """Live Readings, 28 Nov: Place Order with Cash On Delivery ticked, the
    other ways behind "Change", and the person never asked."""
    page = [element(20, "Cash On Delivery", "radio"), element(25, "Change", "link"),
            element(30, "Place Order")]
    chooser = planner(Says(Action(action="click", element_id=30, reasoning="Place it.")))
    move = asyncio.run(chooser.next_move(page, [], None))
    assert not move.question and move.operations[0].element_id == 25


# --- filled boxes and a name in two boxes (2026-11-28, live Readings) -------------

def test_a_filled_box_is_said_filled_and_its_value_is_not():
    from backend.orchestrator.llm_loop import render_page
    box = Element(id=57, role="textbox", label="Last Name", type="type", tag="input",
                  input_type="text", value="Khan")
    page = render_page([box, element(65, "Submit")])
    assert "57. textbox 'Last Name' [filled]" in page
    assert "Khan" not in page


def test_a_kept_full_name_is_split_for_first_and_last_name_boxes():
    from backend.orchestrator.profile import name_part
    assert name_part("First Name", None, "Ayesha Noor Khan") == ("Ayesha Noor", "your first name")
    assert name_part("Last Name", None, "Ayesha Noor Khan") == ("Khan", "your last name")
    assert name_part("Full name", None, "Ayesha Khan")[0] == "Ayesha Khan"


def test_what_the_person_chose_is_told_to_the_model_and_their_details_are_not():
    """Live Readings, 28 Nov: "The Alchemist Rs.1721" was chosen from the results,
    and the model asked the edition again on the book's page."""
    from shared.schema import Detail
    chooser = planner(Says(Action(action="click", element_id=29, reasoning="Add it.")))
    chooser.keep_private(["House 12, Gulberg"])
    chooser._new_facts += [Detail(label="Chosen", value="The Alchemist Rs.1721"),
                           Detail(label="Address", value="House 12, Gulberg")]
    note = chooser._chosen_note()
    assert "Chosen: The Alchemist Rs.1721" in note and "never ask" in note
    assert "Gulberg" not in note
