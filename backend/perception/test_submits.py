"""What a press would send (2026-11-24, the reliability sprint, Mission 2).

The safety gate read only a button's words. A button called "Next", "Continue",
or drawn only as an icon, that sends the page's checkout form, passed it as
"not a change". Perception now says, for each element, which form a press on
it would send and how: `Element.form` is "post" or "get" for an element that
submits a form when pressed, and None for anything else. Read from the page's
own markup (the form's `method`, a button's `type`, `formmethod` and `form`
attributes), never by pressing anything to see.
"""

from playwright.sync_api import Page

from backend.perception.serializer import index_forms, read


def node(name: str, backend: int, attrs: dict[str, str] | None = None,
         children: list | None = None) -> dict:
    flat: list[str] = []
    for key, value in (attrs or {}).items():
        flat += [key, value]
    return {"nodeName": name.upper(), "backendNodeId": backend, "attributes": flat,
            "children": children or []}


def test_a_button_in_a_post_form_submits_it_by_post() -> None:
    root = node("html", 1, children=[
        node("form", 2, {"method": "POST"}, [
            node("button", 3),                              # no type: submit
            node("button", 4, {"type": "button"}),          # does not submit
            node("input", 5, {"type": "submit"}),
            node("input", 6, {"type": "text"}),
            node("input", 7, {"type": "image"}),
        ])])
    forms = index_forms(root)
    assert forms[3] == "post"
    assert 4 not in forms
    assert forms[5] == "post"
    assert 6 not in forms
    assert forms[7] == "post"


def test_a_form_without_a_method_is_get_and_formmethod_overrides() -> None:
    root = node("body", 1, children=[
        node("form", 2, {}, [node("button", 3),
                             node("button", 4, {"formmethod": "post"})])])
    forms = index_forms(root)
    assert forms[3] == "get"
    assert forms[4] == "post"


def test_a_button_outside_its_form_is_tied_to_it_by_the_form_attribute() -> None:
    root = node("body", 1, children=[
        node("form", 2, {"id": "pay", "method": "post"}),
        node("div", 3, children=[node("button", 4, {"form": "pay"}),
                                 node("button", 5)])])
    forms = index_forms(root)
    assert forms[4] == "post"
    assert 5 not in forms   # a button in no form submits nothing


PAGE = """<!doctype html><title>Checkout</title>
<form method="post" action="/order">
  <label>Notes <input name="notes"></label>
  <button aria-label=""><svg width="16" height="16"><path d="M0 0h16v16z"/></svg></button>
  <button>Continue</button>
  <button type="button">Show details</button>
</form>
<form action="/search"><input name="q" aria-label="Search"><button>Go</button></form>
"""


def test_perception_reads_it_off_a_real_page(page: Page) -> None:
    # The session's one shared browser (`conftest.py`): a second Playwright,
    # or `asyncio.run`, inside the full run fails ("cannot be called from a
    # running event loop", the full regression of 2026-11-24).
    page.set_content(PAGE)
    elements = read(page).elements
    by_label = {e.label: e for e in elements if e.role == "button"}
    assert by_label["Continue"].form == "post"
    assert by_label["Show details"].form is None
    assert by_label["Go"].form == "get"
    unnamed = [e for e in elements if e.role == "button" and not e.label]
    assert unnamed and unnamed[0].form == "post"
