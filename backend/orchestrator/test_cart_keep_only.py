"""A cart holding more than the goal asked for (2026-11-28, live Readings).
Written before the code.

The second run found the book from the first still in the cart. The warning
offered only "Carry on with all of them" or Stop; Raham pressed carry on, and
the checkout held two books. Now it also offers to keep only the one chosen:
SIMBA then removes the others (each removal still behind its final screen, a
change to the cart) and does not check out until the cart holds only that one."""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator import voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import CART_ONLY_ID, OpenGoalPlanner
from backend.orchestrator.loop import Task
from backend.orchestrator.plan import About
from backend.perception.serializer import Element

CART = """<h1>Your cart</h1><ul>
<li class=cart-item>The alchemist (Translation) [Paperback - 2002] Rs.1384 <button>Remove</button></li>
<li class=cart-item>The alchemist [Paperback - 2011] Rs.1721 <button>Remove</button></li>
</ul><button id=checkout>Checkout</button>"""


def button(id: int, label: str) -> Element:
    return Element(id=id, role="button", label=label, type="click", tag="button",
                   input_type=None)


ELEMENTS = [button(1, "Remove"), button(2, "Remove"), button(3, "Checkout")]


class PressesCheckout:
    label = "test"

    def __init__(self) -> None:
        self.told: list[str | None] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.told.append(feedback)
        return Action(action="click", element_id=3, reasoning="Check out.")


def run(body, steps):
    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page()
            await page.set_content(body)
            model = PressesCheckout()
            planner = OpenGoalPlanner(model, Task(goal="Order The Alchemist", estimated_steps=5,
                                                  success=None, about=About()),
                                      ask_answer=False)
            planner.page = planner_page = page
            planner.item_name = "The alchemist [Paperback - 2011]"
            out = await steps(planner, planner_page)
            await browser.close()
            return out, model
    return asyncio.run(go())


def test_the_warning_offers_to_keep_only_the_one_chosen():
    async def steps(planner, page):
        return await planner.next_move(ELEMENTS, [], None)

    move, _ = run(CART, steps)
    assert move.question and move.instruction == voice.cart_has(2)
    labels = [a.label for a in move.actions]
    assert labels[0] == voice.cart_keep_only("The alchemist [Paperback - 2011]")
    assert voice.CART_GO_ON in labels


def test_keep_only_tells_the_model_to_remove_the_rest_and_holds_checkout():
    async def steps(planner, page):
        asked = await planner.next_move(ELEMENTS, [], None)
        planner.answered(CART_ONLY_ID, {})
        # Still two in the cart: checking out is not let through.
        return await planner.next_move(ELEMENTS, [], None)

    move, model = run(CART, steps)
    told = [t for t in model.told if t]
    assert any("only" in t and "The alchemist [Paperback - 2011]" in t and "Remove" in t
               for t in told)
    # Checkout was not pressed with two in the cart.
    assert not (move and not move.question and move.operations
                and move.operations[0].element_id == 3)


def test_with_one_left_checkout_goes_ahead():
    one = CART.replace("<li class=cart-item>The alchemist (Translation) [Paperback - 2002] "
                       "Rs.1384 <button>Remove</button></li>", "")

    async def steps(planner, page):
        await planner.next_move(ELEMENTS, [], None)       # asked (two)
        planner.answered(CART_ONLY_ID, {})
        await page.set_content(one)                        # one removed
        return await planner.next_move(ELEMENTS[1:], [], None)

    move, _ = run(CART, steps)
    assert not move.question and move.operations[0].element_id == 3


def test_a_cart_found_too_full_at_the_final_check_is_put_to_the_person():
    """Live Readings, run 4: the checkout opened in a pop-up the cart warning
    does not read, and the final check found 2 books where 1 was asked."""
    async def steps(planner, page):
        assert planner.put_right({"quantity"})
        return await planner.next_move(ELEMENTS, [], None)

    move, _ = run(CART, steps)
    assert move.question
    assert move.actions[0].id == CART_ONLY_ID
