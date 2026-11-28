"""A box that is a searchable list is clicked and typed into, so its list opens
(2026-11-28, live Readings: "Select State" and "Select City" took the text and
chose nothing, and the website refused the address: "Province field is
required. City field is required.")."""

import asyncio

from playwright.async_api import async_playwright

from backend.orchestrator.loop import act
from backend.orchestrator.plan import Operation, Target
from backend.perception.serializer import Element

# Like Readings' widget: the list opens on a click, filters on keystrokes.
PAGE = """<!doctype html><html><body>
<div class="stdropdown-container"><div class="stdropdown-input stsearch-box">
<input class="border-0" placeholder="Select City" autocomplete="new-password"></div>
<div id="menu" hidden></div></div>
<input placeholder="Zip Code">
<script>
const box = document.querySelector('input[placeholder="Select City"]');
const menu = document.getElementById('menu');
const cities = ['Lahore', 'Larkana', 'Karachi'];
box.addEventListener('click', () => { menu.hidden = false; draw(); });
box.addEventListener('keyup', draw);
function draw() {
  menu.innerHTML = cities.filter(c => c.toLowerCase().startsWith(box.value.toLowerCase()))
    .map(c => `<div class="stdropdown-item" style="cursor:pointer">${c}</div>`).join('');
}
</script></body></html>"""


def fill(placeholder: str, value: str):
    async def run():
        async with async_playwright() as p:
            chromium = await p.chromium.launch()
            page = await chromium.new_page()
            await page.set_content(PAGE)
            element = Element(id=1, role="textbox", label=placeholder, type="type",
                              tag="input", input_type="text")
            operation = Operation(kind="fill", target=Target(role="textbox", label=placeholder),
                                  element_id=1, value=value)
            await act(page, [element], 1, operation, value, 0)
            shown = await page.evaluate(
                "() => [...document.querySelectorAll('.stdropdown-item')].map(e => e.textContent)")
            open_ = await page.evaluate("() => !document.getElementById('menu').hidden")
            await chromium.close()
            return open_, shown
    return asyncio.run(run())


def test_a_select_box_is_clicked_and_typed_so_its_list_opens():
    open_, shown = fill("Select City", "Lah")
    assert open_ and shown == ["Lahore"]


def test_a_plain_box_is_filled_as_before():
    open_, _ = fill("Zip Code", "54000")
    assert not open_
