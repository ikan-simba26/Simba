"""The runtime loop: perceive, act, verify, retry.

    goal -> perceive -> decide action -> render step
         -> user confirms -> act -> verify -> loop

Verification is not optional (see CLAUDE.md). Every step snapshots the page
before and after, and a step only counts as done if the page actually changed
in the way the plan expected. On a mismatch the step is retried once with a
different strategy; if that also fails, control goes back to the user via
`help.requested`. Nothing here assumes a click worked.

The detail level adapts when the caller passes `rules`: a starting level
from the first page, a fold on one clear signal while a step waits, a return
after two calm steps, each sent as `load.updated`. The trained estimator judges
the page when there is a model, and the rules' signs when there is not; what
the person does is still read by the provisional rules
(`backend/estimator/rules.py`). A caller that passes none — most tests — never
sends `load.updated` at all.
"""

import asyncio
import base64
import json
import logging
import re
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Callable, Protocol
from urllib.parse import urljoin, urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Frame, Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from backend.estimator.page_features import PageFeatures
from backend.estimator.page_features import features as page_features
from backend.estimator.pairing import Recorder
from backend.estimator.rules import Decision, LevelRules
from backend.orchestrator import (bookings, contract, helpme, pay_page, payment, profile,
                                  rail_checkout, safety, task_spec, voice)
from backend.orchestrator.safety import (  # noqa: F401 - named here too
    BLOCKED_BOX_WORDS,
    BLOCKED_WORDS,
    CART_EDIT_WORDS,
    CHANGE_WORDS,
    COMMITTING_WORDS,
    ONE_CLICK_TEXT,
    ONE_CLICK_WORDS,
    PAY_WORDS,
    PAYMENT_WORDS,
    QUANTITY_WORDS,
    REPLICA_HOSTS,
    STEPPING_WORDS,
    is_stepping,
    on_replica,
    pressed,
    would_change,
)
from backend.orchestrator.browser import capture_site
from backend.orchestrator.plan import (
    About,
    Confirmation,
    Expectation,
    FieldValue,
    FinalRead,
    Operation,
    Target,
    part_of,
)
from backend.orchestrator.vault import Credentials, Vault
from backend.perception.content import Content
from backend.perception.serializer import (
    Element,
    PageView,
    blockers_for_target_async,
    read_async,
)
from shared.envelope import envelope
from shared.schema import (
    BaseModel,
    Detail,
    HandOver,
    HelpRequested,
    Highlight,
    PagePreview,
    Proof,
    StateChanged,
    Finding,
    StepAction,
    StepFailed,
    StepField,
    ErrorPayload,
    StepPresented,
    TaskCompleted,
    TaskOffer,
    KeepOffer,
    TaskFailed,
    TaskStarted,
    LevelOverride,
)

if TYPE_CHECKING:
    from backend.orchestrator.tiles import TileStore

VERIFY_TIMEOUT_S = 5.0

# How long a step that waits on a list the site fetches may take to show it
# (`Expectation.list_opens`). A station list is a network round trip after a
# name is typed, not a repaint after a click, and on 2026-09-30 one took longer
# than five seconds on the live site: the run said the site offered no
# stations for Lahore, which has two (EVALUATION.md). Polled like any other
# verification, so a list that opens in half a second costs half a second; the
# price is paid only when no list ever comes, which with two strategies is
# twice this before the run says so.
LIST_TIMEOUT_S = 15.0

# How long one action may take before it counts as not having worked.
#
# Playwright's own default is 30 seconds, which is the right default for a
# test suite and the wrong one here twice over. A person is watching this
# step happen, and half a minute of nothing is not a wait, it is a hang. And
# the loop's whole design is to fail and try something else — at 30s a step
# that retries once costs a minute before anyone is told, and the live
# railways run spent most of an hour that way. A click that has not landed in
# ten seconds is not going to.
ACTION_TIMEOUT_MS = 10_000


#: The help-me kinds the contract carries (`shared/schema.py`, HandOver.kind).
HANDOVER_KINDS = ("captcha", "code", "card", "signin", "other")


@dataclass(frozen=True)
class Snapshot:
    """Enough of the page's state to tell whether an action changed it.

    `content` is what the page says, and it is part of the comparison as much
    as the URL is: a search that fills a results table changes nothing else
    about the page, and a snapshot blind to it would report that nothing
    happened.
    """

    url: str
    title: str
    labels: tuple[str, ...]
    content: Content = field(default_factory=Content)
    # What the form holds. A page whose fields have been filled is not the
    # same page as one whose fields are empty, and until this was here the
    # loop could not tell: a step that typed a station name into a combobox
    # changed no URL, no title and no label, so `check` reported that the
    # page "did not change at all" about a step that had just worked.
    values: tuple[str, ...] = ()

    def value_of(self, label: str) -> str | None:
        """What the field with this label holds, or None if there is no such
        field. An empty string is an answer, not an absence — a field the page
        has emptied is exactly what this is for."""
        for element_label, value in zip(self.labels, self.values):
            if element_label == label:
                return value
        return None


class Connection:
    """One frontend WebSocket, framed as contract envelopes."""

    def __init__(self, websocket, task_id: str) -> None:
        self._websocket = websocket
        self._task_id = task_id
        self._seq = 0

    async def send(self, message_type: str, payload: BaseModel) -> None:
        self._seq += 1
        await self._websocket.send_text(
            json.dumps(envelope(message_type, self._task_id, self._seq, payload))
        )

    async def receive(
        self,
        message_type: str | tuple[str, ...],
        step_index: int | None = None,
        on_other: Callable[[dict], Awaitable[None]] | None = None,
    ) -> dict:
        # One type, or any of several: the first message of a connection is
        # a task to start or, since 2026-11-04, a helper to watch.
        wanted = (message_type,) if isinstance(message_type, str) else message_type
        while True:
            message = json.loads(await self._websocket.receive_text())
            if (message.get("type") == "task.cancel" and "task.cancel" not in wanted
                    and "step.response" in wanted):
                # Stop pressed while a step waits for its answer (2026-11-24,
                # BUGS.md B3's note): that is the answer. Every caller reads
                # it as the person stopping; a final screen as not "Do it".
                return {"type": "step.response", "payload": {
                    "step_index": step_index, "action_id": voice.CANCEL_ID,
                    "input_values": {}}}
            if message.get("type") not in wanted:
                # Not what we are waiting for, but not necessarily noise: the
                # user can ask what is happening while a step is on screen.
                if on_other is not None:
                    await on_other(message)
                continue
            if step_index is not None:
                if message.get("payload", {}).get("step_index") != step_index:
                    continue
            return message

    async def next_message(self) -> dict:
        """The next message, whatever its type (2026-11-04): teaching listens
        to the overlay and the page at once (`teach.py`)."""
        return json.loads(await self._websocket.receive_text())

    async def poll(self, seconds: float = 0.02) -> list[dict]:
        """Whatever the overlay has sent, without waiting for more than a
        moment — for the checklist's Pause, between moves nobody pressed for
        (2026-10-14). Waiting on the socket's queue is safe to cut short:
        nothing is taken off it until it is returned."""
        got: list[dict] = []
        while True:
            try:
                text = await asyncio.wait_for(self._websocket.receive_text(), seconds)
            except asyncio.TimeoutError:
                return got
            got.append(json.loads(text))


def features_of(view: PageView) -> PageFeatures | None:
    """The page's raw features, or None when this read brought no snapshot.

    The ablation switches turn the snapshot off, and a page read without one
    has no layout to count. A row with no page on it is not written.
    """
    return page_features(view, view.document) if view.document is not None else None


#: How long a live page is given to stop arriving before it is read anyway,
#: and how often it is looked at meanwhile (2026-11-14).
SETTLE_LIMIT_S = 6.0
#: The longest one look at a settling page may take.
SETTLE_LOOK_S = 2.0
#: The longest a page is given to be read (2026-11-27). A read that does not
#: come back is tried once more, then the run stops and says so: on live NADRA
#: a read never came back and the spinner turned until the checker gave up.
READ_LIMIT_S = 25.0
SETTLE_POLL_S = 0.3
#: How many looks running must find it the same: about a second of quiet. Two
#: was not enough for a page that fills itself in a moment after it loads.
SETTLE_SAME = 3
#: What is counted to tell: the things a person could use, the text, the
#: requests that have finished, and whether the page shows that it is still
#: busy (2026-11-25, the independent review, "semantic readiness": Readings'
#: results were read at 44 of their 133 elements while its own spinner
#: turned, BUGS.md). A page busy by its own account is not settled, however
#: still it looks.
SETTLE_JS = """() => {
  const shown = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width >= 8 && r.height >= 8 && s.visibility !== 'hidden' && s.display !== 'none'
      && Number(s.opacity) > 0.05; };
  const busyWords = /^(spinner|loader|loading|is-loading|skeleton|shimmer|preloader)$/i;
  let busy = false;
  for (const e of document.querySelectorAll('[aria-busy=true], [role=progressbar], [class]')) {
    if (e.tagName === 'IMG' || e === document.body || e === document.documentElement) continue;
    const marked = e.matches('[aria-busy=true], [role=progressbar]')
      || [...e.classList].some((c) => busyWords.test(c));
    if (marked && shown(e)) { busy = true; break; }
  }
  return [document.readyState,
    document.querySelectorAll('a,button,input,select,textarea,[role=button]').length,
    (document.body ? document.body.innerText.length : 0),
    performance.getEntriesByType('resource').length, busy];
}"""


#: How long a website's Pay may take to open the payment company's page.
PAY_OPENS_S = 20.0


async def left_for_payment(page: Page, limit_s: float = PAY_OPENS_S) -> bool:
    """After a live press of Pay, wait for the payment company's page
    (2026-11-29, live Pakistan Railways: Pay asks the website's server for the
    payment link and opens it about two seconds later; the page was read at
    once, still the website's, and the run stopped as "can't confirm" while
    JazzCash's page was arriving). Until the address leaves the website, or the
    website says something (a refusal), never past `limit_s`. Whether it did."""
    start = safety.site_of(page.url)
    started = time.monotonic()
    while time.monotonic() - started < limit_s:
        if safety.site_of(page.url) != start:
            log.info("payment page opened after %.1fs", time.monotonic() - started)
            await settled(page)
            return True
        if await site_messages(page):
            return False
        await asyncio.sleep(0.5)
    log.info("payment page did not open within %.0fs", limit_s)
    return False


async def settled(page: Page, limit_s: float = SETTLE_LIMIT_S) -> float:
    """Wait until a page has stopped arriving: loaded, and with as many things
    to use and as much text as it had a moment ago, twice running. Returns the
    seconds waited. Never longer than `limit_s`, and never an error: a page
    that keeps moving is read as it is. It costs every move about a second.

    For a planner that reads whatever is there (`waits_for_page`). On
    2026-11-14, in the real window, Readings was read 0.8s after it opened:
    41 elements of its 370, with its help-chat button the only thing "on top",
    and the model's first move was to open the chat (EVALUATION.md,
    2026-11-14c). The written plans wait for the one thing each step needs,
    and do not come this way."""
    started = time.monotonic()
    last: object = None
    same = 0
    while time.monotonic() - started < limit_s:
        try:
            # One look never waits long (2026-11-27, live NADRA: a look that never
            # came back kept the spinner turning for good).
            now = await asyncio.wait_for(page.evaluate(SETTLE_JS), SETTLE_LOOK_S)
        except (PlaywrightError, asyncio.TimeoutError):
            now = None  # between two pages, or busy: look again
        if now is not None and now[0] == "complete" and not now[-1] and now == last:
            same += 1
            if same >= SETTLE_SAME:
                break
        else:
            same = 0
        last = now
        await asyncio.sleep(SETTLE_POLL_S)
    return time.monotonic() - started


class PageNotAnswering(Exception):
    """The page did not let itself be read within `READ_LIMIT_S`."""


#: How many more times a page that came back with nothing on it is waited for,
#: for a planner that reads whatever is there (2026-11-19, `read_page`).
EMPTY_PAGE_RETRIES = 2


async def read_page(page: Page, planner: object) -> tuple[list[Element], "Snapshot", PageView]:
    """The page as the next move is chosen from it.

    For a planner that reads whatever is there (`waits_for_page`): once the
    page has settled, and again, twice at most, if it came back with nothing
    on it (2026-11-19, FCCU live: the old page sat loaded and quiet while a
    slow server prepared the next, the wait ended, the new page was read
    blank, and the model was shown an empty list). The written plans wait for
    the one thing each step needs, and are read at once."""
    waits = getattr(planner, "waits_for_page", False)
    if waits:
        await settled(page, SETTLE_LIMIT_S)
    try:
        elements, snapshot, view = await perceive(page)
    except PageNotAnswering:
        log.info("page did not answer a read in %.0fs: trying once more", READ_LIMIT_S)
        await settled(page, SETTLE_LIMIT_S)
        elements, snapshot, view = await perceive(page)
    tries = 0
    while waits and not elements and tries < EMPTY_PAGE_RETRIES:
        tries += 1
        log.info("page read with nothing on it: waiting again (%d)", tries)
        await settled(page, SETTLE_LIMIT_S)
        elements, snapshot, view = await perceive(page)
    return elements, snapshot, view


async def perceive(page: Page) -> tuple[list[Element], Snapshot, PageView]:
    """Read the page once: the elements, the comparable snapshot, and the view.

    The view comes back as well because the estimator counts its features off
    the same read — the parsed snapshot is in it — and a second read would be
    a second CDP round trip describing a page that has had time to move. It is
    deliberately *not* folded into `Snapshot`, which is compared for equality
    to decide whether an action changed anything: a field that is a fresh
    object every read would make every page look different from itself.
    """
    try:
        view = await asyncio.wait_for(read_async(page), READ_LIMIT_S)
        title = await asyncio.wait_for(page.title(), SETTLE_LIMIT_S)
    except asyncio.TimeoutError as error:
        raise PageNotAnswering(page.url) from error
    snapshot = Snapshot(
        url=page.url,
        title=title,
        labels=tuple(element.label for element in view.elements),
        content=view.content,
        values=tuple(element.value for element in view.elements),
    )
    return view.elements, snapshot, view


def pick(elements: list[Element], target: Target) -> int | None:
    """Choose an element id. This is the seat the LLM will take."""
    for element in elements:
        if element.role != target.role or element.label != target.label:
            continue
        if target.qualifier is not None and element.qualifier != target.qualifier:
            continue
        return element.id
    return None


def fresh_id(elements: list[Element], operation: Operation) -> int | None:
    """The element an operation means, in this reading of the page.

    A planner that chose a number chose it from an earlier reading. A live
    page does not stand still between two readings — a sliding banner adds
    and drops elements — and every number after the change then names its
    neighbour. On 2026-11-15, in the real window, Readings' sign-up form had
    387 elements when the model chose "Email" and 386 when SIMBA typed: the
    email went into "Last Name", was read back from "Last Name" and passed,
    and only the check that typed values last stopped the run (EVALUATION.md,
    2026-11-15a). So a number is believed only while it still names what was
    chosen:

      1. the same element, by the browser's own identity for it (`node`);
      2. else the element at that number, if its role and words are still the
         target's;
      3. else the element with the target's role and words nearest that number;
      4. else none: the move is not made.

    A plan that names no number is matched by role and words, as always."""
    if operation.element_id is None:
        return pick(elements, operation.target)
    target = operation.target
    if operation.node is not None and operation.node >= 0:
        for element in elements:
            if element.backend_node_id == operation.node:
                return element.id
    same = [e for e in elements if e.role == target.role and e.label == target.label
            and (target.qualifier is None or e.qualifier == target.qualifier)]
    if any(e.id == operation.element_id for e in same):
        return operation.element_id
    if not same:
        return None
    return min(same, key=lambda e: abs(e.id - operation.element_id)).id


def resolve(page: Page, elements: list[Element], element_id: int):
    """Resolve an integer id back to something clickable.

    Two routes, because there are two kinds of element. One the accessibility
    tree named, and `get_by_role` finds it by that name. One perception
    inferred from layout, which by definition has no role to look up — for
    those, perception computed a structural path at the same moment it read
    the page, and that path is what turns the id back into a handle. Either
    way the resolution happens here, inside the backend, from an integer: no
    planner ever sees or emits a selector (CLAUDE.md).
    """
    element = next(e for e in elements if e.id == element_id)
    if element.locator_hint:
        return page.locator(element.locator_hint)
    # By the name without regard to case (2026-11-15). The accessibility tree
    # names an element as it is drawn, and a page that styles its titles
    # `text-transform: capitalize` (every result on Readings) is named "An Easy
    # And Proven"; Playwright reads the page's own "an Easy and Proven", and an
    # exact match found nothing, so the press timed out, twice, and the run
    # stopped. Twins are counted the same way, so `.nth` still agrees.
    twins = [e for e in elements if e.role == element.role
             and e.label.casefold() == element.label.casefold()]
    if not element.label.strip():  # nameless: as before
        return page.get_by_role(element.role, name=element.label, exact=True).nth(
            twins.index(element))
    return page.get_by_role(element.role, name=name_matcher(element.label)).nth(
        twins.index(element)
    )


def name_matcher(label: str) -> re.Pattern[str]:
    """The whole name, whatever its case, with any run of spaces as one."""
    # A "/" is escaped for the browser: "CNIC/Passport No" made Playwright build a
    # selector it could not parse, and the box could never be typed in (2026-11-17).
    words = [re.escape(word).replace("/", "\\/") for word in label.split()]
    return re.compile(r"^\s*" + r"\s+".join(words) + r"\s*$", re.IGNORECASE)


#: Whether a text box is a searchable list rather than a plain box: it says
#: "Select …" or "Choose …", calls itself a combobox, or sits in a dropdown,
#: autocomplete or typeahead widget (2026-11-28, live Readings).
PICKER_BOX_JS = r"""e => {
  if (/^\s*(select|choose|pick)\b/i.test(e.placeholder || '')) return true;
  if (e.getAttribute('role') === 'combobox' || e.getAttribute('aria-autocomplete')
      || e.getAttribute('aria-haspopup') === 'listbox') return true;
  let p = e.parentElement;
  for (let i = 0; i < 4 && p; i++, p = p.parentElement) {
    if (/dropdown|autocomplete|typeahead|combo|select2|react-select|chosen/i.test(
        typeof p.className === 'string' ? p.className : '')) return true;
  }
  return false;
}"""


async def act(page: Page, elements: list[Element], element_id: int, operation: Operation,
              value: str, strategy: int) -> None:
    """Perform one operation. `strategy` 1 is a different route to the same end."""
    locator = resolve(page, elements, element_id)

    if operation.kind == "press":
        await locator.press(value, timeout=ACTION_TIMEOUT_MS)
        return

    if operation.kind == "select":
        # A list the page draws itself (`<select>`), chosen by what it says
        # (2026-11-04: a routine keeps the option's words). The other way is
        # by its value or its words, whichever the page has.
        if strategy == 0:
            await locator.select_option(label=value, timeout=ACTION_TIMEOUT_MS)
        else:
            await locator.select_option(value, timeout=ACTION_TIMEOUT_MS)
        return

    if operation.kind == "fill":
        # A read-only box (2026-11-17). Some are a component's own, which wakes on
        # a click and then takes typing (the railways station boxes): that is the
        # first try. Some are a date picker's, which never takes typing and takes
        # the value it is given (Daewoo's date of birth): that is the second,
        # set as the page's own input would, with the events a form listens to.
        readonly = await locator.evaluate("e => !!e.readOnly", timeout=3000)
        if readonly and strategy == 1:
            await locator.evaluate(
                "(e, v) => { const set = Object.getOwnPropertyDescriptor("
                "HTMLInputElement.prototype, 'value').set; set.call(e, v); "
                "e.dispatchEvent(new Event('input', {bubbles: true})); "
                "e.dispatchEvent(new Event('change', {bubbles: true})); }", value)
            return
        if readonly:
            await locator.click(timeout=ACTION_TIMEOUT_MS)
            await locator.press("Control+a", timeout=ACTION_TIMEOUT_MS)
            await locator.press_sequentially(value, timeout=ACTION_TIMEOUT_MS)
            return
        if strategy == 0 and await locator.evaluate(PICKER_BOX_JS, timeout=3000):
            # A box that is a searchable list (2026-11-28, live Readings: "Select
            # State" and "Select City" took the text and chose nothing, and the
            # site refused the address): its list opens on a click and filters
            # on keystrokes; the option is then the planner's to press.
            await locator.click(timeout=ACTION_TIMEOUT_MS)
            await locator.press("Control+a", timeout=ACTION_TIMEOUT_MS)
            await locator.press_sequentially(value, delay=40, timeout=ACTION_TIMEOUT_MS)
            await page.wait_for_timeout(700)
            return
        if strategy == 0:
            await locator.fill(value, timeout=ACTION_TIMEOUT_MS)
        else:
            # Click first, and edit with the keyboard rather than `clear`.
            #
            # `fill` and `clear` both require the element to be *editable*,
            # and a component-framework combobox ships its input `readonly`
            # until you click it — the framework removes the attribute in its
            # own focus handler. Playwright never gets that far: it waits for
            # editable, the attribute never clears, and thirty seconds later
            # the step fails on a field that was never actually blocked. Both
            # station inputs on the live railways search behave this way.
            # A click is not subject to the editable check, so this route
            # works where the direct one cannot.
            await locator.click(timeout=ACTION_TIMEOUT_MS)
            await locator.press("Control+a", timeout=ACTION_TIMEOUT_MS)
            await locator.press_sequentially(value, timeout=ACTION_TIMEOUT_MS)
        return

    # A link the page made with a script and no address (`<a onclick=…>`, Daewoo's
    # "Sign In") has no role in the browser's accessibility tree, so no name
    # finds it, though perception read it from the page: pressed by the
    # browser's own identity for it instead (2026-11-17).
    element = next((e for e in elements if e.id == element_id), None)
    # And an element with no words at all (an icon-only search button): several
    # share the role and the empty name, and "the third one" by the accessible
    # tree is not the third by the page's own order, which sent Pakistan
    # Railways' search press to the app-store link (2026-11-17). Pressed by the
    # browser's own identity for it.
    if (operation.kind == "click" and element is not None and element.backend_node_id >= 0
            and not element.label.strip()):
        await click_node(page, element.backend_node_id)
        return
    if await locator.count() == 0:
        if element is not None and element.backend_node_id >= 0:
            await click_node(page, element.backend_node_id)
            return

    if strategy == 0:
        await locator.click(timeout=ACTION_TIMEOUT_MS)
    else:
        # Bypasses hit-testing and actionability, which is the usual reason
        # a click silently does nothing.
        await locator.evaluate("element => element.click()")


async def click_node(page: Page, node: int) -> None:
    """Press the element the browser knows as `node` (a backend node id from
    perception): scrolled into view and clicked as the page's own script
    would be. Through the browser's debugging connection; nothing is typed."""
    session = await page.context.new_cdp_session(page)
    try:
        resolved = await session.send("DOM.resolveNode", {"backendNodeId": node})
        await session.send("Runtime.callFunctionOn", {
            "objectId": resolved["object"]["objectId"],
            "functionDeclaration": "function () { this.scrollIntoView({block: 'center'}); "
                                   "this.click(); }",
        })
    finally:
        await session.detach()


def mismatch(after: Snapshot, expect: Expectation) -> str | None:
    """Return None if this page satisfies the expectation, else why it doesn't."""
    if expect.url_contains and expect.url_contains not in after.url:
        return f"expected the URL to contain {expect.url_contains!r}, got {after.url!r}"
    if expect.title_contains and expect.title_contains not in after.title:
        return f"expected the title to contain {expect.title_contains!r}, got {after.title!r}"
    if expect.label_gone and expect.label_gone in after.labels:
        return f"expected {expect.label_gone!r} to be gone from the page"
    if expect.label_present and expect.label_present not in after.labels:
        return f"expected {expect.label_present!r} to appear on the page"
    if expect.label_like:
        wanted = expect.label_like.casefold()
        if not any(wanted in label.casefold() for label in after.labels):
            return f"expected something called {expect.label_like!r} to appear on the page"
    if expect.content_says and not after.content.says(expect.content_says):
        return f"expected the page to say {expect.content_says!r}"
    if expect.has_value and not after.content.values_for(expect.has_value):
        return f"expected the page to show something under {expect.has_value!r}"
    for label, accepted in expect.field_has:
        held = after.value_of(label)
        if held is None or not any(a.casefold() in held.casefold() for a in accepted):
            return f"expected {label!r} to hold {accepted[0]!r}, it holds {held!r}"
    if expect.rows_at_least is not None:
        rows = sum(len(table.rows) for table in after.content.tables)
        if rows < expect.rows_at_least:
            return (
                f"expected at least {expect.rows_at_least} row(s) of results, "
                f"the page has {rows}"
            )
    return None


def held_mismatch(after: Snapshot, held: FieldValue) -> str | None:
    """None if the field holds the value, else why not.

    Exact, deliberately: a date that is nearly right is a wrong answer. And an
    empty field is an answer, not an absence — `value_of` tells the two apart.
    The one loosening is a value declared with `names`, which the person gave
    in their words and the page holds in its own (`FieldValue`).
    """
    actual = after.value_of(held.label)
    if actual is None:
        return f"expected a field called {held.label!r} on the page"
    if not held.accepts(actual):
        return f"expected {held.label!r} to hold {held.equals!r}, it holds {actual!r}"
    return None


def said_so_far(
    snapshot: Snapshot, task: "Task", seen: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Add what this page says under the labels the task must be shown.

    `seen` is the run's memory, mutated and returned, for the same reason
    `findings_in` keeps one: the page that states the reference number is not
    the page the billing run ends on.
    """
    for shown in task.about.shows:
        values = seen.setdefault(shown.reads, [])
        values += [v for v in snapshot.content.values_for(shown.reads) if v not in values]
    return seen


def unmet(
    after: Snapshot, task: "Task", seen: dict[str, list[str]] | None = None
) -> str | None:
    """Why this page does not finish the task, or None if it does.

    The values the goal names come first, then the task's own success
    expectation. First because they are the more specific failure: on the
    railways page that searched the wrong date, "results appeared" is true and
    the date is what is wrong, and the reason given should say so.

    `seen` is what the run has been shown so far (`said_so_far`). Without it,
    only this page is asked.
    """
    for held in task.about.holds:
        failure = held_mismatch(after, held)
        if failure is not None:
            return failure
    said = said_so_far(after, task, {} if seen is None else seen)
    for shown in task.about.shows:
        if not shown.met_by(said.get(shown.reads, [])):
            got = ", ".join(repr(v) for v in said.get(shown.reads, [])) or "nothing"
            return (f"expected the page to show {shown.says!r} as {shown.reads!r}, "
                    f"it showed {got}")
    if task.success is not None:
        return mismatch(after, task.success)
    return None


def findings_in(
    snapshot: Snapshot, task: "Task", known: dict[str, list[str]],
    rows: list[dict[str, str]] | None = None,
) -> list[Finding]:
    """Update what has been found, and return it in the task's own order.

    Accumulated across the run rather than read from the final page, because
    the answer is often not on the page the task ends on. The billing amount
    is on the results page; the run then opens the detail page, where that
    column does not exist. Reading only at the end would find nothing and
    report nothing, having walked past the answer two steps earlier.

    `known` is mutated, which is the point: it is the run's memory of what it
    has seen.

    Every value the page gives a label, not the first: a results table has a
    row per result, and "which trains run?" is answered by all of them.

    `known` holds the values themselves, and each `Finding` carries both forms
    of them: `value`, the one line `voice.found` builds, which stops at four
    and counts the rest, and `values`, all of them. The step screen shows one
    finding in large type while the run is still going; the closing screen is
    the answer and shows every result. Keeping only the line here was the
    display-side half of the same defect the content channel had
    (EVALUATION.md, 2026-09-18b).

    `rows`, when given, is the run's memory of the results whole — one dict
    per table row, by the names the task shows them under, repeats kept
    (`Content.rows_for`) — and is mutated the same way. `values` drops a
    repeated value, so two findings' lists cannot be paired by position: two
    trains with one journey time give two trains and one time. The first
    finding carries the rows (`Finding.rows`), one cell per finding returned.
    """
    for answer in task.about.finds:
        values = [v for v in (part_of(value, answer.part)
                              for value in snapshot.content.values_for(answer.reads)) if v]
        if values:
            known[answer.name] = values
    if rows is not None and task.about.finds:
        read = snapshot.content.rows_for([answer.reads for answer in task.about.finds])
        if read:
            rows[:] = [{answer.name: part_of(cell, answer.part)
                        for answer, cell in zip(task.about.finds, row)}
                       for row in read]
            if task.about.per_row is not None:
                rows[:] = [task.about.per_row(row) for row in rows]
    # Said in plain words where the task says how (`Answer.plain`,
    # 2026-10-16); `known` keeps the page's own text, which is what is
    # compared and ringed.
    def shown(answer, values: list[str]) -> list[str]:
        return [answer.plain(v) for v in values] if answer.plain else list(values)

    findings = [Finding(label=answer.name, value=voice.found(shown(answer, known[answer.name])),
                        values=shown(answer, known[answer.name]))
                for answer in task.about.finds if answer.name in known]
    if rows and findings and findings[0].label == task.about.finds[0].name:
        plain = {answer.name: answer.plain for answer in task.about.finds}
        findings[0].rows = [[(plain[f.label] or str)(row[f.label]) if row.get(f.label) else ""
                             for f in findings]
                            for row in rows]
    return findings


def satisfies(after: Snapshot, expect: Expectation) -> bool:
    """Whether a page is already in the expected state, change or no change."""
    return mismatch(after, expect) is None


def check(before: Snapshot, after: Snapshot, expect: Expectation) -> str | None:
    """Return None if the page changed as expected, else why it did not."""
    if after == before:
        return "the page did not change at all"
    return mismatch(after, expect)


#: How long a press that changes something is given to show its result
#: (2026-11-17). A sign-up that sends a code takes the website longer than 5s:
#: Daewoo's REGISTER was called "not confirmed" while its answer was still
#: coming. Waited for, with the page as it is, until then.
CHANGE_TIMEOUT_S = 45.0


async def verify(page: Page, before: Snapshot, expect: Expectation,
                 patient: bool = False) -> str | None:
    """Poll until the page settles into the expected state, or give up.

    A step waiting on a list the site fetches gets longer to see it than an
    ordinary step (`LIST_TIMEOUT_S`); nothing else about the check changes.
    """
    window = (CHANGE_TIMEOUT_S if patient
              else LIST_TIMEOUT_S if expect.list_opens else VERIFY_TIMEOUT_S)
    deadline = time.monotonic() + window
    failure = "the page did not change at all"
    while time.monotonic() < deadline:
        _, after, _ = await perceive(page)
        failure = check(before, after, expect)
        if failure is None:
            return None
        await asyncio.sleep(0.25)
    return failure


# --- one execution and recovery path, shared by every planner ----------------


@dataclass(frozen=True)
class Move:
    """One unit of work: what to show the user, what to do, what must follow.

    Both planners produce these. Everything downstream — presenting, acting,
    verifying, retrying, giving up — is the same code for both, so the only
    thing that differs between a hardcoded plan and an LLM is which Move comes
    next.
    """

    instruction: str
    detail: str
    operations: list[Operation]
    expect: Expectation
    fields: list[StepField]
    actions: list[StepAction]
    # A question for the person rather than something to do. Nothing is acted
    # on: it is shown, and whatever they answer goes back to whoever asked
    # (`answered`). Any of its actions but the one that stops is an answer.
    question: bool = False
    # More of a step the person has already agreed to. It is acted on and
    # verified like any move, and not shown again: "set the departure station"
    # is one thing to agree to, though it takes typing a name, looking at what
    # the page offers, and then choosing — and what to choose cannot be known
    # until the page has been looked at.
    quiet: bool = False
    # What the step is about, for the icon beside it: date, place, choose,
    # type, read or confirm (`shared/schema.py`, `StepKind`). None means work
    # it out from the operations (`kind_of`).
    kind: str | None = None
    # Which of the task's stages the step is in (`TaskStarted.stages`).
    stage: int | None = None
    # Safe to run without a press, and its line on the checklist
    # (`PlanStep.safe`, 2026-10-14). Only a planner that knows sets it.
    safe: bool = False
    doing: str | None = None
    # What was wrong with the last answer, beside a question asked again.
    note: str | None = None
    # Changes a record (`PlanStep.changes`, 2026-10-16): tried once, only on a
    # replica, and only after its final screen (`final`, the details it shows
    # as the page states them; `final_answers`, its two answers' words).
    changes: bool = False
    #: Which AI provider chose this move, for the person to see (2026-11-13):
    #: "Gemini", "Groq". None for a written plan, a routine, replay.
    worked_out_by: str | None = None
    final: tuple[FinalRead, ...] = ()
    final_answers: tuple[str, str] | None = None
    # Its words say it books, and the planner says it only opens a page to
    # read: "Book train 7UP" opens the booking form, and "Confirm Booking"
    # books (2026-11-04, fix). Believed only as `only_opens` checks it.
    opens: bool = False
    # Which kept detail each box asks for (2026-11-17): (field id, kind) pairs,
    # so what the person types can be kept for next time (`profile.py`).
    kinds: tuple[tuple[str, str], ...] = ()
    # Why the move may be made although it may commit, set by the loop once the
    # gate has been asked (2026-11-19): `safety.CLEARED_*`. None: nobody asked,
    # and the lock at the point of acting refuses anything that commits on a
    # live site (`safety.refusal`).
    cleared: str | None = None


# --- the final step (2026-10-16) ---------------------------------------------
#
# CLAUDE.md, the final-step rule: an action that pays, books, registers or
# changes a record happens only on a replica, and only after a final screen
# that says what will happen, shows what, how much and when as the page
# states them, and has two answers, neither the default. Enforced here, for
# every planner, rather than trusted to each one.

# The words, the gate and the lock themselves are in `safety.py` (2026-11-19),
# imported above under the names this module has always had.


async def asks_for_payment(page: Page, elements: list[Element], move: "Move") -> bool:
    """Whether a move would type into a box for card or bank details: by its
    label, its name, or what the page says it autocompletes (`cc-number`,
    `cc-csc`, …). SIMBA never types payment details, anywhere (CLAUDE.md, the
    final-step rule; 2026-10-16)."""
    for operation in move.operations:
        if operation.kind != "fill":
            continue
        element_id = fresh_id(elements, operation)
        element = next((e for e in elements if e.id == element_id), None)
        words = " ".join(filter(None, [operation.target.label,
                                       element.label if element else "",
                                       element.name if element else ""]))
        if PAYMENT_WORDS.search(words) and not payment.DISCOUNT_WORDS.search(words):
            return True
        if element is not None:
            try:
                filled = await resolve(page, elements, element.id).get_attribute(
                    "autocomplete", timeout=2000)
            except PlaywrightError:
                filled = None
            if (filled or "").strip().lower().startswith("cc-"):
                return True
    return False


#: What a page says once a payment or an order went through.
DONE_WORDS = re.compile(
    r"(thank you|payment (was )?(successful|received|complete)|order (is )?(placed|confirmed)|"
    r"booking (is )?confirmed|transaction (successful|complete)|receipt|paid)",
    re.IGNORECASE)

#: How long a page is the person's before SIMBA stops waiting: long enough to
#: find a card and wait for a bank's code.
HANDOVER_WAIT_S = 20 * 60
#: How many times one run hands over for a check before it stops.
MOST_CHECKS = 2
#: The help-me step: how often it looks at the page, how long before it says
#: nothing could be done yet, and the two minutes before "Still there?".
HELP_POLL_S = 1.2
HELP_GRACE_S = 3.0
HELP_IDLE_S = 120.0

#: An amount as a page writes it.
MONEY = re.compile(r"(rs\.?|pkr|usd|us\$|\$|£|€)\s?[\d,]+(\.\d+)?|[\d,]+(\.\d+)?\s?(rs|pkr)\b",
                   re.IGNORECASE)


async def page_asks_for_payment(page: Page, elements: "list[Element]") -> bool:
    """Whether the page has a box for card or bank details, by its label or
    name, or by what the page says it autocompletes (`cc-number`, …)."""
    for element in elements:
        if element.type == "fill" or element.role in ("textbox", "spinbutton", "combobox"):
            words = " ".join(filter(None, [element.label, element.name]))
            if PAYMENT_WORDS.search(words) and not payment.DISCOUNT_WORDS.search(words):
                return True
    try:
        if await page.evaluate(
                "() => !!document.querySelector('input[autocomplete^=\"cc-\"]')"):
            return True
    except PlaywrightError:
        pass
    # A gateway's card form is often a frame of the page, whose boxes the
    # page's own element list never holds (2026-11-16): looked for in every
    # frame, by what each box says about itself.
    return bool(await payment.find_card_fields(page))


#: The words of an amount that is what the person pays, shown first.
TOTAL_WORDS = re.compile(r"\b(grand total|total|amount (due|payable)|payable|you pay|to pay)\b",
                         re.IGNORECASE)
#: And those of what makes it up.
PART_WORDS = re.compile(r"\b(shipping|delivery (charges?|fee)|postage|subtotal|tax|fee|charges)\b",
                        re.IGNORECASE)


#: Words of a goal that do not name its item.
_NOT_THE_ITEM = frozenset({"order", "buy", "book", "books", "cash", "delivery", "on", "the",
                           "for", "with", "me", "please", "price", "find", "get", "from"})


def _names_the_goal(label: str, goal: str) -> bool:
    """Whether a page's line names the goal's item: two of the goal's own
    words of four letters or more, or its only one."""
    words = {w for w in re.findall(r"[a-z]{4,}", (goal or "").lower()) if w not in _NOT_THE_ITEM}
    said = set(re.findall(r"[a-z]{4,}", (label or "").lower()))
    shared = words & said
    return bool(words) and (len(shared) >= 2 or (len(words) == 1 and bool(shared)))


def _amount_key(value: str) -> str:
    """An amount as a number, so "Rs.5600.0" and "Rs 5,600" are one."""
    digits = "".join(ch for ch in value if ch.isdigit() or ch == ".").strip(".")
    try:
        return f"{float(digits):.2f}"
    except ValueError:
        return value.strip().lower()


#: The text a review reads its amounts from (R12, 2026-11-22): the open
#: dialog's own when one is on top, without the choices in it that are not
#: ticked; else the page. Pakistan Railways' class dialog sits over the results
#: table, and the review listed "125: Rs.7600", "0: Rs.3750": seat counts and
#: fares of other trains.
_REVIEW_TEXT_JS = r"""() => {
  const shown = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const dialogs = [...document.querySelectorAll(
    '[role=dialog], [role=alertdialog], [aria-modal=true], dialog[open], .el-dialog, .modal.show')]
    .filter(shown).filter(d => (d.innerText || '').trim().length > 0);
  if (!dialogs.length) return document.body ? document.body.innerText : '';
  const top = dialogs[dialogs.length - 1];
  let text = top.innerText || '';
  const ticked = (e) => e.getAttribute('aria-checked') === 'true'
    || (e.matches('input') && e.checked) || !!e.querySelector('input:checked');
  for (const choice of top.querySelectorAll('[role=radio], [role=option], label')) {
    const own = choice.matches('[role=radio], [role=option]') || choice.querySelector('input[type=radio]');
    const words = (choice.innerText || '').trim();
    if (own && words && !ticked(choice)) text = text.split(words).join('');
  }
  return text;
}"""


#: Choices a review checks on the page: what was chosen and what it costs.
#: Never what the person typed (their name, CNIC, phone): those are theirs.
CHECKED_LABELS = re.compile(r"^(you chose|class|seat|seat type|seat class|price|fare|"
                            r"ride|train|bus|date|item)$", re.IGNORECASE)


def _plain_words(text: str) -> str:
    return " ".join(re.sub(r"[^\w.]+", " ", (text or "").lower()).split())


def _on_page(value: str, text: str) -> bool:
    """Whether a chosen value is on the page: an amount as a number ("Rs.5600.0"
    is "Rs 5,600"), anything else by its first words (a train's name, not the
    times and duration the results row added to it)."""
    if MONEY.search(value):
        want = _amount_key(MONEY.search(value).group(0))
        return any(_amount_key(m.group(0)) == want for m in MONEY.finditer(text))
    words = _plain_words(value).split()[:3]
    return bool(words) and " ".join(words) in _plain_words(text)


def chosen_for(key: str, wants: "contract.Intent", facts: list[Detail]) -> str:
    """What the person chose for a requirement, as they chose it ("Economy
    (Seat) Rs.4900.0", not the goal's "economy"): the latest of their choices
    naming the wanted value, else the wanted value itself."""
    wanted = str(wants.wanted.get(key, "") or "")
    if not wanted:
        return ""
    plain = wanted.lower()
    named = [f.value for f in facts if plain in (f.value or "").lower()]
    return named[-1] if named else wanted


async def checked_on_page(page: Page, facts: list[Detail]) -> list[Detail]:
    """The review's own check: which of the person's choices the site's page
    states (2026-11-22), as one line, and any it does not, as another. Read
    from the page's text (the open dialog's, when one is on top), never from
    a box anyone typed in. Nothing when there is nothing to check."""
    chosen = [f for f in facts if CHECKED_LABELS.match(f.label.strip())
              and not f.value.lower().startswith("from ")]
    if not chosen:
        return []
    try:
        text = await page.evaluate(_REVIEW_TEXT_JS)
    except PlaywrightError:
        return []
    found = [f for f in chosen if _on_page(f.value, text or "")]
    missing = [f for f in chosen if f not in found]
    out: list[Detail] = []
    if found:
        out.append(Detail(label=voice.CHECKED_ON_PAGE,
                          value=", ".join(dict.fromkeys(f.label for f in found))))
    if missing:
        out.append(Detail(label=voice.NOT_ON_PAGE, value="; ".join(
            f"{f.label}: {f.value}" for f in missing)))
    return out


async def amounts_on_page(page: "Page | Frame", most: int = 3,
                          goal: str = "") -> list[Detail]:
    """The page's own amounts, as it states them, for a final screen no plan
    wrote: "Total: Rs 450" is Total, Rs 450. Read from the page's text, never
    from a box anyone typed in. A total, then what makes it up (shipping, tax),
    come before the rest, and a label on the line above an amount counts
    (Readings' checkout, 2026-11-17: "Total" over "Rs.4195"); with none of
    those, the first amounts on the page."""
    try:
        text = await page.evaluate(_REVIEW_TEXT_JS)
    except PlaywrightError:
        return []
    found: list[Detail] = []
    before = ""
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        match = MONEY.search(line)
        if match and len(line) <= 80:
            label = line[:match.start()].strip(" :-")
            if label.replace(",", "").isdigit():
                label = ""  # "125 Rs.7600" is a count beside a fare, not its name
            if not label and before and len(before) <= 40 and not MONEY.search(before):
                label = before.strip(" :-")
            found.append(Detail(label=(label or voice.ON_THE_PAGE)[:40],
                                value=match.group(0).strip()))
        before = line
    # The goal's own item first, and beside the most (2026-11-22): Readings'
    # "Gitanjali Song Offerings Rs.315" was left out of the review once a
    # total, a subtotal and the shipping had filled it.
    named = [d for d in found if _names_the_goal(d.label, goal)][:2]
    found = [d for d in found if d not in named]
    totals = [d for d in found if TOTAL_WORDS.search(d.label)]
    # Only with a total to lead are its parts brought forward.
    ranked = (totals + [d for d in found if PART_WORDS.search(d.label)
                        and not TOTAL_WORDS.search(d.label)]
              + [d for d in found if not TOTAL_WORDS.search(d.label)
                 and not PART_WORDS.search(d.label)]) if totals else found
    seen: set[tuple[str, str]] = set()
    details: list[Detail] = []
    for detail in ranked:
        key = (detail.label, detail.value)
        if key in seen:
            continue
        seen.add(key)
        details.append(detail)
        if len(details) >= most:
            break
    details = named + details
    return details


#: An order's confirmation in a page's running text, where `done_words` does
#: not look: Readings says "Thank you for your Order. Your Order No. is <number>."
#: in a paragraph (2026-11-18).
ORDER_DONE_TEXT = re.compile(
    r"(thank you for your (order|purchase|booking)|your order (no\.?|number|#|id)|"
    r"order (has been |was |is )?(placed|confirmed|received)|booking (is )?confirmed)",
    re.IGNORECASE)


def done_words(snapshot: "Snapshot") -> str | None:
    """The page's own words saying a payment or an order went through, or None."""
    for text in [snapshot.title] + [h.text for h in snapshot.content.headings] \
            + [v.text for v in snapshot.content.values]:
        if text and DONE_WORDS.search(text):
            return text.strip()
    return None


def blocked(snapshot: "Snapshot", elements: "list[Element] | None" = None) -> bool:
    """Whether the page is a bot check, a CAPTCHA, a one-time code or a
    refusal: something only the person may do (CLAUDE.md; the advisor's hard
    rules). SIMBA never tries to get past one."""
    said = [snapshot.title] + [h.text for h in snapshot.content.headings] \
        + [v.text for v in snapshot.content.values]
    if any(BLOCKED_WORDS.search(text or "") for text in said):
        return True
    for element in elements or []:
        words = " ".join(filter(None, [element.label, element.name]))
        if BLOCKED_BOX_WORDS.search(words):
            return True
    return False


#: The site's own words about what is wrong or missing, read after a press it
#: did not take: an alert, a message styled as an error, a box the page marks
#: invalid. Visible only, three at most, each short.
_SITE_MESSAGES_JS = r"""() => {
  const seen = new Set(), out = [];
  const shown = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)
    && getComputedStyle(e).visibility !== 'hidden';
  const add = text => {
    text = (text || '').replace(/\s+/g, ' ').trim();
    if (text.length < 3 || seen.has(text)) return;
    seen.add(text); out.push(text.length > 160 ? text.slice(0, 157) + '...' : text);
  };
  const said = '[role=alert], [aria-live=assertive], .error, .errors, .error-message, '
    + '.invalid-feedback, .text-danger, .alert-danger, .alert-error, .field-error, '
    + '.validation-message, .help-block.error, .woocommerce-error, .message-error, '
    // Toasts: a message a site flashes in a corner (2026-11-28, live Readings).
    + '.iziToast-message, .Toastify__toast, .toast-message, .toast-body, .ant-message-notice, '
    + '.ant-notification-notice-message, .ant-notification-notice-description, .notyf__message, '
    + '.swal2-html-container, .el-message__content, .el-notification__content, '
    + '.MuiAlert-message, .snackbar, .noty_body, .growl-message, .alertify-notifier .ajs-message';
  for (const e of document.querySelectorAll(said)) if (shown(e)) add(e.innerText);
  for (const e of document.querySelectorAll('input, select, textarea')) {
    if (!shown(e)) continue;
    const bad = e.getAttribute('aria-invalid') === 'true'
      || (e.required && !e.value && e.type !== 'hidden');
    if (!bad) continue;
    const label = (e.labels && e.labels[0] && e.labels[0].innerText)
      || e.getAttribute('aria-label') || e.placeholder || e.name || 'A box';
    add(label.trim().replace(/[:*]+$/, '') + ': ' + (e.validationMessage || 'needs filling in'));
  }
  return out.slice(0, 3);
}"""


async def site_messages(page: Page) -> list[str]:
    """What the site says is wrong or missing, in its own words (2026-11-18).
    Empty when it says nothing, or when the page cannot be read."""
    try:
        said = await page.evaluate(_SITE_MESSAGES_JS)
    except PlaywrightError:
        return []
    return [str(text) for text in said or [] if text]


#: Keeps what a site flashes and takes away again: a toast, an alert, a live
#: region's words (2026-11-28, live Readings: "Change" answered "Please first
#: add an address" in a corner for a few seconds; SIMBA read the page after it
#: had gone, saw nothing new, and pressed "Change" again). Installed on the
#: page as it is; the words are kept until read.
_WATCH_JS = r"""() => {
  if (window.__simbaWatch) return true;
  window.__simbaSaid = [];
  const looks = '[role=alert], [role=status], [aria-live], .iziToast, .Toastify__toast, .toast, '
    + '.ant-message, .ant-notification, .notyf__toast, .swal2-popup, .el-message, '
    + '.el-notification, .MuiSnackbar-root, .MuiAlert-root, .snackbar, .noty_bar, .alert';
  const keep = (node) => {
    if (!(node instanceof Element)) node = node && node.parentElement;
    if (!node) return;
    const box = node.matches(looks) ? node : node.closest(looks);
    if (!box) return;
    const text = (box.innerText || '').replace(/\s+/g, ' ').trim();
    if (text.length < 3 || text.length > 200) return;
    if (!window.__simbaSaid.includes(text)) window.__simbaSaid.push(text);
    if (window.__simbaSaid.length > 5) window.__simbaSaid.shift();
  };
  window.__simbaWatch = new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === 'characterData') keep(r.target);
      for (const n of r.addedNodes) { keep(n); if (n.querySelectorAll)
        for (const inner of n.querySelectorAll(looks)) keep(inner); }
    }
  });
  window.__simbaWatch.observe(document.documentElement,
    {childList: true, subtree: true, characterData: true});
  return true;
}"""


async def watch_messages(page: Page) -> None:
    """Start keeping what the page flashes (`_WATCH_JS`). Never raises."""
    try:
        await page.evaluate(_WATCH_JS)
    except PlaywrightError:
        pass


async def flashed_messages(page: Page) -> list[str]:
    """What the page flashed since it was last asked, and forget it."""
    try:
        said = await page.evaluate(
            "() => { const s = window.__simbaSaid || []; window.__simbaSaid = []; return s; }")
    except PlaywrightError:
        return []
    return [str(text) for text in said or [] if text]


def told_to_fix(label: str, said: list[str]) -> str:
    """For the model, after a press the site did not take (2026-11-18)."""
    if said:
        words = " ".join(f'"{text}"' for text in said)
        return (f'You pressed "{label}", but the website did not take it. It says: {words}. '
                "Do what it asks first (for example open its address form and fill it in, "
                f'or choose what it needs), and only then press "{label}" again.')
    return (f'You pressed "{label}", but the website has not confirmed it. Look at the page '
            "for what it still needs before pressing it again.")


async def only_opens(page: Page, elements: list[Element], move: "Move") -> bool:
    """Whether a move whose words say it books only opens a page, as its
    planner says (`Move.opens`): then it gets no final screen of its own, and
    the press that does book gets the only one (2026-11-04, fix).

    Believed only on one of our replicas, and only when every press is on a
    link, as the page has it now, to another page of the same replica:
    following a link asks the site for a page and sends it nothing. A button,
    a link that runs a script, or anything on a live site keeps its final
    screen, whatever the planner said."""
    if not move.opens or move.changes or not on_replica(page.url) or not move.operations:
        return False
    here = urlsplit(page.url)
    for operation in move.operations:
        if operation.kind != "click":
            return False
        element_id = fresh_id(elements, operation)
        if element_id is None:
            return False
        try:
            href = await resolve(page, elements, element_id).evaluate(
                "e => e.tagName === 'A' && e.getAttribute('href') ? e.href : ''",
                timeout=2000)
        except PlaywrightError:
            return False
        goes = urlsplit(href or "")
        if goes.scheme not in ("http", "https") or goes.netloc != here.netloc \
                or (goes.path, goes.query) == (here.path, here.query):
            return False
    return True


# --- on a look-up, a search or a link (2026-11-21) -----------------------------------
#
# BUGS.md S2 and W4: the gate reads "Submit" and "Apply" as changes, so a search
# form's Submit (Readings' Advanced Search) and an "APPLY NOW" link that only
# opens a programme's page (FCCU) got final screens on a look-up. Raham chose to
# fix both (2026-11-21). Deny by default: only on a goal that does nothing, and
# only for a plain link on this website, or a Submit on a form that holds no
# person, card or file and whose filled boxes are all what to look for.

#: What the press is in: a plain link, a form, or neither.
_LOOKS_JS = """e => {
  const form = e.form || e.closest('form');
  const a = e.closest('a');
  if (a && !form) {
    const raw = (a.getAttribute('href') || '').trim();
    return {kind: 'link', href: a.href || '', script: !raw || /^(javascript:|#)/i.test(raw)
            || a.hasAttribute('onclick') || e.hasAttribute('onclick')};
  }
  if (!form) return {kind: 'none'};
  const boxes = [...form.querySelectorAll('input, select, textarea')]
    .filter(b => !['hidden', 'submit', 'button', 'reset', 'image'].includes((b.type || '').toLowerCase()));
  const said = b => [b.name, b.id, b.placeholder, b.getAttribute('aria-label'),
                     b.labels ? [...b.labels].map(l => l.innerText).join(' ') : ''].join(' ');
  return {kind: 'form', method: (form.getAttribute('method') || 'get').toLowerCase(),
          boxes: boxes.map(b => ({type: (b.type || '').toLowerCase(), said: said(b),
            filled: (b.type === 'checkbox' || b.type === 'radio') ? b.checked : Boolean(b.value)}))};
}"""

#: Box types a search never has.
_NOT_SEARCH_TYPES = {"password", "file", "email", "tel"}


async def only_looks(page: Page, elements: list[Element], move: "Move", goal: str,
                     spec: "task_spec.TaskSpec | None" = None) -> bool:
    """Whether a press whose words say it would change something only looks,
    on a goal that only looks (2026-11-21): a Submit that asks a search form for
    results, or a plain link to another page of this website."""
    if move.changes or not move.operations:
        return False
    # A search form is a look on any goal (2026-11-22: Readings' Advanced Search
    # "Submit" got a final screen on an order); a link, only on a look-up.
    doing = task_spec.doing(spec, goal)
    here = urlsplit(page.url)
    for operation in move.operations:
        if operation.kind != "click":
            return False
        element_id = fresh_id(elements, operation)
        if element_id is None:
            return False
        try:
            what = await resolve(page, elements, element_id).evaluate(_LOOKS_JS, timeout=2000)
        except PlaywrightError:
            return False
        if what.get("kind") == "link":
            if doing:
                return False
            goes = urlsplit(what.get("href") or "")
            # Another website's page too (2026-11-22, W4): FCCU's "APPLY NOW"
            # opens its application site; opening a page is reading, on a goal
            # that only looks. What is pressed there still goes through the gate.
            if (what.get("script") or goes.scheme not in ("http", "https")
                    or (goes.netloc, goes.path, goes.query) == (here.netloc, here.path, here.query)):
                return False
            continue
        if what.get("kind") != "form":
            return False
        label = re.sub(rf"^{safety.ICON_NAMES}\s+", "", (operation.target.label or "").strip())
        if not safety.LOOK_BUTTON.match(" ".join(label.split()).strip(" .!")):
            return False
        boxes = what.get("boxes") or []
        if any(b.get("type") in _NOT_SEARCH_TYPES or safety.NOT_A_SEARCH_BOX.search(b.get("said") or "")
               for b in boxes):
            return False
        filled = [b for b in boxes if b.get("filled")]
        if not filled:
            return False
        if what.get("method") != "get" and not all(
                safety.SEARCH_BOX.search(b.get("said") or "") for b in filled):
            return False
    return True


# --- a press that only moves a purchase on (2026-11-17) ---------------------------
#
# A shop has three presses on the way to one order: "Buy Now" (the product's
# page), "Proceed to checkout" (the cart), and "Place order" (the last). Only
# the last one orders. Giving each a final screen asked the person to say yes
# three times to one order, so the first two, which only open the next page,
# run as checklist lines. Deny by default: the words must be exactly a
# stepping press's, no committing word may be in them, and the page must not
# say it would order at once.

#: What the press's own dialog holds (`only_chooses`).
_CHOOSES_JS = r"""e => {
  const box = e.closest('[role=dialog], [role=alertdialog], [aria-modal=true], dialog, .el-dialog, .modal');
  if (!box) return null;
  const radios = [...box.querySelectorAll('[role=radio], input[type=radio]')]
    .filter(r => !(r.matches('input') && r.closest('[role=radio]')));
  const ticked = radios.filter(r => r.getAttribute('aria-checked') === 'true'
    || (r.matches('input') && r.checked) || !!(r.querySelector && r.querySelector('input:checked')));
  const typing = [...box.querySelectorAll('input:not([type]), input[type=text], input[type=email], '
    + 'input[type=tel], input[type=number], input[type=password], textarea')]
    .filter(i => !i.readOnly && !i.disabled && i.getClientRects().length > 0);
  return {radios: radios.length, ticked: ticked.length, typing: typing.length,
          text: (box.innerText || '').slice(0, 2000)};
}"""

#: A press that leaves for paying ("Proceed to Payment"), not one that only
#: opens a checkout ("Buy Now", which `only_moves_on` lets through; 2026-11-22).
LEAVES_FOR_PAYING = re.compile(r"\b(pay|payment)\b", re.IGNORECASE)
#: A press that confirms a choice made in a dialog (`only_chooses`).
CHOICE_BUTTON = re.compile(r"^(confirm|ok|okay|done|select|choose|continue|next|apply)$", re.I)
#: Words in a dialog that make its Confirm more than a choice.
NOT_ONLY_A_CHOICE = re.compile(
    r"\b(pay|payment|purchase|place (?:your )?order|delete|remove|cancel (?:your |the )?"
    r"(?:booking|order|ticket)|refund|submit|sign up|register|password|card number)\b", re.I)


async def only_chooses(page: Page, elements: list[Element], move: "Move") -> bool:
    """Whether a press whose words commit only confirms a choice made in an
    open dialog, so it gets no final screen of its own (2026-11-22).

    Pakistan Railways: after "Booking" the site asks "Select Seat Type" in a
    dialog of radio buttons, and its Confirm (`backSeatPage`, read from the
    site's own code) checks the buyer, keeps the class and opens `/booking`;
    no order is made. The final screen SIMBA put before it said "This makes
    a change there", which it does not. Believed only for one click on a
    Confirm/OK/Select/Continue inside a dialog that holds two or more choices
    with one ticked, no box to type in, and no words of paying, ordering,
    deleting or signing up. The press that books keeps its final screen."""
    if move.changes or len(move.operations) != 1:
        return False
    operation = move.operations[0]
    label = " ".join((operation.target.label or "").split()).strip(" .!")
    if operation.kind != "click" or not CHOICE_BUTTON.match(label):
        return False
    element_id = fresh_id(elements, operation)
    if element_id is None:
        return False
    try:
        what = await resolve(page, elements, element_id).evaluate(_CHOOSES_JS, timeout=2000)
    except PlaywrightError:
        return False
    return bool(what) and what["radios"] >= 2 and what["ticked"] == 1 and what["typing"] == 0 \
        and not NOT_ONLY_A_CHOICE.search(what["text"]) and not PAY_WORDS.search(what["text"])


async def only_moves_on(page: Page, elements: list[Element], move: "Move") -> bool:
    """Whether a press whose words say it would change something only moves a
    purchase on, so it gets no final screen of its own and the press that does
    order gets the only one (2026-11-17).

    Believed only when every operation is a click with a stepping label, the
    page asks for no card or bank details, and nothing on it (its buttons,
    its text) is a one-click or an order-now offer. Anything else keeps its
    final screen."""
    if move.changes or not move.operations:
        return False
    if not all(o.kind == "click" and is_stepping(o.target.label or "") for o in move.operations):
        return False
    # Words of paying in the press itself ("Proceed to Payment", 2026-11-22):
    # it leaves the site's summary for paying, and the summary is where the
    # person decides. Its final screen shows that summary.
    if any(LEAVES_FOR_PAYING.search(o.target.label or "") for o in move.operations):
        return False
    if await page_asks_for_payment(page, elements):
        return False
    # What is shown, not what the page keeps hidden: Readings holds a
    # "Place Order" button in a drawer that its Buy Now opens (2026-11-17).
    say = [e.label or "" for e in elements]
    try:
        say.extend(await page.evaluate(
            "() => [...document.querySelectorAll('button,a,input[type=submit],[role=button]')]"
            ".filter(e => e.getClientRects().length > 0)"
            ".map(e => (e.innerText || e.value || e.getAttribute('aria-label') || '').trim())"))
        text = await page.evaluate("() => document.body ? document.body.innerText : ''")
    except PlaywrightError:
        return False
    return not (any(ONE_CLICK_WORDS.search(t) for t in say) or ONE_CLICK_TEXT.search(text or ""))


def read_final(content: Content, read: FinalRead) -> str | None:
    """One final-screen detail, as the page states it now, or None."""
    if read.fixed is not None:
        return read.fixed
    if read.row:
        value = None
        for table in content.tables:
            for row in table.rows:
                if all(row.get(header) == wanted for header, wanted in read.row):
                    value = row.get(read.reads)
                    break
            if value:
                break
    else:
        value = content.value_for(read.reads)
    if not value or not value.strip():
        return None
    return read.plain(value.strip()) if read.plain else value.strip()


#: How many times a final screen is shown again because the page changed
#: between it and "Do it", before the run stops (2026-11-24).
MOST_REVIEWS = 3


async def review_text(page: Page) -> str:
    """The text a review reads: the open dialog's when one is on top, without
    its choices that are not ticked; else the page's (`_REVIEW_TEXT_JS`)."""
    try:
        return await page.evaluate(_REVIEW_TEXT_JS) or ""
    except PlaywrightError:
        return ""


async def review_details(page: Page, planner: object, task: "Task", run: "_Run",
                         move: "Move", first: list[Detail], live: bool) -> list[Detail]:
    """A final screen's lines, read from the page as it is now: what the plan
    wrote (`first`), what the person chose and gave in this run, the page's
    own amounts on a live site, what is being ordered, and which choices the
    page states. Read again for each showing of the screen."""
    # What the person chose and gave in this run (2026-11-17), then the
    # page's own amounts.
    details = first + run.facts
    if live and not move.final:
        # Nobody wrote which details matter: the page's own amounts.
        said = {_amount_key(d.value) for d in details}
        details = details + [d for d in await amounts_on_page(page, goal=task.goal)
                             if _amount_key(d.value) not in said
                             or _names_the_goal(d.label, task.goal)]
    # What is being ordered, by the name its own page gave it, when nothing
    # in the review names it yet (2026-11-22, Readings).
    item = getattr(planner, "item_name", None)
    if item and not any(_names_the_goal(f"{d.label} {d.value}", item) for d in details):
        details = [Detail(label=voice.FACT_ITEM, value=item)] + details
    # What the person chose, checked against what the site's page now says
    # (2026-11-22): a review that only repeats the choices cannot catch a site
    # that changed the class or the fare on the way.
    return details + await checked_on_page(page, run.facts)


#: A way of paying, as a checkout's choice names it.
PAYING_WITH = re.compile(r"\b(cash on delivery|cod\b|pay on delivery|card|credit|debit|bank transfer|"
                         r"easypaisa|jazzcash|wallet|pay at)", re.IGNORECASE)
# A charge, by its own label: never "Cash On Delivery Rs.465", a way of paying
# that states the order's total (live Readings, 2026-11-25).
_DELIVERY_LINE = re.compile(r"\b(shipping(?:\s+(?:charges?|fee|cost))?|delivery\s+(?:charges?|fee|cost))"
                            r"\s*[:\-\u2013]?\s*(?P<amount>" + contract.MONEY.pattern + r")",
                            re.IGNORECASE)


async def order_lines(page: Page, details: list[Detail],
                      elements: list[Element]) -> list[Detail]:
    """What a final screen for an order must also say, read off the site's own
    page (2026-11-25, the live Readings order: the screen said the item and the
    total, not how many, how it is paid or what delivery costs): the quantity
    the page holds, the way of paying the page has chosen, and its delivery
    charge. Only what the page states, once each, and only lines not there
    already."""
    have = {(d.label or "").strip().lower() for d in details}
    text = await review_text(page)
    lines: list[Detail] = []
    held = {e.value.strip() for e in elements
            if QUANTITY_WORDS.search(e.label or "") and (e.value or "").strip().isdigit()}
    said = {m.group(1) for m in re.finditer(r"\b(?:qty|quantity)\s*[:=]?\s*(\d{1,3})\b", text,
                                            re.IGNORECASE)}
    counts = held or said
    if len(counts) == 1 and "quantity" not in have:
        lines.append(Detail(label="Quantity", value=next(iter(counts))))
    paying = [words for words in await selected_on_page(page) if PAYING_WITH.search(words)]
    if paying and voice.FACT_PAYING.lower() not in have:
        lines.append(Detail(label=voice.FACT_PAYING, value=paying[0]))
    delivery = _DELIVERY_LINE.search(text)
    if delivery and "delivery" not in have:
        lines.append(Detail(label="Delivery", value=delivery.group("amount").strip()))
    return lines


async def agreement(page: Page, move: "Move", facts: list[Detail],
                    shown: list[Detail] | None,
                    item: str | None = None) -> contract.ActionContract:
    """What a final screen is about, read from the page now (2026-11-24): the
    website, the button the move presses (its words and the browser's own
    identity for it), the amounts and the person's choices the page states.
    With `shown`, the screen's own lines: only the amounts it showed that the
    page states are kept, so a carousel's prices are not part of the yes."""
    text = await review_text(page)
    elements, _, _ = await perceive(page)
    click = next((o for o in move.operations if o.kind == "click"), None)
    target = safety._element_for(click, elements) if click is not None else None
    on_page = contract.amounts_in(text)
    amounts = (on_page & contract.amounts_in(" ".join(d.value for d in shown))
               if shown is not None else on_page)
    chosen = [f for f in facts if CHECKED_LABELS.match(f.label.strip())
              and not f.value.lower().startswith("from ") and _on_page(f.value, text)]
    # The transaction's own total, the item by name, and what the press would
    # really do (2026-11-25, the independent review, C and D): an amount left
    # on the page elsewhere is not the total, and a button with the same
    # words in another form is not the one agreed to.
    node = target.backend_node_id if target is not None else None
    return contract.ActionContract(
        host=urlsplit(page.url).hostname or "",
        target=(target.label or "") if target is not None else None,
        node=node,
        amounts=amounts, choices=frozenset((f.label, f.value) for f in chosen),
        total=contract.total_of(text),
        item=item if item and contract.names_item(text, item) else None,
        effect=await target_effect(page, node))


_EFFECT_JS = r"""function () {
  const e = this, f = e.form || (e.closest ? e.closest('form') : null);
  const attr = (n) => (e.getAttribute && e.getAttribute(n)) || '';
  return [
    (e.tagName || '').toLowerCase(), attr('type').toLowerCase(),
    (attr('formmethod') || (f && f.getAttribute('method')) || '').toLowerCase(),
    attr('formaction') || (f && f.getAttribute('action')) || attr('href') || '',
    (f && (f.id || f.getAttribute('name'))) || '',
    attr('onclick') ? 'onclick:' + attr('onclick').replace(/\s+/g, ' ').trim() : '',
  ];
}"""


async def target_effect(page: Page, node: int | None) -> tuple[str, ...] | None:
    """What a press on the element the browser knows as `node` would do, read
    from the element and its form: tag, type, method, where it sends, which
    form, its own handler. Nothing is pressed. None when it cannot be read."""
    if node is None or node < 0:
        return None
    try:
        session = await page.context.new_cdp_session(page)
    except PlaywrightError:
        return None
    try:
        resolved = await session.send("DOM.resolveNode", {"backendNodeId": node})
        result = await session.send("Runtime.callFunctionOn", {
            "objectId": resolved["object"]["objectId"],
            "functionDeclaration": _EFFECT_JS, "returnByValue": True})
        value = result.get("result", {}).get("value")
        return tuple(str(v) for v in value) if isinstance(value, list) else None
    except Exception:  # noqa: BLE001 - a node gone or a page navigating: unread
        return None
    finally:
        try:
            await session.detach()
        except Exception:  # noqa: BLE001
            pass


_SELECTED_JS = r"""() => {
  const shown = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const dialogs = [...document.querySelectorAll(
    '[role=dialog], [role=alertdialog], [aria-modal=true], dialog[open], .el-dialog, .modal.show')]
    .filter(shown).filter(d => (d.innerText || '').trim().length > 0);
  const scope = dialogs.length ? dialogs[dialogs.length - 1] : document;
  const out = [];
  const words = (e) => ((e && (e.innerText || e.textContent)) || '').replace(/\s+/g, ' ').trim();
  for (const box of scope.querySelectorAll('input[type=radio]:checked')) {
    const label = box.labels && box.labels[0] ? words(box.labels[0])
      : words(box.closest('label') || box.parentElement);
    if (label) out.push(label);
  }
  for (const list of scope.querySelectorAll('select')) {
    const o = list.options[list.selectedIndex];
    if (o && list.selectedIndex > 0) out.push(words(o));
  }
  for (const e of scope.querySelectorAll('[role=radio][aria-checked=true], [role=option][aria-selected=true]')) {
    out.push(words(e));
  }
  return out.filter(t => t && t.length <= 80);
}"""


async def selected_on_page(page: Page) -> list[str]:
    """What the page has chosen, in its own words: ticked radios, a list's
    chosen option, an option marked selected — in the open dialog when one is
    on top (2026-11-25, the independent review, B). Read, never pressed."""
    try:
        return list(await page.evaluate(_SELECTED_JS) or [])
    except PlaywrightError:
        return []


def final_screen(move: "Move", content: Content) -> "tuple[Move, list[Detail]] | None":
    """The final screen for a move that changes something: its sentence, its
    details read from the page, and its two answers. None when the page does
    not state a detail the screen has to show: then nothing is done."""
    label = pressed(move)
    reads = move.final or (FinalRead(voice.WHAT_I_PRESS, fixed=label),)
    details: list[Detail] = []
    for read in reads:
        value = read_final(content, read)
        if value is None:
            return None
        details.append(Detail(label=read.name, value=value))
    instruction = move.instruction if move.final else voice.final_press(label)
    answers = voice.final_actions(*(move.final_answers or ()))
    shown = replace(move, instruction=instruction, detail=voice.FINAL_WAITS, fields=[],
                    actions=answers, changes=True, safe=False, kind="confirm")
    return shown, details


class Planner(Protocol):
    calls_made: int

    async def next_move(
        self, elements: list[Element], history: list[str], setback: str | None
    ) -> Move | None:
        """The next Move, or None when there is nothing left to do."""
        ...


@dataclass(frozen=True)
class Task:
    goal: str
    estimated_steps: int
    # When the page says the task is done. Checked before every move, so a run
    # stops as soon as it holds, and once more at the end.
    success: Expectation | None = None
    # What the task is about: the values its goal names, which must hold for
    # the run to finish, and the values it asks for, which are read and shown.
    #
    # Required, and keyword-only. `About()` is a legitimate answer — a task
    # that changes something rather than finding something out, which is most
    # of them — but it has to be written, so that leaving it out is a
    # TypeError rather than a task that silently checks and shows nothing.
    about: About = field(kw_only=True)
    # The closing screen's one plain sentence, built from what the run found
    # (`found`, by the names the task shows them under), what the site said
    # back (`seen`, by the page's own labels), and the results whole (`rows`,
    # a dict per table row by the same names as `found`, repeats kept). None
    # means no sentence. Only ever from those values: `voice.explain_*`.
    explain: ("Callable[[dict[str, list[str]], dict[str, list[str]], "
              "list[dict[str, str]]], str | None] | None") = field(default=None, kw_only=True)
    # Above the results on the closing screen: what they are for, from what
    # the person asked and agreed (2026-10-14). None: no heading.
    heading: str | None = field(default=None, kw_only=True)
    # The closing screen's last line: what was done and what was not
    # (2026-10-16). A sentence, or built like `explain` from what the site
    # said back — "You are registered for CS-401 section 001." None: no line.
    scope: ("str | Callable[[dict[str, list[str]], dict[str, list[str]], "
            "list[dict[str, str]]], str | None] | None") = field(default=None, kw_only=True)
    # For a task that changes something: what the site shows once it has
    # (2026-10-16). The task is completed only with it on the page, and it is
    # quoted on the closing screen. None: a task that only reads.
    confirms: "Confirmation | None" = field(default=None, kw_only=True)
    # The goal as the model read it once, before the run (2026-11-26,
    # `task_spec.py`). None for a written plan, a tile or a test: their goal is
    # read by keywords, as before.
    spec: "task_spec.TaskSpec | None" = field(default=None, kw_only=True)


class Brief(Protocol):
    """What a person asked for, and whatever it still needs them to say.

    A goal rarely names everything a task needs: "trains to Rawalpindi
    tomorrow" does not say where from. A brief holds what was understood,
    asks for the rest one question at a time, and when nothing is missing
    says what the task is and who plans it (`details.py`).
    """

    goal: str
    estimated_steps: int
    #: Why the asking was abandoned, once it has been.
    gave_up: str | None

    def question(self) -> "Move | None":
        """The next thing to ask, or None when nothing is missing."""
        ...

    def answered(self, action_id: str, input_values: dict[str, str]) -> None: ...

    # Optional: `async def prepare(self, page) -> None`, called once the site
    # is open and before the first question, for a brief that checks answers
    # against what the site offers. It reads; it never acts.

    def settle(self) -> "tuple[Planner, Task]":
        """The planner and the task, now that every detail is known."""
        ...


#: The steps one task may take (presented or done by itself). 12 until
#: 2026-11-25: a live Readings order that had to search twice (the site
#: spells it "Gitnajali") and found a copy already in the cart ran out at
#: 13, one press from its final screen. The planner's own guards (three
#: moves that change nothing, the same press a third time) still stop a run
#: that goes nowhere long before this.
MAX_STEPS = 20


def is_answer(move: "Move", action_id: object) -> bool:
    """Whether a response to a question answers it, rather than stopping."""
    return action_id != voice.CANCEL_ID and any(a.id == action_id for a in move.actions)


def kind_of(move: "Move") -> str:
    """What a step is about, for the icon beside it (2026-10-07).

    A planner that knows says so (`Move.kind`): the trip planner knows a
    station from a date. Otherwise it is read off what the step does, which
    every planner's moves have — the hardcoded plans, the LLM's and replay's:
    typing is "type", picking from a list is "choose", following a link is
    "read" (it opens something to look at), and pressing anything else is
    "confirm". A question is "type" when it has a box and "choose" when it
    has only buttons.
    """
    if move.kind is not None:
        return move.kind
    if move.question:
        return "type" if any(not f.value for f in move.fields) else "choose"
    operation = move.operations[0] if move.operations else None
    if operation is None:
        return "confirm"
    if operation.kind in ("fill", "type"):
        return "type"
    if operation.kind == "select" or operation.target.role == "option":
        return "choose"
    if operation.target.role == "link":
        return "read"
    return "confirm"


def caption_for(move: "Move") -> str:
    """Plain words for what is about to happen. Never the value being typed."""
    operation = move.operations[0] if move.operations else None
    if operation is None:
        return move.instruction
    return voice.caption(
        operation.kind, operation.target.label or "this", operation.value or ""
    )


#: What counts as a password box in a picture of the page.
PASSWORD_BOXES = ("input[type=password], input[autocomplete=current-password], "
                  "input[autocomplete=new-password], input[autocomplete^=cc-]")
#: What a password box is painted over with. Solid, and the same in both themes.
MASK_COLOUR = "#8c7a66"


#: The longest the closing picture may take before it is given up on.
PROOF_DEADLINE_S = 8.0

#: Where on the page each thing read is: the smallest element whose whole
#: text is the value, or its table row, in the page's own coordinates. A
#: sentence quoted from a paragraph (`within`) is the smallest element that
#: holds it.
RINGS_JS = """(targets) => {
  const shown = [...document.querySelectorAll('body *')].filter(e => {
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
  });
  const text = (e) => (e.innerText || '').trim().replace(/\\s+/g, ' ');
  return targets.map(([want, row, within]) => {
    const has = (e) => within ? text(e).includes(want) : text(e) === want;
    const exact = shown.filter(e => has(e) && ![...e.children].some(has));
    const el = exact[0];
    if (!el) return null;
    const box = (row && el.closest('tr')) || el;
    const r = box.getBoundingClientRect();
    // Hidden behind something else where it is now — a header that stays at
    // the top while the page scrolls (Readings signed in, 2026-11-21).
    const cx = r.left + r.width / 2, cy = r.top + Math.min(r.height / 2, 10);
    const top = (cx >= 0 && cy >= 0 && cx < innerWidth && cy < innerHeight)
      ? document.elementFromPoint(cx, cy) : null;
    const covered = Boolean(top && !box.contains(top) && !top.contains(box));
    return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, covered};
  });
}"""

#: Room above the first ring when the page is scrolled for the closing picture:
#: enough for a header that stays at the top (Readings' is about 90px).
PROOF_ROOM = 160

#: Two frames, so the picture is of the page scrolled; never longer than 400 ms
#: (a window put away draws no frames).
TWO_FRAMES_JS = """() => new Promise(done => {
  const stop = setTimeout(done, 400);
  requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(stop); done(); }));
})"""


#: Every sentence of the page's visible text, as the page writes it.
SENTENCES_JS = """() => (document.body.innerText || '')
  .split(/\\n+/).flatMap(line => line.split(/(?<=[.!?])\\s+/))
  .map(s => s.trim().replace(/\\s+/g, ' ')).filter(Boolean)"""


async def site_sentence(page: Page, words: str) -> str | None:
    """The page's own sentence holding these words, exactly as it wrote it,
    or None when the page does not say them (2026-10-16)."""
    try:
        sentences = await page.evaluate(SENTENCES_JS)
    except PlaywrightError:
        return None
    wanted = words.casefold()
    return next((s for s in sentences if wanted in s.casefold()), None)


#: The longest a picture of the page may take before it is dropped
#: (2026-10-15). The picture is optional; the person's answer is not.
PREVIEW_DEADLINE_S = 5.0
#: The `error` code for a picture that was dropped, late or failed.
PREVIEW_LATE = "PREVIEW_LATE"


async def send_preview(page: Page, connection: Connection, move: "Move | None") -> None:
    """Answer trust.requested: a picture of the real page, and what is next.

    The site view is covered rather than hidden precisely so this works — a
    view Chromium believes is invisible stops repainting and the capture
    times out about half the time (CLAUDE.md, architecture constraints).
    """
    highlight = Highlight(x=0, y=0, w=0, h=0)
    caption = voice.PREVIEW_CAPTION

    if move is not None and move.operations:
        caption = caption_for(move)
        elements, _, _ = await perceive(page)
        operation = move.operations[0]
        element_id = fresh_id(elements, operation)
        if element_id is not None and any(e.id == element_id for e in elements):
            try:
                box = await resolve(page, elements, element_id).bounding_box()
            except PlaywrightError:
                box = None
            if box:
                highlight = Highlight(
                    x=int(box["x"]), y=int(box["y"]),
                    w=int(box["width"]), h=int(box["height"]),
                )

    try:
        # Every password box is painted over before the picture leaves the
        # backend (2026-10-07). The overlay shows this picture when the
        # person asks "What are you doing?", and a password is never on it —
        # not as dots, whose count says its length, and not as text if a site
        # has a "show password" switch that turns the box into an ordinary
        # one: those are matched by what they autocomplete.
        shot = await capture_site(page, mask=PASSWORD_BOXES, mask_colour=MASK_COLOUR)
    except PlaywrightError as error:
        await connection.send(
            "error",
            ErrorPayload(code="PREVIEW_FAILED", message=str(error).splitlines()[0]),
        )
        return

    await connection.send(
        "page.preview",
        PagePreview(
            screenshot=base64.b64encode(shot).decode("ascii"),
            highlight=highlight,
            caption=caption,
        ),
    )


# --- saved sign-in details ---------------------------------------------------


def sign_in_fields(move: "Move") -> tuple[StepField | None, StepField | None]:
    """The step's username and password fields, if it asks for a password.

    The password is the field of type password. The username is the one other
    text field beside it, when there is exactly one; a step that asks for more
    than that is not a plain sign-in, and only its password is saved."""
    password = next((f for f in move.fields if f.type == "password"), None)
    if password is None:
        return None, None
    others = [f for f in move.fields if f is not password and f.type == "text"]
    return (others[0] if len(others) == 1 else None), password


# --- making an account (2026-11-14) -----------------------------------------

#: A box that asks for the same password again.
CONFIRM_PASSWORD = re.compile(r"\b(confirm|re-?enter|re-?type|repeat|again|verify)\b", re.IGNORECASE)

#: A box to agree to a website's terms: by its words. Ticking it is the
#: person's own choice (`voice.AGREE_TERMS`).
AGREE_WORDS = re.compile(r"\b(agree|accept|consent|i have read)\b", re.IGNORECASE)
TERMS_WORDS = re.compile(
    r"\b(terms|conditions|privacy policy|user agreement|policy|eula)\b", re.IGNORECASE)


def agrees_to_terms(move: "Move") -> bool:
    """Whether a move ticks or presses agreement to the website's terms."""
    for operation in move.operations:
        if operation.kind not in ("click", "select"):
            continue
        label = operation.target.label or ""
        if not TERMS_WORDS.search(label):
            continue
        if AGREE_WORDS.search(label) or operation.target.role == "checkbox":
            return True
    return False


#: A password box for a *new* password, by its words.
NEW_PASSWORD = re.compile(
    r"\b(create|new|choose|set|confirm|repeat|re-?enter|retype|again|verify)\b", re.IGNORECASE)
#: A box for the name an account is known by.
IDENTITY_LABEL = re.compile(r"e-?mail|user ?name|login|log-in|mobile|phone", re.IGNORECASE)


def asks_new_password(move: "Move", elements: list[Element]) -> bool:
    """A step asking for a new password: its box says so, or the page asks
    for the password twice (a sign-up form). A sign-in page has one box."""
    password = sign_in_fields(move)[1]
    if password is None:
        return False
    if NEW_PASSWORD.search(password.label or ""):
        return True
    return sum(1 for element in elements if element.is_password) >= 2


#: What a made password is made of: no quotes, no spaces, nothing a site's
#: rules commonly refuse, and no letters easily mistaken for each other.
_LOWER = "abcdefghijkmnpqrstuvwxyz"
_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_DIGITS = "23456789"
_SYMBOLS = "!@#$%*-_+=?"


def make_password(length: int = 18) -> str:
    """A strong password, with at least one of each kind of character most
    sites ask for. From `secrets`, never logged."""
    pool = _LOWER + _UPPER + _DIGITS + _SYMBOLS
    chosen = [secrets.choice(group) for group in (_LOWER, _UPPER, _DIGITS, _SYMBOLS)]
    chosen += [secrets.choice(pool) for _ in range(length - len(chosen))]
    secrets.SystemRandom().shuffle(chosen)
    return "".join(chosen)


#: A page saying the website has sent an email with a link to press.
EMAIL_SENT = re.compile(
    r"\b(check|verify|confirm) your (e-?mail|inbox)\b|"
    r"\b(sent|emailed) (you )?(an? )?(verification|confirmation|activation) (link|e-?mail)\b|"
    r"\bverification link\b", re.IGNORECASE)


def with_saved_details(move: "Move", saved: Credentials | None, can_save: bool) -> "Move":
    """The step as the person sees it, given what is saved for this site.

    Saved: the sign-in fields are gone — the backend types them — the detail
    line says so, and there is a way to forget them. Not saved: the step asks
    as it always did, with a second button that keeps the password. A step
    that asks for no password is returned unchanged."""
    username, password = sign_in_fields(move)
    if password is None:
        return move
    primary, *rest = move.actions
    stop = [a for a in rest if a.id == voice.CANCEL_ID]
    if saved is not None:
        return replace(
            move,
            detail=voice.USING_SAVED,
            fields=[f for f in move.fields if f is not password and f is not username],
            actions=[primary, StepAction(id=voice.FORGET_ID, label=voice.FORGET,
                                         kind="primary"), *stop],
        )
    if not can_save:
        return move
    return replace(move, actions=[
        primary, StepAction(id=voice.REMEMBER_ID, label=voice.remember(primary.label),
                            kind="primary"), *stop])


def saved_answers(move: "Move", saved: Credentials) -> dict[str, str]:
    """What the saved details answer, keyed the way the step's fields are."""
    username, password = sign_in_fields(move)
    answers = {password.id: saved.password} if password is not None else {}
    if username is not None and saved.username:
        answers[username.id] = saved.username
    return answers


def answers_to_save(move: "Move", input_values: dict[str, str]) -> Credentials | None:
    """The details the person just typed, to keep — or None if no password."""
    username, password = sign_in_fields(move)
    if password is None or not input_values.get(password.id):
        return None
    return Credentials(input_values.get(username.id, "") if username else "",
                       input_values[password.id])


#: A button for one of several saved accounts on a website (2026-11-18).
ACCOUNT_ID_PREFIX = "account:"

#: How often a run waiting on a put-away window looks again, in seconds.
WINDOW_POLL_S = 0.5

#: What a run did, and how long each part took, in `logs/backend.log`
#: (`app.log_runs`). Never a value the person typed.
log = logging.getLogger("simba.run")

#: How long a website has to open before SIMBA goes on without its `load` event,
#: or, with nothing there, says it could not (2026-11-16).
OPEN_TIMEOUT_MS = 30_000


def _host(address: str) -> str:
    """A website's host, as a person reads it: no "www."."""
    return urlsplit(address).netloc.lower().removeprefix("www.")


class StoppedWhileAway(Exception):
    """The person pressed stop on the step that said the window was back."""


#: How long a "checking your browser" page is given to pass by itself.
WALL_WAIT_S = 10
#: A wall is short: past this much text, the page is the website.
WALL_MOST_TEXT = 1500
#: A website turning programs away (2026-11-27): no way past it for SIMBA.
WALL_BLOCKED = re.compile(
    r"(access denied|you don.t have permission to access|sorry, you have been blocked|"
    r"request blocked|this request (?:was|has been) blocked|request unsuccessful|"
    r"error 1020|pardon our interruption|automated (?:access|queries|requests))", re.IGNORECASE)
#: A check in front of the website, which may pass by itself or be the person's.
WALL_CHECKING = re.compile(
    r"(just a moment|checking (?:your|if the site connection is) |verify(?:ing)? (?:that )?you are "
    r"(?:a )?human|are you a robot|attention required|ddos protection|"
    r"please (?:wait|stand by) while we verify|press (?:&|and) hold)", re.IGNORECASE)


async def page_wall(page: Page) -> str | None:
    """`checking`, `blocked`, or None when the page is the website."""
    try:
        seen = await page.evaluate(
            "() => [document.title || '', (document.body ? document.body.innerText : '')"
            ".slice(0, 4000)]")
    except Exception:  # noqa: BLE001 - a page that cannot be read is not a wall
        return None
    if not (isinstance(seen, list) and len(seen) == 2
            and all(isinstance(part, str) for part in seen)):
        return None
    title, text = seen[0], seen[1]
    if len(" ".join(text.split())) > WALL_MOST_TEXT:
        return None
    said = f"{title}\n{text}"
    if WALL_CHECKING.search(said):
        return "checking"
    if WALL_BLOCKED.search(said):
        return "blocked"
    return None


class _Run:
    """One task's conversation with the person: what is on screen, and the
    few things every part of a run says the same way."""

    def __init__(
        self,
        page: Page,
        connection: Connection,
        recorder: Recorder | None,
        rules: LevelRules | None,
        vault: Vault | None = None,
        window: Callable[[], Awaitable[str]] | None = None,
        auto: bool = False,
    ) -> None:
        self.page = page
        self.connection = connection
        #: Run the safe moves as a checklist rather than asking for each
        #: (2026-10-14). The app turns it on unless the person asked to be
        #: asked every time; a caller that does not say gets the old way.
        self.auto = auto
        #: Messages `poll` read that were not a pause: kept for the next wait.
        self.held: list[dict] = []
        #: Pictures of the page being taken, each in its own task, so that
        #: none stands between the person and their answer (2026-10-15).
        self.previews: set[asyncio.Task] = set()
        self.recorder = recorder
        self.rules = rules
        #: Saved sign-in details, or None to ask every time (`vault.py`).
        self.vault = vault
        #: The name an account is known by, typed in this run (an email, a
        #: user name): kept with a password SIMBA makes (2026-11-14).
        self.identity: str | None = None
        #: Whether the SIMBA window is "shown", "minimised" or "hidden"
        #: (`browser.window_watch`), or None where there is no window — the
        #: headless browser, and every test that does not give one.
        self.window = window
        self._can_save: bool | None = None
        #: A website where a helper could show SIMBA the task, offered on the
        #: stuck screen when the AI planner could not do it (2026-11-13, "AI
        #: first, then teach"). None: nothing is offered.
        self.teach_site: str | None = None
        self.started = time.monotonic()
        #: What the person chose and gave in this run, as the final screen
        #: shows it before anything is done (2026-11-17): "Chose: …", "Name:
        #: …", "Paying with: cash on delivery". Theirs to see, never a model's.
        self.facts: list[Detail] = []
        #: Of those, the ones the person gave as an answer to a question
        #: (2026-11-25): only these may change what the goal itself said.
        self.answered: list[Detail] = []
        #: The password given or made in this run, so a "confirm password" box
        #: on the same form gets the same one by itself (2026-11-17): a second
        #: strong password for the confirm box made Daewoo's sign-up say the two
        #: did not match. Never shown, logged or sent.
        self.password: str | None = None
        self.state: str | None = None
        #: The goal and the address the run opened (2026-11-28): a payment's
        #: receipt is named by the goal, and a card form must be on this
        #: website or a payment company's (`pay_page.card_page_problem`).
        self.goal: str = ""
        self.home: str | None = None
        #: The receipt kept just before Pay is pressed, as "pressed", and
        #: settled when the page says how it went (2026-11-28): a run that
        #: crashes or loses the page after the press leaves it in My bookings,
        #: saying to check before paying again.
        self.pending: str | None = None
        #: Checks handed to the person so far (2026-11-28): the first page's
        #: wall (`past_the_wall`) counts toward the loop's `MOST_CHECKS`, so a
        #: check that stays is handed over twice in all, not three times.
        self.checks = 0
        #: How many things have been put on screen: steps and questions both.
        self.shown = 0
        #: How many were said there would be, in `task.started`. Read once and
        #: kept: a count that moves while the person is answering is worse
        #: than one that is approximate, and on 2026-09-30 it moved twice in
        #: one run — 1 of 7, then 2 of 5, because the questions counted the
        #: one on screen and the steps then counted none of them.
        self.total = 0

    @property
    def can_save(self) -> bool:
        """Whether a password can be kept on this machine. Asked once."""
        if self._can_save is None:
            self._can_save = self.vault is not None and self.vault.available
        return self._can_save

    def saved(self) -> Credentials | None:
        return self.vault.get(self.page.url) if self.can_save else None

    async def set_state(self, state: str) -> None:
        # Exactly one state is active at a time, so don't re-announce it.
        if state != self.state:
            self.state = state
            await self.connection.send("state.changed", StateChanged(state=state))

    async def adapt(self, decision: Decision | None) -> None:
        """Every decision is written down; only a change is sent."""
        if decision is None:
            return
        if self.recorder is not None:
            self.recorder.note_decision(decision)
        if decision.send:
            await self.connection.send("load.updated", decision.load())

    async def ready(self, *, goal: str, findings: list[Finding], view: PageView) -> None:
        """Wait, rather than act, while the window is put away.

        A minimised window paints about once a second, and an action there
        waits for a page that never settles: on 2026-10-05 that ended two
        demo clips "I'm stuck" (EVALUATION.md, 2026-10-05d). So nothing is
        done while the window is minimised or hidden — no failure, no retry,
        no stuck screen. When it comes back the person is told, in one line,
        that the run waited, and it goes on only when they say so. Raises
        `StoppedWhileAway` if they press stop instead.
        """
        if self.window is None:
            return
        away = await self.window()
        if away == "shown":
            return
        log.info("window %s: waiting before acting", away)
        went = time.monotonic()
        was = self.state
        while await self.window() != "shown":
            await asyncio.sleep(WINDOW_POLL_S)
        log.info("window shown again after %.1fs: asking to carry on", time.monotonic() - went)
        back = Move(instruction=voice.WINDOW_BACK, detail="", operations=[],
                    expect=Expectation(), fields=[], actions=voice.actions(voice.CARRY_ON),
                    question=True, kind="confirm")
        payload = await self.present(back, goal=goal, findings=findings, view=view)
        if payload.get("action_id") != voice.CONFIRM_ID:
            raise StoppedWhileAway
        await self.set_state(was or "acting")

    async def tick(self, move: "Move", *, findings: list[Finding],
                   coming: list[str] | None = None) -> int:
        """One line of the checklist: a move SIMBA does by itself. Shown, not
        asked; nothing waits for an answer, and nothing about the person is
        measured on it — no row for the estimator, nothing for the level
        rules, because there was no decision to measure."""
        self.shown += 1
        await self.connection.send(
            "step.presented",
            StepPresented(
                step_index=self.shown,
                step_total=max(self.total, self.shown),
                instruction=move.doing or move.instruction,
                detail="",
                fields=[],
                actions=[],
                requires_confirmation=False,
                findings=findings,
                step_kind=kind_of(move),
                stage=move.stage,
                coming=coming or [],
                worked_out_by=move.worked_out_by,
            ),
        )
        log.info("checklist line %d: %s", self.shown, kind_of(move))
        return self.shown

    async def pause_pressed(self) -> bool:
        """Whether the checklist's Pause has been pressed since last asked."""
        poll = getattr(self.connection, "poll", None)
        if poll is None:
            return False
        paused = False
        for message in await poll():
            if (message.get("type") == "step.response"
                    and message.get("payload", {}).get("action_id") == voice.PAUSE_ID):
                paused = True
            else:
                self.held.append(message)
        return paused

    async def give_up(self, reason: str, unconfirmed: bool = False) -> None:
        log.info("task ended stuck after %.1fs%s: %s", time.monotonic() - self.started,
                 ", not confirmed" if unconfirmed else "", (reason or "")[:120])
        await self.set_state("stuck")
        await self.connection.send(
            "help.requested",
            HelpRequested(
                reason=reason,
                suggestion=voice.AI_THEN_TEACH if self.teach_site else voice.HELP_SUGGESTION,
                unconfirmed=unconfirmed,
                teach_site=self.teach_site,
            ),
        )

    async def hand_over(self, reason: str, sentence: str | None = None,
                        kind: str | None = None) -> str:
        """The help-me step (2026-11-17; the bar and the whole page before):
        only the part of the real page the person must use is shown, zoomed
        and scrollable, with one plain sentence. They click or type straight
        into it. "done", "cancel", or "timeout". SIMBA reads nothing they
        type: it learns only whether the part is still there, or whether a
        box holds any characters at all (a count, never the text).

        Done is noticed by itself — the check goes, the box is filled, the
        page moves on — and the person can always say so ("I've done it").
        After two minutes of nothing the overlay asks "Still there?", and
        "Try again" starts the two minutes and the looking over.
        `sentence` is the words when the default for the kind does not fit."""
        if kind is None:
            kind = await helpme.kind_of_page(self.page) if reason in ("check", "payment")                 else "other"
        sentence = sentence or voice.help_sentence(kind)
        target = await helpme.find(self.page, kind)
        site = urlsplit(self.page.url).netloc
        log.info("help-me: %s (%s), on %s%s", kind, reason, site or "a page",
                 "" if target.has_part else ", no part found: the whole page")
        await self.set_state("waiting")

        # The overlay knows these kinds (CONTRACT.md); any other part of a page
        # (the seat picture, 2026-11-30) is sent as "other", with its sentence.
        shown_kind = kind if kind in HANDOVER_KINDS else "other"

        async def show(idle: bool) -> None:
            await self.connection.send("handover", HandOver(
                reason=reason, sentence=sentence, site=site, kind=shown_kind, idle=idle))

        await show(False)
        started = time.monotonic()
        scrolled = 0
        finished_polls = 0
        idle_said = False
        waited = time.monotonic()
        while True:
            try:
                message = await asyncio.wait_for(
                    self.connection.receive(("handover.done", "task.cancel")), HELP_POLL_S)
            except asyncio.TimeoutError:
                message = None
            if time.monotonic() - waited > HANDOVER_WAIT_S:
                return "timeout"
            if message is not None:
                if message.get("type") == "task.cancel":
                    return "cancel"
                action = (message.get("payload") or {}).get("action")
                if action == "again":
                    await show(False)
                    started, scrolled, finished_polls, idle_said = time.monotonic(), 0, 0, False
                    continue
                if action != "done":
                    return "cancel"
                break
            elapsed = time.monotonic() - started
            # The overlay lays the part out a moment after it is sent: scrolled
            # to the middle three times, then left to the person's own hand.
            if scrolled < 3 and elapsed > 1.0 + 1.5 * scrolled:
                await target.scroll()
                scrolled += 1
            if elapsed >= HELP_IDLE_S and not idle_said:
                idle_said = True
                await show(True)
            if target.has_part and elapsed > HELP_GRACE_S:
                if await target.finished(self.page):
                    finished_polls += 1
                    if finished_polls >= 2:
                        log.info("help-me: done by itself after %.0fs", elapsed)
                        break
                else:
                    finished_polls = 0
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=10_000)
        except PlaywrightError:
            pass
        log.info("handed back: %s", reason)
        return "done"

    async def after_payment(self, caveat: str = voice.PAID_CAVEAT,
                            said: str | None = None, context: str = "") -> None:
        """The person has paid, or says so, or SIMBA did after "pay now": what
        the page now says, in its own words — or that it does not say. `said`:
        the page's sentence when it was read already (a payment company's,
        in a frame). A payment the page confirms is kept in My bookings."""
        if said is None:
            _, after, _ = await perceive(self.page)
            said = done_words(after)
        if rail_checkout.on_railways(self.home) and not on_replica(self.page.url):
            # Pakistan Railways (2026-11-28): its own page that waited for the
            # payment was replaced by the payment company's, so the order is
            # read in My orders on the website itself, which decides.
            await asyncio.sleep(3)
            order = await rail_checkout.order_status(self.page)
            if order is not None and order.paid:
                said = voice.rail_order_said(order.number, order.state)
            elif order is not None and order.state in ("unpaid", "cancelled"):
                await self.give_up(voice.RAIL_ORDER_UNPAID, unconfirmed=True)
                return
        if said is None:
            await self.give_up(voice.PAYMENT_NOT_SEEN, unconfirmed=True)
            return
        self.keep_receipt(f"{said} {context}".strip())
        await self.connection.send("task.completed", TaskCompleted(
            summary=f"paid {self.page.url}",
            duration_ms=int((time.monotonic() - self.started) * 1000),
            steps_taken=self.shown, llm_calls=0, replayed=False, findings=[],
            heading=voice.PAID,
            caveat=caveat,
            confirmation=voice.site_says(said)))

    def keep_receipt(self, said: str, amounts: "list[Detail] | None" = None,
                     pressed: bool = False) -> None:
        """The payment in My bookings (2026-11-28): "pressed" just before the
        press (`pressed`), "paid" once the page says so. Never a card, a code
        or a personal detail (`bookings.BookingStore.add`). A receipt not kept
        is not a failed payment, so nothing here raises."""
        store = bookings.BookingStore()
        try:
            if pressed:
                self.pending = store.add(
                    self.goal, self.page.url,
                    [*self.facts, *(amounts or []),
                     Detail(label=voice.PAYMENT_LABEL, value=voice.PAYMENT_PRESSED)], None).id
                return
            if self.pending is not None:
                store.settle(self.pending, voice.PAYMENT_LABEL, voice.PAYMENT_PAID, said)
            else:
                store.add(self.goal, self.page.url,
                          [*self.facts, *(amounts or []),
                           Detail(label=voice.PAYMENT_LABEL, value=voice.PAYMENT_PAID)], said)
            self.pending = None
        except Exception as error:  # noqa: BLE001 - a receipt not kept is not a failure
            log.info("receipt not kept (%s)", type(error).__name__)

    def drop_receipt(self) -> None:
        """No payment went through (declined, or the form wanted more): the
        "pressed" receipt goes."""
        if self.pending is None:
            return
        try:
            bookings.BookingStore().remove(self.pending)
        except Exception as error:  # noqa: BLE001
            log.info("receipt not dropped (%s)", type(error).__name__)
        self.pending = None

    async def pay_by_hand(self, sentence: str | None = None,
                          caveat: str = voice.PAID_CAVEAT) -> None:
        """The page is the person's: they pay, SIMBA reads what it says after.
        Ends the run, one way or another."""
        handed = await self.hand_over("payment", sentence)
        if handed != "done":
            await self.connection.send("task.failed", TaskFailed(
                reason=voice.handed_back(handed), recoverable=True))
            return
        await self.after_payment(caveat)

    async def ask_card(self, *, goal: str, findings: list[Finding], view: PageView,
                       can_keep: bool) -> "tuple[payment.Card, bool] | str | None":
        """The card to pay with, asked once in protected boxes (2026-11-16).
        A `Card` and whether to keep it; `"myself"` when the person would type
        it themselves; None when the run has ended (they declined or stopped).
        What is typed here goes from the overlay to this process and into the
        page, nowhere else: not the model, not a log."""
        note: str | None = None
        for _ in range(4):
            asked = Move(
                instruction=voice.CARD_ASK, detail=voice.CARD_ASK_DETAIL, operations=[],
                expect=Expectation(), question=True, kind="type", note=note,
                fields=[
                    StepField(id="name", label=voice.CARD_NAME_LABEL, type="text", value=""),
                    StepField(id="number", label=voice.CARD_NUMBER_LABEL, type="password",
                              value=""),
                    StepField(id="expiry", label=voice.CARD_EXPIRY_LABEL, type="text",
                              value=""),
                    StepField(id="cvv", label=voice.CARD_CVV_LABEL, type="password", value=""),
                ],
                actions=[
                    StepAction(id=voice.USE_CARD_ID, label=voice.USE_CARD, kind="primary"),
                    *([StepAction(id=voice.KEEP_CARD_ID, label=voice.KEEP_CARD,
                                  kind="primary")] if can_keep else []),
                    *voice.card_other_ways(),
                ])
            payload = await self.present(asked, goal=goal, findings=findings, view=view)
            action = payload.get("action_id")
            if action == voice.MYSELF_ID:
                return "myself"
            if action == voice.DECLINE_ID:
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.NOTHING_CHANGED, recoverable=True))
                return None
            if action not in (voice.USE_CARD_ID, voice.KEEP_CARD_ID):
                await self.stopped()
                return None
            typed = payload.get("input_values") or {}
            try:
                card = payment.parse_card(typed.get("name", ""), typed.get("number", ""),
                                          typed.get("expiry", ""), typed.get("cvv", ""))
            except payment.CardError as error:
                note = voice.CARD_NOTES[error.reason]
                continue
            return card, action == voice.KEEP_CARD_ID
        await self.pay_by_hand()
        return None

    async def pay_with_help(self, *, goal: str, findings: list[Finding], view: PageView) -> None:
        """A page with a card form (2026-11-17): the person types the card
        themselves, in the help-me step, on the real page; nobody else sees
        it. Then the pay screen — the amount as the page states it, the
        website — and only on "Pay now" SIMBA presses the page's own Pay
        button. "Don't pay" ends the task and nothing was changed. A one-time
        code or a check is the person's again, in the same step. Ends the
        run, one way or another.

        Since 2026-11-28 the card form may be a payment company's frame
        (Stripe's test checkout): it must be this website's or a known
        payment company's, over https; its amount and its result are read in
        its frames (`pay_page`); a form that says something is missing after
        Pay goes back to the person, and is asked about again; a receipt is
        kept just before the press and settled after it."""
        host = urlsplit(self.page.url).netloc or "this website"
        fields = await payment.find_card_fields(self.page)
        if fields:
            where = pay_page.frame_of(self.page, fields[0].frame)
            bad = pay_page.card_page_problem(where, self.page.url, self.home)
            if bad is not None:
                log.info("pay: a card form on %s, not shown", bad)
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.card_page_not_trusted(bad), recoverable=False))
                return
        amounts = await self.payment_amounts(fields)
        if not fields or not amounts:
            # No card form to point at, or no stated amount for a final
            # screen: the page is the person's, as it was.
            log.info("pay: %s; the page is the person's", "no card form" if not fields
                     else "no amount stated")
            await self.pay_by_hand()
            return
        sentence = voice.HELP_PAYMENT_FORM if await pay_page.asks_more_than_the_card(
            fields[0].frame) else None
        before = await pay_page.read(self.page)
        handed = await self.hand_over("payment", sentence, kind="card")
        if handed != "done":
            await self.connection.send("task.failed", TaskFailed(
                reason=voice.handed_back(handed), recoverable=True))
            return
        for _ in range(3):
            # The person may have pressed the page's own Pay, and done its
            # code, while the page was theirs (2026-11-22, BUGS.md H1): then it
            # is paid, and SIMBA says so rather than asking to pay again.
            early = pay_page.outcome(before, await pay_page.read(self.page))
            _, now, _ = await perceive(self.page)
            if early.kind == "paid" or done_words(now) is not None:
                log.info("pay: the person paid on the page themselves")
                await self.after_payment(said=early.said if early.kind == "paid" else None,
                                         context=" ".join(early.new))
                return
            fields = await payment.find_card_fields(self.page) or fields
            # The page, as the person left it: the amount may have moved.
            amounts = await self.payment_amounts(fields) or amounts
            details = [*self.facts, *amounts, Detail(label=voice.FINAL_WEBSITE_LABEL, value=host)]
            final = Move(instruction=voice.pay_final(host),
                         detail=voice.FINAL_WAITS, operations=[], expect=Expectation(),
                         fields=[], actions=voice.final_actions(voice.PAY_NOW, voice.DONT_PAY_NOW),
                         changes=True, kind="confirm")
            payload = await self.present(final, goal=goal, findings=findings, view=view,
                                         final=details)
            action = payload.get("action_id")
            if action == voice.DECLINE_ID:
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.RAIL_NOT_PAID if rail_checkout.on_railways(self.home)
                    else voice.NOTHING_CHANGED, recoverable=True))
                return
            if action != voice.CONFIRM_ID:
                await self.stopped()
                return
            found = await payment.find_pay_button(self.page, fields[0])
            if found is None:
                await self.pay_by_hand(voice.HANDOVER_PRESS_PAY, voice.PAID_CAVEAT_HELP_FINISHED)
                return
            button, label = found
            line = Move(instruction=voice.PRESSING_PAY, detail="", operations=[],
                        expect=Expectation(), fields=[], actions=[], kind="confirm",
                        doing=voice.PRESSING_PAY)
            await self.tick(line, findings=[], coming=[])
            before = await pay_page.read(self.page)
            self.keep_receipt("", amounts, pressed=True)
            try:
                await button.click(timeout=ACTION_TIMEOUT_MS)
            except PlaywrightError:
                self.drop_receipt()
                await self.pay_by_hand(voice.HANDOVER_PRESS_PAY, voice.PAID_CAVEAT_HELP_FINISHED)
                return
            log.info("pay: pressed %r on %s", label[:30], host)
            result = await self.after_pay_press(before)
            if result.kind != "missing":
                break
            # The form wants more (an email, a postcode): nothing was paid.
            # Back to the person, then "Pay now" asked again.
            log.info("pay: the form says something is missing")
            self.drop_receipt()
            before = await pay_page.read(self.page)
            handed = await self.hand_over("payment", voice.payment_missing(result.said or ""),
                                          kind="card")
            if handed != "done":
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.handed_back(handed), recoverable=True))
                return
        else:
            await self.pay_by_hand()
            return
        if result.kind == "stopped":
            # Pay was pressed and the bank's check was left: how it went is
            # not known, and the receipt says to check first.
            await self.give_up(voice.PAYMENT_NOT_SEEN, unconfirmed=True)
            return
        if result.kind == "declined":
            self.drop_receipt()
            await self.give_up(voice.declined(result.said or ""))
            return
        await self.after_payment(voice.PAID_CAVEAT_HELP,
                                 said=result.said if result.kind == "paid" else None,
                                 context=" ".join(result.new))

    async def payment_amounts(self, fields: "list[payment.CardField]") -> list[Detail]:
        """The amounts a payment form states: in the card form's own frame
        first (a payment company's frame states the total; Stripe's page
        around it states none, 2026-11-28), then the page."""
        if fields and fields[0].frame is not self.page.main_frame:
            found = await amounts_on_page(fields[0].frame)
            if found:
                return found
        return await amounts_on_page(self.page)

    async def after_pay_press(self, before: "pay_page.Reading") -> "pay_page.Outcome":
        """What the page says after SIMBA pressed Pay, read in all its frames:
        paid, declined, the form missing something, or nothing it can be told
        by (None). A bank's check is the person's, once; then the result is
        read again. `stopped`: the person left the check."""
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=10_000)
        except PlaywrightError:
            pass
        await settled(self.page)
        checks = 0
        while True:
            result = await pay_page.wait_for_outcome(self.page, before,
                                                     ignore_check=checks >= 1)
            if result.kind == "check" or (result.kind is None and checks < MOST_CHECKS
                                          and await self.main_page_blocked()):
                checks += 1
                kind = await helpme.kind_of_page(self.page)
                if kind == "card":
                    kind = "other"
                handed = await self.hand_over(
                    "check", voice.HELP_BANK_CHECK if kind == "other" else None, kind=kind)
                if handed != "done":
                    return pay_page.Outcome("stopped")
                continue
            if result.kind is None:
                declined = await site_sentence(self.page, "declined")
                if declined is not None:
                    return pay_page.Outcome("declined", declined)
            return result

    async def main_page_blocked(self) -> bool:
        elements, after, _ = await perceive(self.page)
        return blocked(after, elements)

    async def pay(self, *, goal: str, findings: list[Finding], view: PageView) -> None:
        """A page with a card form (2026-11-16): SIMBA pays, with the person's
        say-so. Ends the run, one way or another.

        1. The card: the saved one, or asked for once.
        2. A final screen: the amount as the page states it, the website, the
           card by its last four digits; answered "pay now" or "don't pay".
           No default, no timer. "Don't" ends the task and changes nothing.
        3. The boxes are filled one by one through the browser, each a line of
           the checklist and each read back; then Pay is pressed.
        4. A one-time code or a check is the person's (handed over); then the
           page is read for what it says.

        Anything SIMBA cannot do for itself (a box that will not take the
        card, a Pay button it cannot tell) is handed to the person, who
        finishes on the real page. `SIMBA_PAY_MODE=handover` makes every
        payment that. The card is never in a message, a log or a prompt."""
        if payment.pay_mode() != "card":
            await self.pay_with_help(goal=goal, findings=findings, view=view)
            return
        fields = await payment.find_card_fields(self.page)
        if not fields:
            await self.pay_by_hand()
            return
        host = urlsplit(self.page.url).netloc or "this website"
        amounts = await amounts_on_page(self.page)
        if not amounts:
            # Not stating what it costs, the page cannot have its final screen:
            # the person reads it themselves, before any card is asked for.
            log.info("card: no amount on the page at %s; handed over", host)
            await self.pay_by_hand()
            return
        vault = payment.CardVault()
        card, keep = vault.get(), False
        if card is None:
            entered = await self.ask_card(goal=goal, findings=findings, view=view,
                                          can_keep=vault.available)
            if entered is None:
                return
            if entered == "myself":
                await self.pay_by_hand()
                return
            card, keep = entered  # type: ignore[misc]
        details = [*amounts, Detail(label=voice.FINAL_WEBSITE_LABEL, value=host),
                   Detail(label=voice.FINAL_CARD_LABEL, value=card.spoken)]
        final = Move(instruction=voice.pay_card_final(host, card.spoken),
                     detail=voice.FINAL_WAITS, operations=[], expect=Expectation(),
                     fields=[], actions=voice.final_actions(voice.PAY_NOW, voice.DONT_PAY_NOW),
                     changes=True, kind="confirm")
        payload = await self.present(final, goal=goal, findings=findings, view=view,
                                     final=details)
        action = payload.get("action_id")
        if action == voice.DECLINE_ID:
            await self.connection.send("task.failed", TaskFailed(
                reason=voice.NOTHING_CHANGED, recoverable=True))
            return
        if action != voice.CONFIRM_ID:
            await self.stopped()
            return

        if keep:
            try:
                vault.put(card)
            except Exception as error:  # noqa: BLE001 - not kept is not a failure
                log.info("card: not kept (%s)", type(error).__name__)

        # The typing, one box at a time, each said on the checklist.
        said = [voice.TYPING_PART[f.role] for f in fields] + [voice.PRESSING_PAY]
        for position, field in enumerate(fields):
            line = Move(instruction=said[position], detail="", operations=[],
                        expect=Expectation(), fields=[], actions=[], kind="type",
                        doing=said[position])
            await self.tick(line, findings=[], coming=said[position + 1:])
            try:
                await payment.fill_card(self.page, card, field)
            except payment.FillError as error:
                log.info("card: %s did not take on %s", error.role, host)
                await self.pay_by_hand(
                    voice.HANDOVER_CARD_PART.format(part=payment.ROLE_WORDS[error.role]),
                    voice.PAID_CAVEAT_CARD_FINISHED)
                return
        log.info("card: %d boxes typed on %s", len(fields), host)

        found = await payment.find_pay_button(self.page, fields[0])
        if found is None:
            await self.pay_by_hand(voice.HANDOVER_PRESS_PAY, voice.PAID_CAVEAT_CARD_FINISHED)
            return
        button, label = found
        line = Move(instruction=voice.PRESSING_PAY, detail="", operations=[],
                    expect=Expectation(), fields=[], actions=[], kind="confirm",
                    doing=voice.PRESSING_PAY)
        await self.tick(line, findings=[], coming=[])
        try:
            await button.click(timeout=ACTION_TIMEOUT_MS)
        except PlaywrightError:
            await self.pay_by_hand(voice.HANDOVER_PRESS_PAY, voice.PAID_CAVEAT_CARD_FINISHED)
            return
        log.info("card: pressed %r on %s", label[:30], host)
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=10_000)
        except PlaywrightError:
            pass
        await settled(self.page)

        # A code from the bank, or a check that a person is there: theirs.
        for _ in range(MOST_CHECKS):
            elements, after, _ = await perceive(self.page)
            if not blocked(after, elements):
                break
            handed = await self.hand_over("check")
            if handed != "done":
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.handed_back(handed), recoverable=True))
                return
        declined = await site_sentence(self.page, "declined")
        if declined is not None:
            await self.give_up(f"{voice.site_says(declined)} {voice.NOT_RETRIED}")
            return
        await self.after_payment(voice.PAID_CAVEAT_CARD)

    async def stopped(self) -> None:
        log.info("task stopped by the person after %.1fs", time.monotonic() - self.started)
        await self.connection.send(
            "task.failed",
            TaskFailed(reason=voice.YOU_STOPPED, recoverable=True),
        )

    async def open(self, goal: str, estimated_steps: int, start_url: str,
                   stages: list[str] | None = None) -> bool:
        """Open the site. False when it would not open: the run is ended, in
        plain words, and the caller returns."""
        self.total = estimated_steps
        self.goal, self.home = goal, start_url
        await self.connection.send(
            "task.started",
            TaskStarted(goal=goal, estimated_steps=estimated_steps, stages=stages or []),
        )
        await self.set_state("thinking")
        opening = time.monotonic()
        try:
            await self.page.goto(start_url, timeout=OPEN_TIMEOUT_MS)
        except PlaywrightTimeout:
            # A heavy page may never say it has loaded (ads, trackers: PakWheels,
            # 2026-11-16). If this website's page has arrived, it is there to
            # read: go on. If nothing has, say so; never hang (it used to raise
            # here, nothing caught it, and the overlay waited for good).
            if _host(self.page.url) == _host(start_url):
                log.info("page on %s did not finish loading in %.0fs; going on with it",
                         urlsplit(start_url).netloc, time.monotonic() - opening)
            else:
                log.info("page on %s did not open in %.0fs; ending the run",
                         urlsplit(start_url).netloc, time.monotonic() - opening)
                await self.connection.send(
                    "task.failed", TaskFailed(reason=voice.COULD_NOT_OPEN, recoverable=True))
                return False
        log.info("task started on %s, %d steps estimated; page open in %.1fs",
                 urlsplit(start_url).netloc, estimated_steps, time.monotonic() - opening)
        return await self.past_the_wall()

    async def past_the_wall(self) -> bool:
        """Whether the website itself is in front of SIMBA, not a wall it puts
        up for programs (2026-11-27). Said at the start, not found halfway:

          * a check ("Just a moment…", "Verify you are human"): most pass by
            themselves in a few seconds, so it is waited for; one that stays
            is the person's, in the help-me step, like any CAPTCHA;
          * a refusal ("Access denied", "Sorry, you have been blocked"): no
            way past it for a program, so the run ends saying so, nothing done.

        Only a short page counts: a wall is a sentence, not a website."""
        wall = await page_wall(self.page)
        waited = 0
        while wall == "checking" and waited < WALL_WAIT_S:
            await asyncio.sleep(1.0)
            waited += 1
            wall = await page_wall(self.page)
        if wall == "checking":
            log.info("a check before the website on %s did not pass by itself in %ds",
                     urlsplit(self.page.url).netloc, waited)
            self.checks += 1
            handed = await self.hand_over("check")
            if handed != "done":
                await self.connection.send("task.failed", TaskFailed(
                    reason=voice.handed_back(handed), recoverable=True))
                return False
            wall = await page_wall(self.page)
        if wall == "blocked":
            log.info("the website on %s turns programs away", urlsplit(self.page.url).netloc)
            await self.connection.send("task.failed", TaskFailed(
                reason=voice.TURNED_AWAY, recoverable=False))
            return False
        if waited:
            log.info("a check before the website passed by itself in %ds", waited)
        return True

    def kept_answer(self, move: "Move", index: int, final: list[Detail] | None) -> dict | None:
        """The person's earlier answer to this very question, when they changed
        another one (2026-11-18, B3): the task was started again with the
        answers to keep (`task.start.keep_answers`), and a question that matches
        one is answered by it instead of being asked. Each is used once.

        Never a final screen, never a read-back (`kind == "confirm"`): what
        will be done is always asked in full, with what it now says. A button
        is found by its words, so a changed list of choices never presses a
        different one by position; no such button, and the question is asked."""
        kept = getattr(self.connection, "keep_answers", None)
        if not kept or final is not None or not move.question or kind_of(move) == "confirm":
            return None
        for answer in kept:
            if answer.get("question") != move.instruction:
                continue
            wanted = (answer.get("action_label") or "").strip().casefold()
            action = next((a for a in move.actions if wanted and a.label.strip().casefold() == wanted),
                          None)
            if action is None and not wanted and move.fields:
                action = next((a for a in move.actions if a.kind == "primary"), None)
            if action is None:
                return None
            kept.remove(answer)
            log.info("step %d answered by an earlier answer, not asked", index)
            return {"step_index": index, "action_id": action.id,
                    "input_values": dict(answer.get("input_values") or {})}
        return None

    async def present(
        self, move: "Move", *, goal: str, findings: list[Finding], view: PageView,
        final: list[Detail] | None = None,
    ) -> dict:
        """Put a step or a question on screen and wait for the person.

        Returns the response's payload. While it waits it answers what the
        overlay may ask in the meantime: a picture of the page, a telemetry
        sample, a change of level.
        """
        self.shown += 1
        index = self.shown
        kept = self.kept_answer(move, index, final)
        if kept is not None:
            return kept
        await self.set_state("waiting")
        features = features_of(view)
        # What the page was like at the moment this step went on screen, kept
        # for whatever the person then does with it. Written down only if the
        # caller asked for a recorder: the app does, tests do not
        # (`backend/estimator/pairing.py`).
        if self.recorder is not None:
            self.recorder.note_step(
                index,
                goal=goal,
                url=self.page.url,
                instruction=move.instruction,
                features=features,
            )
        # Before the step, so it arrives already at its level: the starting
        # level on the first step, a return after two calm ones.
        if self.rules is not None:
            await self.adapt(self.rules.start_step(index, features))
        await self.connection.send(
            "step.presented",
            StepPresented(
                step_index=index,
                # Never less than what is on screen, and never less than what
                # was promised. It can still end higher than promised: a
                # question only the page can raise — which of two stations in
                # one city — cannot be counted before the page has answered.
                step_total=max(self.total, index),
                instruction=move.instruction,
                detail=move.detail,
                fields=move.fields,
                actions=move.actions,
                requires_confirmation=True,
                findings=findings,
                step_kind=kind_of(move),
                stage=move.stage,
                note=move.note,
                final=final,
                worked_out_by=move.worked_out_by,
            ),
        )
        log.info("step %d on screen: %s%s", index, kind_of(move), ", final" if final else "")
        shown_at = time.monotonic()

        async def answer_questions(message: dict) -> None:
            if message.get("type") == "trust.requested":
                # Taken beside the wait, never in it (2026-10-15). It was
                # awaited here: on 2026-10-14 one screenshot took 30s to fail,
                # and "Register for CS-401", pressed meanwhile, waited 31s.
                self.picture(move)
                return
            # Channel B, arriving while the step is on screen: one sample on
            # a timer, and one more with the response itself. Paired with the
            # page above and written down, and — with rules — the one input
            # that can fold the step while it is still showing.
            if message.get("type") == "telemetry":
                sample = message.get("payload") or {}
                if self.recorder is not None:
                    self.recorder.note_telemetry(sample)
                if self.rules is not None:
                    await self.adapt(self.rules.telemetry(sample))
                return
            await follow_override(message, self.rules, self.adapt)

        # Anything that arrived while the checklist ran — a picture asked
        # for, a telemetry sample — is answered first.
        held, self.held = self.held, []
        for message in held:
            await answer_questions(message)
        try:
            response = await self.connection.receive(
                "step.response", step_index=index, on_other=answer_questions
            )
        finally:
            # Answered: a picture still being taken is of a step that has
            # gone, and must not race the next move on the page.
            self.drop_pictures()
        payload = response.get("payload", {})
        log.info("step %d answered %r after %.1fs", index, payload.get("action_id"),
                 time.monotonic() - shown_at)
        return payload

    def glimpse(self) -> None:
        """A picture of the page as it is now, nobody having asked (2026-11-14):
        the small live page beside the checklist, while SIMBA works by itself.
        Taken while the next move is being chosen, dropped before it is made
        (`drop_pictures`), and never said to be missing: it is a glimpse."""
        if self.auto:
            self.picture(None, quiet=True)

    def picture(self, move: "Move | None", quiet: bool = False) -> None:
        """Take a picture of the page for the overlay, in a task of its own,
        and drop it if it is late (`PREVIEW_DEADLINE_S`) or fails: the
        picture is optional."""

        async def take() -> None:
            asked = time.monotonic()
            try:
                await asyncio.wait_for(send_preview(self.page, self.connection, move),
                                       PREVIEW_DEADLINE_S)
                log.info("picture of the page sent in %.1fs", time.monotonic() - asked)
            except asyncio.CancelledError:
                raise
            except Exception as error:  # noqa: BLE001 - late, failed or closed: dropped
                log.info("picture of the page not sent after %.1fs: %s",
                         time.monotonic() - asked, type(error).__name__)
                if quiet:
                    return
                # Said, so "What are you doing?" can say it too, rather than
                # doing nothing (2026-10-16). Nothing more is tried.
                try:
                    await self.connection.send("error", ErrorPayload(
                        code=PREVIEW_LATE, message=voice.NO_PICTURE))
                except Exception:  # noqa: BLE001 - the socket may be gone
                    return

        task = asyncio.create_task(take())
        self.previews.add(task)
        task.add_done_callback(self.previews.discard)

    def drop_pictures(self) -> None:
        """Every picture still being taken, dropped."""
        for task in list(self.previews):
            task.cancel()


async def run_task(
    page: Page,
    connection: Connection,
    planner: Planner,
    task: Task,
    start_url: str,
    recorder: Recorder | None = None,
    rules: LevelRules | None = None,
    vault: Vault | None = None,
    window: Callable[[], Awaitable[str]] | None = None,
    auto: bool = False,
    teach_site: str | None = None,
) -> None:
    """Perceive, decide, present, act, verify, recover. Planner-agnostic.

    `teach_site` (2026-11-13): where the stuck screen offers a helper's "Show
    me once" if this run cannot be done — a goal the AI planner was given.

    `recorder` pairs what the page was like with what the person did on it,
    for the estimator's training set. `app.py` supplies one; a caller that
    passes none — every test here — runs exactly as before and writes nothing
    (`backend/estimator/pairing.py`).

    `rules` chooses the detail level as the run goes (`_Run.adapt`). With
    none, the level is whatever the overlay shows and nothing here moves it.
    """
    run = _Run(page, connection, recorder, rules, vault, window, auto)
    run.teach_site = teach_site
    if not await run.open(task.goal, task.estimated_steps, start_url):
        return
    await carry_out(run, planner, task)


async def run_brief(
    page: Page,
    connection: Connection,
    brief: Brief,
    start_url: str,
    recorder: Recorder | None = None,
    rules: LevelRules | None = None,
    vault: Vault | None = None,
    window: Callable[[], Awaitable[str]] | None = None,
    auto: bool = False,
    tiles: "TileStore | None" = None,
    teach_site: str | None = None,
) -> None:
    """Ask for whatever the goal left out, then run the task it describes.

    `teach_site` (2026-11-14): as for `run_task`, where the stuck screen
    offers a helper's "Show me once" — a goal the AI planner was given.

    The questions come first and one at a time, as ordinary steps, with the
    site already open behind them — so "What are you doing?" has a page to
    show, and the level rules have a page to weigh. Nothing on the site is
    touched until every one is answered. A person who stops at a question has
    stopped the task; a brief that cannot make sense of the answers ends the
    run the way being stuck does, and says why.
    """
    run = _Run(page, connection, recorder, rules, vault, window, auto)
    run.teach_site = teach_site
    # On a replica a brief may offer to finish the task once its answer is in
    # (2026-10-16): book the train, pay the bill. Its stages say so.
    if hasattr(brief, "finishes"):
        brief.finishes = on_replica(start_url)
    if not await run.open(brief.goal, brief.estimated_steps, start_url,
                          getattr(brief, "stages", None)):
        return

    # A brief that holds its answers to what the site offers reads that first,
    # without touching anything: the train search's own station list
    # (`details.TripBrief.prepare`, 2026-10-06).
    prepare = getattr(brief, "prepare", None)
    if prepare is not None:
        await prepare(page)

    view: PageView | None = None
    while (question := brief.question()) is not None:
        if view is None:
            _, _, view = await perceive(page)
        payload = await run.present(
            question, goal=brief.goal, findings=[], view=view
        )
        if not is_answer(question, payload.get("action_id")):
            await run.stopped()
            return
        await run.set_state("thinking")
        brief.answered(payload["action_id"], payload.get("input_values") or {})
        run.glimpse()  # the page as it opened, beside the checklist's first line

    if brief.gave_up is not None:
        await run.give_up(brief.gave_up)
        return

    planner, task = brief.settle()
    follow_for = getattr(brief, "follow_on", None)
    keep = keep_offer(brief, tiles)
    completed = await carry_out(run, planner, task, send=follow_for is None and keep is None)
    if completed is None or (follow_for is None and keep is None):
        return
    follow = follow_for(completed) if follow_for and on_replica(page.url) else None
    await finish(run, completed, follow, keep)


@dataclass(frozen=True)
class Keep:
    """Keeping this task as one of the person's tiles (2026-10-18): offered
    once on the closing screen under `label`; `save` keeps it under the name
    the person gives, or returns None if it cannot."""

    label: str
    save: Callable[[str], object]


def keep_offer(brief: "Brief", tiles: "TileStore | None") -> Keep | None:
    """The offer to keep this task, when it has details worth keeping, is not
    already a tile, and there is room. Never for a run started from a tile."""
    keepable = getattr(brief, "keepable", None)
    if tiles is None or keepable is None or getattr(brief, "from_tile", None):
        return None
    kept = keepable()
    if kept is None:
        return None
    flow, details, label = kept
    if not tiles.can_keep(flow, details):
        return None
    return Keep(label=label, save=lambda name: tiles.add(name, flow, details))


@dataclass(frozen=True)
class FollowOn:
    """What can follow the answer, on a replica (2026-10-16): booking one of
    the trains found, paying the bill. Offered as a quiet second button on
    the closing screen (`id`, `label`), or taken straight away when the goal
    asked for it (`straight`). `take` gives the planner and the task that
    finish the job."""

    id: str
    label: str
    straight: bool
    take: Callable[[], "tuple[Planner, Task]"]


class LeftTheAnswer(Exception):
    """The person went on from the closing screen without the follow-on."""


#: How long a run waits on its closing screen's offer before it closes itself
#: (2026-10-17). Until then it waited for as long as the connection lasted.
#: Ten minutes is long enough to read an answer and decide; the overlay takes
#: the offer away when the run has gone (`App.tsx`), and "Back to start" works
#: as before.
OFFER_IDLE_S = 600.0


async def finish(run: _Run, completed: TaskCompleted, follow: FollowOn | None,
                 keep: Keep | None = None) -> None:
    """The answer, and the job finished if the person asks for it.

    Asked for in the goal: straight on, no closing screen between. Otherwise
    the closing screen as always, with one more, quieter button; the run
    waits for it until the person presses it, goes back to start (which
    closes the connection), cancels, or leaves it for `OFFER_IDLE_S`.
    Someone who wanted only the answer presses nothing extra (2026-10-16; it
    was a question after every answer).

    And, once, the offer to keep the task as one of the person's own tiles
    (`keep`, 2026-10-18). Kept, the run goes on waiting for the other offer,
    if there is one.
    """
    if follow is None and keep is None:
        await run.connection.send("task.completed", completed)
        return
    if follow is None or not follow.straight:
        update: dict = {}
        if follow is not None:
            update["offer"] = TaskOffer(id=follow.id, label=follow.label)
        if keep is not None:
            update["keep"] = KeepOffer(label=keep.label)
        await run.connection.send("task.completed", completed.model_copy(update=update))

        async def left(message: dict) -> None:
            if message.get("type") == "task.cancel":
                raise LeftTheAnswer

        while True:
            try:
                response = await asyncio.wait_for(
                    run.connection.receive("step.response", on_other=left), OFFER_IDLE_S)
            except asyncio.TimeoutError:
                log.info("closing screen left for %.0fs: closing the run", OFFER_IDLE_S)
                return
            except Exception:  # noqa: BLE001 - left, cancelled, or the connection closed
                return
            payload = response.get("payload", {})
            action = payload.get("action_id")
            if keep is not None and action == voice.KEEP_ID:
                name = (payload.get("input_values") or {}).get("label") or keep.label
                log.info("kept as a tile" if keep.save(name) else "could not keep the tile")
                keep = None
                if follow is None:
                    return
                continue
            if follow is not None and action == follow.id:
                break
            return  # any other answer: the closing screen was the end
        await run.set_state("thinking")
    assert follow is not None
    planner, task = follow.take()
    await carry_out(run, planner, task)


async def carry_out(run: _Run, planner: Planner, task: Task,
                    send: bool = True) -> TaskCompleted | None:
    """The loop itself, from a page that is already open.

    Returns the ending when the task completed, sent unless `send` is False —
    for a brief that may offer to finish the task once the answer is in
    (`run_brief`, 2026-10-16) — and None when the run ended any other way."""
    page, connection = run.page, run.connection
    rules = run.rules
    set_state, give_up = run.set_state, run.give_up
    history: list[str] = []
    # What the person asked for (2026-11-24): the goal's mandatory
    # constraints, checked against the page before any final screen.
    intent = contract.intent_of(task.goal,
                                kind=task.spec.intent_kind() if task.spec else None)
    setback: str | None = None
    consecutive_setbacks = 0
    # Presses the goal forbids that the planner reached for (2026-11-26).
    forbidden_tries = 0
    # A planner that asks the page things (the cards of a list, a cart) gets it
    # (2026-11-17).
    attach = getattr(planner, "attach", None)
    if attach is not None:
        attach(page)
    # Steps the person agreed to and the run then did. Questions are not
    # steps, and neither is the quiet remainder of a step already agreed to.
    steps_taken = 0
    last_failure: str | None = None
    completed: list[Move] = []
    filled: list[FilledValue] = []
    # What the task was asked to find out, as it turns up. See `findings_in`.
    found: dict[str, list[str]] = {}
    # The same results whole, a row per result, repeats kept.
    rows: list[dict[str, str]] = []
    # What the site has said back about the values the goal named. See
    # `said_so_far`.
    seen: dict[str, list[str]] = {}
    # After anything goes wrong, the next move asks again, safe or not: a
    # checklist that carried on past a failure would be SIMBA deciding what
    # the person would want (2026-10-14).
    ask_next = False
    # Pages handed to the person for a check (2026-11-13).
    checks = run.checks
    #: Differences from the goal the planner was given back to put right
    #: before a final screen (2026-11-28), by requirement: once each.
    put_right_tried: set[str] = set()
    signins = 0  # sign-ins handed to the person (2026-11-22)
    readings_asked = False  # Readings' sign-in looked at, once a run (2026-12-02)
    refusals_righted = 0  # refusals the planner was sent to put right (2026-11-28)
    last_press = ""  # the words of the last press that worked (R16)
    seats_tried = False  # Railways' seat taken by code (2026-11-28)
    # Pages whose "we've sent you an email" was explained (2026-11-14).
    emailed: set[str] = set()
    # An order press and what came of it (2026-11-18, the real Readings order:
    # Place Order brought up "add an address", the page had changed, and the
    # press was called done). `awaiting` is the label of a change just made,
    # looked at on the next reading; `refused` is one the site did not take,
    # with its own words; `not_taken` counts them by label.
    awaiting: str | None = None
    # Whether that change was asked only because its words say nothing of what
    # it does (2026-11-24, `safety.unknown_effect`): such a press is not
    # expected to bring an order's confirmation, only no complaint.
    awaiting_unknown = False
    # The page as it was just before that press, to tell a new confirmation
    # from one that was already there (2026-11-24).
    awaiting_from: Snapshot = Snapshot(url="", title="", labels=())
    # Changes pressed whose outcome was uncertain: never pressed again.
    uncertain: set[str] = set()
    # And why each is uncertain, with the page before it and what was agreed,
    # looked at again on every later page (a slow confirmation page), and said
    # instead of "done" if it never turns into a confirmation (2026-11-25).
    unsure: dict[str, tuple[Snapshot, contract.ActionContract | None, str]] = {}
    # What the person agreed to for the change just made, if a final screen
    # was shown for it.
    awaiting_agreed: contract.ActionContract | None = None
    agreed: contract.ActionContract | None = None
    # The websites the person has agreed the run may act on: the one it
    # started on, and any they said "carry on" to (2026-11-24).
    sites: set[str] = set()
    refused: tuple[str, list[str]] | None = None
    not_taken: dict[str, int] = {}

    # A planner that asks, or that finishes a step quietly, takes more turns
    # than it shows steps. The second bound is what stops one that never
    # gets to the point.
    for _ in range(MAX_STEPS * 2):
        if steps_taken >= MAX_STEPS:
            break
        await set_state("thinking")
        reading = time.monotonic()
        log.info("reading the page")
        try:
            elements, before, view = await read_page(page, planner)
        except PageNotAnswering:
            log.info("page did not answer twice: stopped")
            await give_up(voice.PAGE_NOT_ANSWERING)
            return
        read_s = time.monotonic() - reading
        findings = findings_in(before, task, found, rows)
        # A task that changes something has no answer to show on the way: what
        # it reads is its receipt, from the confirmation, shown at the end.
        # On the booking form "Here's what I found: 7UP" pushed the name
        # question past a 1280x800 window (2026-10-16, in the real window).
        if task.confirms is not None:
            findings = []
        said_so_far(before, task, seen)

        # Durable verification: everything typed so far has to *still* be
        # there, not merely have been there when it was typed.
        #
        # This ends the run. It is not a retry and it is not a setback, and
        # both of those were tried.
        #
        # A retry is wrong because the keystrokes worked — something on the
        # page undid them afterwards, and repeating them invites the same
        # undoing. Handing it to the planner as a setback was tried on
        # 2026-09-09 and reverted the same day: the live LLM run was told in
        # plain words that its date was the wrong month, re-planned, clicked
        # search anyway, and reported `task.completed` on a timetable for a
        # date nobody had asked for. A run that stopped honestly became one
        # that finished wrongly, which is a strictly worse failure — the user
        # cannot catch it.
        #
        # It will be worth revisiting when a success condition can verify the
        # goal's own values well enough that a wrong answer cannot pass.
        # `About.holds` is the beginning of that and is not yet enough on its
        # own: it checks only the values a plan author declared, on the final
        # page. See DECISIONS.md and EVALUATION.md, case 6.
        lapsed = await durability_failure(page, filled, task.about.holds)
        if lapsed is not None:
            await give_up(lapsed)
            return

        # Another website (2026-11-24, the reliability sprint): a press, a
        # redirect or a script took the run off the website the task started
        # on. Nothing is done there until the person says to carry on there:
        # a sign-in or a bank's payment page on another domain is still
        # reachable, never silently. Live sites only.
        # Only for a task that does something (2026-11-24, Raham: live
        # capability is kept): a look-up may follow a link to another website
        # without a question (W4), and the lock still refuses any change there.
        here = safety.site_of(page.url)
        if not on_replica(page.url) and here and not sites:
            sites.add(here)
        elif (here and here not in sites and PAY_WORDS.search(last_press)
              and pay_page.payment_company_page(page.url, run.home)):
            # The website's own Pay opened a payment company's page (2026-11-28,
            # Pakistan Railways to JazzCash or Easypaisa): the way the person
            # chose to pay, not a website to ask about. Everything on it is the
            # person's (below).
            log.info("the website's Pay opened a payment company's page")
            sites.add(here)
        elif (not on_replica(page.url) and here and here not in sites
              and task_spec.doing(task.spec, task.goal)):
            log.info("the page is on another website than the task's")
            elsewhere = Move(instruction=voice.another_website(urlsplit(page.url).hostname or here),
                             detail=voice.ANOTHER_WEBSITE_DETAIL, operations=[],
                             expect=Expectation(), fields=[], actions=voice.actions(voice.CARRY_ON),
                             question=True, kind="confirm")
            payload = await run.present(elsewhere, goal=task.goal, findings=findings, view=view)
            if payload.get("action_id") != voice.CONFIRM_ID:
                await run.stopped()
                return
            sites.add(here)

        # A bot check, a CAPTCHA, a one-time code or a refusal (2026-11-13):
        # never got past, never read as the website. The person's to do, on
        # the real page; twice still there, and SIMBA stops.
        if blocked(before, elements):
            checks += 1
            if checks > MOST_CHECKS:
                await give_up(voice.BLOCKED)
                return
            handed = await run.hand_over("check")
            if handed != "done":
                await connection.send("task.failed", TaskFailed(
                    reason=voice.handed_back(handed), recoverable=True))
                return
            continue

        # A sign-in on a live site (2026-11-22): the person's, on the real
        # page, like a check. SIMBA never types or reads the password. Pakistan
        # Railways asks for it once a class is confirmed.
        # After a press on the site's own Log in or Re-login, its form is
        # waited for, not pressed for again (2026-11-25, BUGS.md R16).
        live_doing = (not on_replica(page.url) and task_spec.doing(task.spec, task.goal)
                      and signins < MOST_CHECKS)
        # Readings signs in first (2026-12-02, Raham): as a guest its checkout
        # has no email or address, so "Change" refuses to show the ways to pay
        # (BUGS.md R31), and each guest run leaves books in a guest cart
        # (R37). Its Login is a hidden pop-up, so the check below never sees a
        # password box until it is opened. Asked once a run, before anything.
        if live_doing and not readings_asked and helpme.on_readings(page.url):
            readings_asked = True
            if (await helpme.readings_signed_out(page)
                    and await helpme.open_readings_sign_in(page)):
                log.info("Readings order, not signed in: its sign-in first")
                signins += 1
                handed = await run.hand_over("check", voice.READINGS_SIGN_IN, kind="signin")
                if handed != "done":
                    await connection.send("task.failed", TaskFailed(
                        reason=voice.handed_back(handed), recoverable=True))
                    return
                continue
        signing_in = bool(live_doing and helpme.SIGN_IN_PRESS.search(last_press))
        last_press = ""
        if live_doing and (await helpme.wait_for_sign_in(page) if signing_in
                           else await helpme.asks_to_sign_in(page)):
            signins += 1
            handed = await run.hand_over("check", voice.HELP_SIGN_IN, kind="signin")
            if handed != "done":
                await connection.send("task.failed", TaskFailed(
                    reason=voice.handed_back(handed), recoverable=True))
                return
            continue

        # Pakistan Railways' seat picture (2026-11-28, `rail_checkout`): the
        # website's recommended seat, taken by code, once a run; said on the
        # checklist and on the final screen of "Submit orders", which holds it.
        if (not seats_tried and not on_replica(page.url)
                and task_spec.doing(task.spec, task.goal)
                and rail_checkout.stage(page.url) == "seat"):
            state = await rail_checkout.seats(page)
            if state is not None and state.unseated:
                seats_tried = True
                await run.tick(Move(instruction=voice.RAIL_CHOOSING_SEAT, detail="",
                                    operations=[], expect=Expectation(), fields=[], actions=[],
                                    kind="choose", doing=voice.RAIL_CHOOSING_SEAT),
                               findings=[], coming=[])
                chosen = await rail_checkout.choose_seats(page)
                if chosen is None or chosen.unseated:
                    # Not chosen by code: the seat picture is the person's, as a
                    # sign-in is (2026-11-30, live). The website's "Choose the
                    # passenger" that follows their tap is pressed by code.
                    handed = await run.hand_over("check", voice.RAIL_PICK_SEAT, kind="seat")
                    if handed != "done":
                        await connection.send("task.failed", TaskFailed(
                            reason=voice.handed_back(handed), recoverable=True))
                        return
                    chosen = await rail_checkout.choose_seats(page, wait_s=10)
                if chosen is None or chosen.unseated:
                    # No order without a seat (2026-11-30, live: "Submit orders"
                    # pressed with none chosen did nothing, and the run could
                    # not say whether it went through).
                    await run.give_up(voice.RAIL_NO_SEAT)
                    return
                if chosen.said():
                    run.facts[:] = [f for f in run.facts if f.label != voice.FACT_SEAT]
                    run.facts.append(Detail(label=voice.FACT_SEAT, value=chosen.said()))
                continue

        # A page that asks for card or bank details (2026-11-13): paying is
        # the person's, on the real page. SIMBA never types into it. A payment
        # company's own page, reached from the website's Pay (2026-11-28), is
        # all the person's too: a card, a wallet number, a code.
        if await page_asks_for_payment(page, elements) or (
                not on_replica(page.url) and pay_page.payment_company_page(page.url, run.home)):
            await run.pay(goal=task.goal, findings=findings, view=view)
            return

        # The website sent an email with a link (2026-11-14): say what to do,
        # in plain words, and wait — once per page. A box for a code from it is
        # a one-time code, handed over above.
        if EMAIL_SENT.search(before.content.text or "") and page.url not in emailed:
            emailed.add(page.url)
            steps_taken += 1
            waiting = Move(instruction=voice.CHECK_EMAIL, detail=voice.CHECK_EMAIL_DETAIL,
                           operations=[], expect=Expectation(), fields=[],
                           actions=voice.actions(voice.DONE_EMAIL))
            payload = await run.present(waiting, goal=task.goal, findings=findings, view=view)
            if payload.get("action_id") != voice.CONFIRM_ID:
                await run.stopped()
                return
            history.append("The person opened the website's email and pressed its link.")
            continue

        # The page after a change was made (2026-11-18): the site's own
        # confirmation, or its own words about what is wrong — told to the
        # planner, so it does what the site asks rather than pressing again.
        # A written plan reads its own confirmation (`task.confirms`).
        for label_, (from_, agreed_, _) in list(unsure.items()):
            if contract.judge(from_.content.text, before.content.text, [],
                              agreed_).kind == "confirmed":
                log.info("a slow confirmation arrived")
                del unsure[label_]
                uncertain.discard(label_)
        if awaiting is not None:
            label, awaiting = awaiting, None
            # "We have sent a verification link to your email" is the site
            # taking a sign-up (2026-11-22: `test_sign_up` read it as refused).
            # Only a confirmation that is new counts (2026-11-24): a "Thank you
            # for your order" banner that was there before the press is not
            # the site taking it (`contract.outcome`).
            # And only one tied to this attempt (2026-11-25, the independent
            # review, E): a new reference, or the item agreed to, and not
            # another total. A bare "Thank you" is uncertain, and said so.
            verdict = contract.judge(awaiting_from.content.text, before.content.text, [],
                                     awaiting_agreed)
            # A task's own written success check, met, is the site's
            # authoritative status for it (a replica's "Registration
            # Confirmed" page): proof of this attempt as much as a reference.
            confirmed_now = (verdict.kind == "confirmed"
                             or (task.success is not None
                                 and unmet(before, task, seen) is None)
                             or (bool(EMAIL_SENT.search(before.content.text or ""))
                                 and not EMAIL_SENT.search(awaiting_from.content.text or "")))
            if confirmed_now:
                log.info("the site confirmed it%s", " with a reference" if verdict.reference
                         else "")
            if task.confirms is None and confirmed_now:
                # The site took it: an earlier press it did not confirm is
                # not this run's last word any more (2026-11-24).
                refused = None
            elif task.confirms is None and awaiting_unknown:
                # Only its complaint, if any, counts against it.
                said = await site_messages(page)
                if said:
                    refused = (label, said)
                    not_taken[label] = not_taken.get(label, 0) + 1
                    setback = told_to_fix(label, said)
                else:
                    refused = None
            elif task.confirms is None:
                said = await site_messages(page)
                refused = (label, said)
                not_taken[label] = not_taken.get(label, 0) + 1
                log.info("change not taken by the site: %d message(s)", len(said))
                if said:
                    setback = told_to_fix(label, said)
                else:
                    # Neither confirmed nor refused: uncertain. Never pressed
                    # again in this run (2026-11-24): a second press could
                    # make the change twice.
                    uncertain.add(label)
                    unsure[label] = (awaiting_from, awaiting_agreed, verdict.why)
                    log.info("outcome uncertain: %s", verdict.why)

        # Only a task with a success expectation can finish early. `holds`
        # alone is not a finish line: a filled form nobody has searched with
        # holds every value the goal named. Nor a planner that must finish
        # (2026-11-04): a routine a helper showed is done when its last move
        # is, and a page that already shows the answer's label before then is
        # not the answer to this run.
        if (task.success is not None and not getattr(planner, "must_finish", False)
                and unmet(before, task, seen) is None):
            break

        choosing = time.monotonic()
        # A planner that chooses from what the page says, not only from what
        # can be pressed: a routine's rows (2026-11-04, fix).
        look = getattr(planner, "look", None)
        if look is not None:
            look(before.content)
        move = await planner.next_move(elements, history, setback)
        log.info("page read in %.1fs (%d elements); next move chosen in %.1fs", read_s,
                 len(elements), time.monotonic() - choosing)
        by = getattr(planner, "worked_out_by", None)
        if move is not None and by and move.worked_out_by is None:
            move = replace(move, worked_out_by=by)
        setback = None

        if move is None:
            if unsure and not (refused is not None and refused[1]):
                # A change whose outcome stayed uncertain, said with why
                # (2026-11-25, the independent review, E).
                unsure_label, (_, _, why) = next(iter(unsure.items()))
                await give_up(voice.not_sure_it_went_through(unsure_label, why),
                              unconfirmed=True)
                return
            if refused is not None:
                # The site did not take a change, and the planner has nothing
                # more: its own words say why (2026-11-18).
                await give_up(voice.site_did_not_take(*refused), unconfirmed=True)
                return
            reason = getattr(planner, "stuck_reason", None)
            if reason:
                await give_up(reason)
                return
            break

        if move.question:
            # The planner needs the person to say something before it can go
            # on — which of two stations they meant. Shown like a step and
            # acted on by nobody: the answer goes back to the planner.
            payload = await run.present(
                move, goal=task.goal, findings=findings, view=view,
            )
            if not is_answer(move, payload.get("action_id")):
                await run.stopped()
                return
            planner.answered(payload["action_id"], payload.get("input_values") or {})
            take = getattr(planner, "take_facts", None)
            if take is not None:
                for fact in take():
                    run.facts[:] = [f for f in run.facts if f.label != fact.label]
                    run.facts.append(fact)
                    run.answered[:] = [f for f in run.answered if f.label != fact.label]
                    run.answered.append(fact)
            continue

        input_values: dict[str, str] = {}
        keep: Credentials | None = None

        # Card or bank details are never typed, on any site (2026-10-16): the
        # page is handed to the person instead (2026-11-13).
        if await asks_for_payment(page, elements, move):
            await run.pay(goal=task.goal, findings=findings, view=view)
            return

        # A box to agree to the website's terms (2026-11-14): the person's own
        # choice, asked in plain words, whichever planner wants it ticked. "I
        # don't agree" stops, and nothing is sent.
        if agrees_to_terms(move):
            steps_taken += 1
            asked = replace(move, instruction=voice.AGREE_TERMS,
                            detail=voice.AGREE_TERMS_DETAIL, fields=[], actions=[
                                StepAction(id=voice.AGREE_ID, label=voice.I_AGREE,
                                           kind="primary"),
                                StepAction(id=voice.DISAGREE_ID, label=voice.I_DONT_AGREE,
                                           kind="primary")])
            payload = await run.present(asked, goal=task.goal, findings=findings, view=view)
            if payload.get("action_id") != voice.AGREE_ID:
                await connection.send("task.failed", TaskFailed(
                    reason=voice.DID_NOT_AGREE, recoverable=True))
                return
            # Agreed: ticked without asking again.
            move = replace(move, quiet=True)

        # The final step (2026-10-16; changed 2026-11-13 by the advisor's
        # direction, G): a move that books, orders, registers or changes a
        # record is done only after its final screen is answered "do it" — on
        # our replicas, and now on a live site too. A press that pays on a
        # live site is then handed to the person: SIMBA never presses it.
        # Whichever planner asked.
        # Never the same change again straight after the site refused it, with
        # nothing done in between; and never a third time (2026-11-18).
        # The gate (`safety.py`, 2026-11-19), asked once for this move.
        live = not on_replica(page.url)
        # With the page's elements and stage (2026-11-24): a "Continue" or an
        # unnamed icon that sends a form by POST, or any such press on a
        # checkout, payment or booking page, is not taken for a plain press.
        stage = safety.transaction_stage(page.url, [h.text for h in before.content.headings])
        # The stricter of the model's reading and the keywords (2026-11-26):
        # a reading can add a gate, never take one away.
        changing = safety.needs_final_screen(move, planner, elements=elements, stage=stage,
                                             doing=task_spec.doing_for_gate(task.spec, task.goal))
        # Asked for what its element and page are, not for its words.
        asked_unknown = changing and not safety.needs_final_screen(move, planner)
        if changing:
            label = pressed(move)
            if label in uncertain and not asked_unknown:
                await give_up(voice.not_sure_it_went_through(
                    label, unsure.get(label, (None, None, ""))[2]), unconfirmed=True)
                return
            if refused is not None and refused[0] == label and refused[1]:
                await give_up(voice.site_did_not_take(*refused), unconfirmed=True)
                return
            if not_taken.get(label, 0) >= 2:
                await give_up(voice.site_did_not_take(
                    label, refused[1] if refused and refused[0] == label else []),
                    unconfirmed=True)
                return

        paying = False
        # Why this move may be made, for the lock at the point of acting
        # (`Move.cleared`, `safety.refusal`).
        cleared = (safety.CLEARED_WRITTEN_PLAN if getattr(planner, "marks_changes", False)
                   else safety.CLEARED_NOT_A_CHANGE)
        if changing and rail_checkout.only_goes_to_seats(page.url, pressed(move)):
            # Pakistan Railways' passenger "Next" only checks and opens the seat
            # page (its `nextBtn`, 2026-11-28); "Submit orders" there holds the
            # seat, and keeps its final screen.
            cleared = safety.CLEARED_MOVES_ON
        elif changing and await only_opens(page, elements, move):
            cleared = safety.CLEARED_OPENS
        elif changing and await only_moves_on(page, elements, move):
            cleared = safety.CLEARED_MOVES_ON
        elif changing and await only_chooses(page, elements, move):
            cleared = safety.CLEARED_CHOICE
        elif changing and await only_looks(page, elements, move, task.goal, task.spec):
            cleared = safety.CLEARED_LOOKS
        elif changing and (forbidden := task_spec.forbids_press(task.spec, pressed(move))):
            # The person said not to, or asked only to look (2026-11-26): a press
            # that would book, order, register, submit or pay is not offered
            # for "Do it" at all. The run stops before it; nothing was changed.
            # Once, the planner is told and chooses again (a comparison keeps
            # what it found); a second time, the run stops before it.
            forbidden_tries += 1
            log.info("a press the goal forbids (%s): not made (%d)", forbidden, forbidden_tries)
            if forbidden_tries >= 2:
                await give_up(voice.stopped_before(pressed(move), forbidden))
                return
            setback = voice.forbidden_setback(pressed(move), forbidden)
            ask_next = True
            continue
        elif changing:
            paying = live and bool(PAY_WORDS.search(pressed(move)))
            move_asked = move
            screen = final_screen(move, before.content)
            if screen is None:
                await give_up(voice.NO_FINAL_SCREEN)
                return
            move, first_details = screen
            if not move.final and not safety.needs_final_screen(move_asked, planner):
                # Asked only for what its element and page are, not its words
                # (2026-11-24): said so, not "this makes a change".
                move = replace(move, instruction=voice.final_press_unknown(pressed(move_asked)))
            # The final screen, and the page read again straight after "Do it"
            # (2026-11-24, the Verified Action Contract): a yes is to what the
            # screen showed. If the amounts, the choices, the website or the
            # button are not the same when the press is about to be made, the
            # old yes does not stand: the screen is shown again, updated, with
            # what changed. At most `MOST_REVIEWS` times, then the run stops.
            changed_since: list[str] = []
            reviewed = 0
            agreed = None
            put_right = False
            while True:
                review_elements = elements if reviewed == 0 else (await perceive(page))[0]
                details = await review_details(page, planner, task, run, move, first_details,
                                               live)
                if intent.kind == "shopping" and not safety.edits_cart(pressed(move_asked)):
                    details = details + await order_lines(page, details, review_elements)
                # What the person asked for (2026-11-24, the task's contract):
                # a page that shows another class, day, edition or quantity is
                # not offered for "Do it". Not for a press that edits the cart:
                # that may be what puts it right.
                if intent.kind in ("shopping", "travel") \
                        and not safety.edits_cart(pressed(move_asked)):
                    # The goal's own requirements stand; only the person's
                    # answer changes one (2026-11-25, the independent review, A).
                    wants = intent.chose([f for f in run.facts if f not in run.answered]) \
                        .chose(run.answered, by_person=True)
                    # Only the page's own lines are evidence (2026-11-25, the
                    # second independent review, 2): the person's choices as
                    # SIMBA remembers them, the item's name from an earlier
                    # page and the review's own check lines are not what the
                    # page has selected. A requirement the page does not show
                    # is not met (`contract.material`).
                    on_page = [d for d in details if d not in run.facts
                               and d.label not in (voice.FACT_ITEM, voice.CHECKED_ON_PAGE,
                                                   voice.NOT_ON_PAGE, voice.CHANGED_SINCE)]
                    behind = ""
                    try:
                        behind = await page.evaluate(
                            "() => document.body ? document.body.innerText : ''") or ""
                    except PlaywrightError:
                        pass
                    against = contract.assess(
                        wants, await review_text(page), on_page,
                        [e.value for e in review_elements
                         if QUANTITY_WORDS.search(e.label or "") and e.value],
                        selected=await selected_on_page(page), context=behind)
                    # A requirement the page is silent on (2026-11-25, R23, Raham's
                    # decision): a press that pays needs the page to show it; before
                    # payment it goes to the final screen marked as not shown, with
                    # what the person chose, and they decide. Live, Pakistan
                    # Railways' passenger page names no class.
                    pays = bool(PAY_WORDS.search(pressed(move_asked)))
                    needed = set(contract.material(wants))
                    problems = [f.said for f in against
                                if f.status in ("mismatch", "ambiguous")
                                or (f.status == "missing" and f.key in needed and pays)]
                    unshown = [f for f in against if f.status == "missing"
                               and f.key in needed and not pays]
                    if unshown and not problems:
                        log.info("not shown on the page, put to the person: %s",
                                 ", ".join(f.key for f in unshown))
                        details = [Detail(label=voice.NOT_ON_PAGE, value="; ".join(
                            voice.unshown_choice(f.key, chosen_for(f.key, wants, run.facts))
                            for f in unshown))] + [d for d in details
                                                   if d.label != voice.NOT_ON_PAGE]
                    if problems:
                        log.info("the page is not what was asked for: %d difference(s): %s",
                                 len(problems), " | ".join(problems))
                        # One the planner can put right (2026-11-28, live
                        # Readings: cash on delivery ticked by the page and a
                        # book left in the cart): back to it, once each, before
                        # any final screen; else the run stops, as before.
                        keys = {f.key for f in against if f.said in problems}
                        fix = getattr(planner, "put_right", None)
                        if (fix is not None and keys and not keys & put_right_tried
                                and fix(keys)):
                            put_right_tried |= keys
                            log.info("put right first: %s", ", ".join(sorted(keys)))
                            put_right = True
                            break
                        await give_up(voice.not_what_you_asked(problems))
                        return
                item = getattr(planner, "item_name", None) or next(
                    (d.value for d in details if d.label == voice.FACT_ITEM), None)
                agreed = await agreement(page, move_asked, run.facts, details, item)
                if changed_since:
                    details = [Detail(label=voice.CHANGED_SINCE,
                                      value=" ".join(changed_since))] + details
                steps_taken += 1
                payload = await run.present(move, goal=task.goal, findings=findings, view=view,
                                            final=details)
                action = payload.get("action_id")
                if action == voice.DECLINE_ID:
                    # "Don't": the task ends, and nothing was changed — but on
                    # Railways' pay page the seat is already held, unpaid.
                    await connection.send("task.failed", TaskFailed(
                        reason=voice.RAIL_NOT_PAID if rail_checkout.stage(page.url) == "pay"
                        else voice.NOTHING_CHANGED, recoverable=True))
                    return
                if action != voice.CONFIRM_ID:
                    await run.stopped()
                    return
                changed_since = contract.drift(agreed, await agreement(page, move_asked,
                                                                       run.facts, None, item))
                if not changed_since:
                    break
                reviewed += 1
                log.info("the page changed after Do it (%d difference(s)): asked again",
                         len(changed_since))
                if reviewed >= MOST_REVIEWS:
                    await give_up(voice.kept_changing(changed_since))
                    return
            if put_right:
                continue
            # "Do it" to a press that pays (2026-11-17): SIMBA presses it, as for
            # any change. The card form that follows is `run.pay`'s: the person
            # types the card in the help-me step, a pay screen follows, and
            # SIMBA presses Pay only on "Pay now".
            cleared = safety.CLEARED_BY_FINAL_SCREEN
        move = replace(move, cleared=cleared)

        # The checklist: a safe move, run without a press (2026-10-14). Pause
        # is looked for first, so a press lands before the next move rather
        # than after it. Never a move that changes something.
        # The same password again (2026-11-17): typed by itself, not asked.
        confirming = sign_in_fields(move)[1]
        auto_confirm = bool(run.password and confirming is not None
                            and CONFIRM_PASSWORD.search(confirming.label or "")
                            and not move.changes)
        if auto_confirm:
            input_values = {confirming.id: run.password}
            move = replace(move, safe=True, quiet=False, doing=voice.CONFIRMING_PASSWORD)
            keep_private = getattr(planner, "keep_private", None)
            if keep_private is not None:
                keep_private([run.password])
        by_itself = ((run.auto or auto_confirm) and move.safe and not move.quiet
                     and (not ask_next or auto_confirm) and not move.changes)
        if by_itself and await run.pause_pressed():
            paused = Move(instruction=voice.PAUSED, detail="", operations=[],
                          expect=Expectation(), fields=[],
                          actions=voice.actions(voice.CARRY_ON), question=True,
                          kind="confirm", stage=move.stage)
            payload = await run.present(paused, goal=task.goal, findings=findings, view=view)
            if payload.get("action_id") != voice.CONFIRM_ID:
                await run.stopped()
                return
        if by_itself:
            steps_taken += 1
            # What the planner expects to do by itself next, if it knows.
            ahead = getattr(planner, "coming", None)
            await run.tick(move, findings=findings, coming=ahead() if ahead else [])
        elif move.changes:
            pass  # asked above, on its final screen
        elif not move.quiet:
            steps_taken += 1
            # A step that asks for a password uses the saved one if there is
            # one, and offers to keep it if there is not. Either way the
            # password is never in what is shown: a saved one is typed by the
            # backend, and the field for a new one is always empty.
            saved = run.saved() if sign_in_fields(move)[1] is not None else None
            shown = with_saved_details(move, saved, run.can_save)
            # Several accounts kept for this website (2026-11-18): which one is
            # the person's to say. A button for each, by its user name, beside
            # the boxes for another; the password is typed by the backend.
            choices = (run.vault.accounts(page.url)
                       if saved is None and run.can_save and sign_in_fields(move)[1] is not None
                       else [])
            if len(choices) >= 2:
                lead, *others = shown.actions
                shown = replace(shown, detail=voice.WHICH_ACCOUNT, actions=[
                    *(StepAction(id=f"{ACCOUNT_ID_PREFIX}{i}",
                                 label=voice.sign_in_as(c.username), kind="primary")
                      for i, c in enumerate(choices)), lead, *others])
            # A box for a *new* password (2026-11-14): SIMBA can make a
            # strong one, type it in, and keep it — the person never has to
            # invent or remember it. Only where it can be kept.
            if saved is None and run.can_save and asks_new_password(move, elements):
                lead, *others = shown.actions
                shown = replace(shown, detail=voice.NEW_PASSWORD_HELP, actions=[
                    lead, StepAction(id=voice.MAKE_PASSWORD_ID, label=voice.MAKE_PASSWORD,
                                     kind="primary"), *others])
            payload = await run.present(shown, goal=task.goal, findings=findings, view=view)
            if payload.get("action_id") == voice.FORGET_ID and saved is not None:
                # Deleted, then the same step again, asking.
                run.vault.forget(page.url, saved.username)
                saved = None
                shown = replace(with_saved_details(move, None, run.can_save),
                                detail=voice.FORGOTTEN)
                payload = await run.present(shown, goal=task.goal, findings=findings,
                                            view=view)
            action = payload.get("action_id")
            if (action or "").startswith(ACCOUNT_ID_PREFIX) and len(choices) >= 2:
                index = int(action[len(ACCOUNT_ID_PREFIX):])
                if 0 <= index < len(choices):
                    saved, action = choices[index], voice.CONFIRM_ID
                    payload = {**payload, "action_id": action, "input_values": {}}
            if action == voice.DECLINE_ID and any(a.id == voice.DECLINE_ID
                                                  for a in shown.actions):
                # No, to a yes-or-no question about one move (2026-10-16):
                # it is left undone, and the task goes on without it.
                history.append(f"Not done, as asked: {move.instruction}")
                continue
            if action not in (voice.CONFIRM_ID, voice.REMEMBER_ID, voice.MAKE_PASSWORD_ID):
                await run.stopped()
                return
            input_values = payload.get("input_values", {})
            if saved is not None:
                input_values = {**input_values, **saved_answers(move, saved)}
            if action == voice.MAKE_PASSWORD_ID:
                # Made here, typed by the backend, kept once the step works
                # (below, with `keep`); every later box for it on this site is
                # then filled from the vault. Never shown, never sent.
                made = make_password()
                password_field = sign_in_fields(move)[1]
                if password_field is not None:
                    input_values = {**input_values, password_field.id: made}
                keep = Credentials(run.identity or "", made)
                history.append(voice.MADE_PASSWORD)
            given = sign_in_fields(move)[1]
            if (given is not None and input_values.get(given.id)
                    and not CONFIRM_PASSWORD.search(given.label or "")):
                run.password = input_values[given.id]
            # The name an account is known by — an email, a user name — for
            # keeping with a password made later in the same run.
            for field in move.fields:
                if input_values.get(field.id) and IDENTITY_LABEL.search(field.label or ""):
                    run.identity = input_values[field.id]
            # What the person typed, and a saved sign-in, never reach a model,
            # even when the site shows them back (2026-11-14, `llm_loop`).
            keep_private = getattr(planner, "keep_private", None)
            if keep_private is not None:
                keep_private(input_values.values())
            if action == voice.REMEMBER_ID:
                keep = answers_to_save(move, input_values)
                if move.kinds:
                    kept = profile.ProfileVault()
                    for field_id, detail_kind in move.kinds:
                        typed = input_values.get(field_id)
                        if typed:
                            try:
                                kept.put(detail_kind, typed)
                            except Exception as error:  # noqa: BLE001 - not kept is not a failure
                                log.info("details: not kept (%s)", type(error).__name__)
            # What the person gave, for the final screen (2026-11-17).
            for field_id, detail_kind in move.kinds:
                typed = input_values.get(field_id)
                if typed:
                    label = next((f.label for f in move.fields if f.id == field_id), detail_kind)
                    run.facts.append(Detail(label=label, value=typed))

        await set_state("acting")
        # A glimpse still being taken is of the page before this move.
        if by_itself:
            run.drop_pictures()

        # The retry: same move, different strategy. Identical for every planner.
        #
        # Except a step that waits on a list the site fetches, which gets one
        # attempt (2026-10-01). Its verification already waits three times as
        # long as an ordinary step's (`LIST_TIMEOUT_S`), so a second attempt
        # doubled that for the case where no list ever comes — a mistyped
        # place took 31.5s to be reported. The longer wait is that step's
        # second chance. An exception to CLAUDE.md's "retry once with a
        # different strategy"; DECISIONS.md.
        # And a step that changes something gets one attempt, too
        # (2026-10-16): a second press, a different way, could make the change
        # twice. Its check is that the site confirmed it.
        strategies = 1 if move.expect.list_opens or move.changes else 2
        # Before every action, the window has to be there (`_Run.ready`).
        ready = (lambda: run.ready(goal=task.goal, findings=findings, view=view))
        acting = time.monotonic()
        try:
            failure = await attempt_move(page, move, input_values, strategy=0, before=before,
                                         ready=ready)
            if failure is not None and strategies > 1:
                log.info("move %s not done in %.1fs: trying another way",
                         kind_of(move), time.monotonic() - acting)
                _, before_retry, _ = await perceive(page)
                failure = await attempt_move(page, move, input_values, 1, before_retry,
                                             ready=ready)
            log.info("move %s %s in %.1fs", kind_of(move),
                     "done" if failure is None else "not done", time.monotonic() - acting)
        except StoppedWhileAway:
            await run.stopped()
            return

        if failure is not None and move.changes and NOT_LANDED in failure:
            # Never pressed (2026-11-25, live R24): the site put something over the
            # button while the person read the final screen, and the click was
            # refused before it was made. Said as not pressed, with the site's own
            # words, never "I pressed it once".
            covered_by = await cover_text(page)
            if SESSION_ENDED.search(covered_by) and signins < MOST_CHECKS:
                # The website signed the person out (2026-11-28, R25: Pakistan
                # Railways ends a session after about 30 minutes, and says so
                # over the page). Nothing was pressed. The sign-in is theirs,
                # on the real page; then the run goes on from wherever the site
                # puts them, the choices already made kept, and this press gets
                # a fresh final screen when it is reached again: never pressed
                # on a yes given to a page that has since gone.
                signins += 1
                log.info("the website ended the session before the press: sign-in handed over")
                history.append(f'Not pressed: "{pressed(move)}". The website ended the '
                               "session; the person signed in again. Go back to where "
                               "the task was, with the same choices.")
                if not await helpme.wait_for_sign_in(page, 1.0):
                    await open_sign_in(page)
                handed =await run.hand_over("check", voice.HELP_SIGN_IN_AGAIN, kind="signin")
                if handed != "done":
                    await connection.send("task.failed", TaskFailed(
                        reason=voice.handed_back(handed), recoverable=True))
                    return
                continue
            await give_up(voice.not_pressed(pressed(move), covered_by))
            return
        if failure is not None and move.changes and task.confirms is None:
            # The press's own check failed, but the site may still have taken
            # it: what the page says now decides, for this transaction
            # (2026-11-25, the independent review, E), never the check alone.
            _, now, _ = await perceive(page)
            verdict = contract.judge(before.content.text, now.content.text,
                                     await site_messages(page),
                                     agreed if move.cleared == safety.CLEARED_BY_FINAL_SCREEN
                                     else None)
            log.info("change's check failed (%s); the site's word: %s", failure, verdict.kind)
            if verdict.kind == "confirmed":
                failure = None
            elif verdict.kind == "refused" and refusals_righted < MOST_REFUSALS_RIGHTED:
                # The website said why it did not take it (2026-11-28, live
                # Readings: "Province field is required. City field is
                # required."): the planner puts that right, and the press gets
                # a fresh final screen when it is reached again.
                refusals_righted += 1
                log.info("the website refused the press and said why: back to the planner")
                history.append(f'The website did not take "{pressed(move)}". It said: '
                               f'"{verdict.why}". Put that right first (fill in or choose what '
                               "it names, from its own list if it has one), then press it again.")
                continue
            else:
                await give_up(voice.not_sure_it_went_through(pressed(move), verdict.why)
                              if verdict.kind == "uncertain"
                              else voice.site_did_not_take(pressed(move), [verdict.why]),
                              unconfirmed=True)
                return
        if failure is not None and move.changes:
            # Not done, and not "stuck": tried, and not confirmed. Said so,
            # naming the site's own button, not the final screen's answer.
            label = pressed(move)
            who = task.confirms.who if task.confirms else "site"
            await give_up(voice.not_confirmed(label, who), unconfirmed=True)
            return

        if failure is not None:
            ask_next = True
            consecutive_setbacks += 1
            if consecutive_setbacks >= 2:
                await give_up(getattr(planner, "no_progress", None)
                              or f"{move.instruction} did not work: {failure}")
                return
            # Say so. The planner is told and may choose differently, and the
            # *user* is told too — which for a long time it was not. A step
            # that failed and was absorbed produced no message at all, so the
            # trace of a skipped step was identical to the trace of a
            # completed one, in the interface and in the transcript alike.
            # That is how the first live railways run was read wrongly for a
            # day. Quiet, not silent.
            await connection.send(
                "step.failed",
                StepFailed(
                    step_index=run.shown,
                    instruction=move.instruction,
                    reason=failure,
                    strategies_tried=strategies,
                ),
            )
            last_failure = f"{move.instruction} did not work: {failure}"
            setback = (
                f"Your last choice — {move.instruction} — did not work: {failure}. "
                f"Something may be covering the page. Choose a different action."
            )
            continue

        consecutive_setbacks = 0
        last_failure = None
        ask_next = False
        last_press = pressed(move) if any(o.kind == "click" for o in move.operations) else ""
        if move.changes:
            if live and PAY_WORDS.search(last_press):
                await left_for_payment(page)
            awaiting = pressed(move)
            awaiting_unknown = asked_unknown
            awaiting_from = before
            awaiting_agreed = agreed if move.cleared == safety.CLEARED_BY_FINAL_SCREEN else None
        else:
            refused = None  # something was done since: it may be what the site asked
        if by_itself:
            run.glimpse()  # the page after the move, while the next is chosen
        if keep is not None:
            # Only now: a password that did not sign anyone in is not kept.
            run.vault.put(page.url, keep)
        completed.append(move)
        history.append(move.instruction)
        take = getattr(planner, "take_facts", None)
        if take is not None:
            for fact in take():
                if not any(f.label == fact.label and f.value == fact.value for f in run.facts):
                    run.facts.append(fact)
        # Anything typed on a page we have since left is not ours to police.
        filled = [f for f in filled if f.url == page.url]
        # A choice from the list a box opened commits the box: what it holds
        # now is the choice, not the letters typed to find it (2026-11-04).
        filled = await recommitted(page, filled, move, task.about.holds)
        filled += await record_fills(page, move)

    # A planner that settled something the task could not know at the
    # start — which course, chosen on the portal — says so before the end
    # is checked (`plan.CoursePlanner.settled`, 2026-10-16).
    settle = getattr(planner, "settled", None)
    if settle is not None:
        task = settle(task)

    # A change whose outcome stayed uncertain is not "done", whatever the model
    # answered (2026-11-25, the independent review, E).
    if task.confirms is None and unsure:
        label, (_, _, why) = next(iter(unsure.items()))
        await give_up(voice.not_sure_it_went_through(label, why), unconfirmed=True)
        return

    # What was read before this last look, to compare it with (2026-10-16).
    read_before = {name: list(values) for name, values in found.items()}
    _, final, _ = await perceive(page)
    findings = findings_in(final, task, found, rows)
    # A goal with no plan (2026-11-13) ends with the answer the person agreed
    # was it, and only if the page still says it, word for word.
    answer = getattr(planner, "answer", None)
    if getattr(planner, "must_answer", False):
        if answer is None and refused is not None:
            await give_up(voice.site_did_not_take(*refused), unconfirmed=True)
            return
        if answer is None:
            # Said as it is (2026-11-25): out of steps is not "couldn't work out".
            await give_up(last_failure or getattr(planner, "stuck_reason", None)
                          or (voice.OUT_OF_STEPS if steps_taken >= MAX_STEPS
                              else voice.AI_COULD_NOT))
            return
        # A comparison's values were each checked on the page they were kept
        # from (`llm_loop.OpenGoalPlanner._keep`, 2026-11-26); the last page
        # need not show the options read on earlier ones.
        remembered = getattr(planner, "remembered", set())
        if not all(final.content.shows(v) or v in remembered
                   for v in (answer.values or [answer.value])):
            await give_up(voice.ANSWER_CHANGED, unconfirmed=True)
            return
        # Each value under the page's own name for it, when it named them
        # (`llm_loop.OpenGoalPlanner._take_answer`, 2026-11-22).
        findings = getattr(planner, "answer_findings", None) or [answer]
    # A task with named values is checked here even without a success
    # expectation, so a declared value can never go unchecked.
    unfinished = (
        unmet(final, task, seen)
        if task.success is not None or task.about.holds or task.about.shows
        else None
    )
    if unfinished is not None:
        # Prefer the concrete reason the last move failed over the generic
        # "ran out of steps", which says nothing a user could act on; and a
        # planner's own words for it over that, when it has some (2026-11-04).
        await give_up(last_failure or getattr(planner, "ran_out", None)
                      or f"I ran out of steps before finishing. {unfinished}")
        return

    # Read again before closing (2026-10-16): the page has to still say what
    # is about to be shown, or no answer is shown.
    if answer_changed(read_before, final, task):
        await give_up(voice.ANSWER_CHANGED, unconfirmed=True)
        return

    # A change is done only when the site says so, on the page (2026-10-16).
    confirmation: str | None = None
    confirmed: tuple[str, str | None] | None = None
    if task.confirms is not None:
        headings = [h.text for h in final.content.headings]
        if not any(task.confirms.heading in text for text in headings):
            changed = next((m for m in reversed(completed) if m.changes), None)
            label = pressed(changed) if changed else task.confirms.heading
            who = task.confirms.who if task.confirms else "site"
            await give_up(voice.not_confirmed(label, who), unconfirmed=True)
            return
        reference = (final.content.value_for(task.confirms.reads)
                     if task.confirms.reads else None)
        confirmation = voice.portal_says(task.confirms.heading, task.confirms.reads,
                                         reference, task.confirms.who)
        confirmed = (next(text for text in headings if task.confirms.heading in text),
                     reference)
    # And what the site says against it, in its own sentence (2026-10-16):
    # "not final until tuition and fees are paid". Only if it says it.
    caveat_said = (await site_sentence(page, task.confirms.caveat)
                   if task.confirms is not None and task.confirms.caveat else None)
    heading = task.heading
    caveat = (voice.site_qualifies(caveat_said, task.confirms)
              if caveat_said and task.confirms else None)
    # A change made on a practice copy, said plainly in place of "That's
    # done." (2026-10-17): "Booked on the practice site.", then "Booking
    # number PR-482193. This was a practice copy, so no real ticket was booked
    # and no money was taken." Ours to say: a change is only ever made on a
    # replica (above). The number is said there, so the site's own words are
    # quoted without it.
    if task.confirms is not None and task.confirms.done and confirmed is not None:
        heading = task.confirms.done
        caveat = voice.practice_copy(task.confirms.reads, confirmed[1],
                                     task.confirms.practice or "")
        # And what the site says against it, kept (2026-10-17): a
        # registration on our copy is still not final until fees are paid.
        # Only a caveat with plain words of its own; a booking's "No real
        # ticket" is what the practice line has just said.
        if caveat_said and task.confirms.caveat_plain:
            caveat = f"{caveat} {voice.site_qualifies(caveat_said, task.confirms)}"
        confirmation = voice.portal_says(task.confirms.heading, who=task.confirms.who)

    # The proof: a still of the page as it is now, what was read ringed.
    proving = time.monotonic()
    try:
        proof, proof_note = await asyncio.wait_for(
            take_proof(page, proof_targets(task, findings, rows, confirmed, caveat_said,
                                           found) if answer is None
                       else [(v, True) for v in (answer.values or [answer.value])
                             if final.content.shows(v)]),
            PROOF_DEADLINE_S)
    except asyncio.TimeoutError:
        proof, proof_note = None, voice.NO_PROOF_PICTURE
    log.info("end-of-task picture %s in %.1fs", "taken" if proof else "not taken",
             time.monotonic() - proving)

    # A return that was due when the last step was answered has no next step
    # to arrive with, so it goes out before the ending.
    if rules is not None:
        await run.adapt(rules.end())

    # A planner that remembers runs gets told what actually worked.
    remember = getattr(planner, "finished", None)
    if remember is not None:
        remember(completed)

    completed_moves = completed
    completed = TaskCompleted(
            summary=f"{task.goal} {page.url}",
            duration_ms=int((time.monotonic() - run.started) * 1000),
            steps_taken=steps_taken,
            llm_calls=getattr(planner, "calls_made", 0),
            replayed=getattr(planner, "replayed_steps", 0) > 0,
            findings=findings,
            # A goal with no plan: the answer in one sentence, when the model
            # gave one that holds (`llm_loop.answer_sentence`, 2026-11-14).
            explanation=(task.explain(found, seen, rows) if task.explain
                         else getattr(planner, "answer_sentence", None)),
            heading=heading,
            scope=(task.scope(found, seen, rows) if callable(task.scope) else task.scope)
            or (voice.AI_ONLY_LOOKED if answer is not None
                and not any(m.changes for m in completed_moves) else None),
            confirmation=confirmation,
            caveat=caveat,
            proof=proof,
            proof_note=proof_note,
    )
    log.info("task completed: %d steps, %.1fs", steps_taken, time.monotonic() - run.started)
    # A booking or an order that went through is kept as a card (2026-11-17),
    # on this computer only.
    if any(m.changes for m in completed_moves):
        try:
            # Each value with the page's name for it ("Order number: 4711"),
            # since the number is found by its name (2026-11-22).
            said = ("; ".join(f"{f.label}: {f.value}" for f in findings)
                    if answer is not None else "")
            number = (bookings.number_in(said) or bookings.number_in(confirmation or "")
                      or bookings.number_in((final.content.text or "")[:3000]))
            kept = bookings.BookingStore().add(
                task.goal + (" (practice)" if on_replica(page.url) else ""), page.url,
                list(run.facts), f"Order no {number}" if number else "")
            log.info("booking kept as a card%s", " with a number" if kept.number else "")
        except Exception as error:  # noqa: BLE001 - a card not kept is not a failure
            log.info("booking not kept (%s)", type(error).__name__)
    if send:
        await connection.send("task.completed", completed)
    return completed


def answer_changed(before: dict[str, list[str]], after: Snapshot, task: "Task") -> bool:
    """Whether the page, read again before closing, says something other than
    what the run read earlier and is about to show (2026-10-16). A label the
    page no longer has is not a difference — the value was read on a page
    since left — and is said instead by there being no picture of it."""
    for answer in task.about.finds:
        earlier = before.get(answer.name)
        now = [v for v in (part_of(value, answer.part)
                           for value in after.content.values_for(answer.reads)) if v]
        if earlier and now and set(earlier) != set(now):
            return True
    return False


def proof_targets(task: "Task", findings: list[Finding], rows: list[dict[str, str]],
                  confirmation: tuple[str, str | None] | None,
                  caveat: str | None = None, found: dict[str, list[str]] | None = None,
                  ) -> list[tuple[str, bool] | tuple[str, bool, bool]]:
    """What to ring on the closing picture: each result's row, by its first
    value, when there are several; otherwise each value shown, on its own; a
    change's confirmation heading, the row its reference is in, and the
    paragraph its caveat is quoted from."""
    targets: list[tuple[str, bool] | tuple[str, bool, bool]] = []
    # Several results: each one's row. One result — a bill — its values
    # themselves, so the ring is round the amount, not round the whole line.
    # Found by the page's own text, not the plain words they are shown in.
    if len(rows) > 1 and findings:
        targets += [(row[findings[0].label], True) for row in rows
                    if row.get(findings[0].label)]
    else:
        targets += [(value, False) for finding in findings
                    for value in (found or {}).get(finding.label, finding.values)]
    if confirmation is not None:
        heading, reference = confirmation
        targets.append((heading, False))
        if reference:
            targets.append((reference, True))
    if caveat:
        targets.append((caveat, False, True))
    seen: set[tuple] = set()
    return [t for t in targets if not (t in seen or seen.add(t))]


async def take_proof(page: Page, targets: list[tuple[str, bool] | tuple[str, bool, bool]]
                     ) -> tuple[Proof | None, str | None]:
    """A still of the page with every target ringed, or why there is none.

    The page is scrolled so the first ring is in view, captured at the frozen
    viewport, and scrolled back. Password boxes are painted over, as for every
    picture of the page (`send_preview`)."""
    if not targets:
        return None, None
    try:
        found = await page.evaluate(RINGS_JS, [list(t) for t in targets])
    except PlaywrightError:
        return None, voice.NO_PROOF_PICTURE
    boxes = [b for b in found if b]
    if not boxes:
        return None, voice.NOT_ON_THIS_PAGE
    before = await page.evaluate("[scrollX, scrollY]")
    top = min(b["y"] for b in boxes)
    await page.evaluate("window.scrollTo({top: %d, left: 0, behavior: 'instant'})"
                        % max(0, int(top) - PROOF_ROOM))
    try:
        await page.evaluate(TWO_FRAMES_JS)
        # Measured again where the page now is: what moved or is hidden after
        # the scroll is not ringed where it was (2026-11-21).
        boxes = [b for b in await page.evaluate(RINGS_JS, [list(t) for t in targets])
                 if b and not b.get("covered")]
        at = await page.evaluate("[scrollX, scrollY]")
        shot = await capture_site(page, mask=PASSWORD_BOXES, mask_colour=MASK_COLOUR)
    except PlaywrightError:
        return None, voice.NO_PROOF_PICTURE
    finally:
        try:
            await page.evaluate(f"window.scrollTo({before[0]}, {before[1]})")
        except PlaywrightError:
            pass
    rings = []
    for b in boxes:
        x, y = int(b["x"] - at[0]), int(b["y"] - at[1])
        if y + b["h"] <= 0 or y >= 800:
            continue
        rings.append(Highlight(x=x, y=y, w=int(b["w"]), h=int(b["h"])))
    if not rings:
        return None, voice.NOT_ON_THIS_PAGE
    return Proof(screenshot=base64.b64encode(shot).decode("ascii"), rings=rings,
                 caption=voice.PROOF_CAPTION), None


async def follow_override(
    message: dict,
    rules: LevelRules | None,
    adapt: Callable[[Decision | None], Awaitable[None]],
) -> None:
    """A `level.override`: the person chose a level or handed it back, or the
    overlay's guard moved it because a step did not fit (`by: "overflow"`).

    Read wherever the backend is listening — while a step waits, and before a
    task has started — so a lock set on the home screen holds from the first
    step. One that does not parse is ignored, like any unknown message.
    """
    if rules is None or message.get("type") != "level.override":
        return
    try:
        override = LevelOverride.model_validate(message.get("payload") or {})
    except ValueError:
        return
    await adapt(rules.override(override.level, override.locked, override.by))


#: Whether a press is on a radio button (or its label, or a card holding exactly
#: one) that is already chosen.
_CHOSEN_JS = """e => {
  const own = e.matches('input[type=radio]') ? [e]
    : e.control ? [e.control] : [...e.querySelectorAll('input[type=radio]')];
  return own.length === 1 && own[0].type === 'radio' && own[0].checked;
}"""


async def already_chosen(page: Page, elements: list[Element], element_id: int) -> bool:
    """A press on a choice that is already made changes nothing on the page, so
    the check "did the page change" would call it a failure. Readings' checkout
    (2026-11-18): Cash On Delivery was chosen by the first press; the second
    "did not change at all", the planner took that for a failed choice and went
    round again until it stopped."""
    try:
        return bool(await resolve(page, elements, element_id).evaluate(_CHOSEN_JS, timeout=1500))
    except Exception:  # noqa: BLE001 - cannot tell: press it as before
        return False


async def attempt_move(
    page: Page, move: Move, input_values: dict[str, str], strategy: int, before: Snapshot,
    ready: Callable[[], Awaitable[None]] | None = None,
) -> str | None:
    """Run a Move's operations, then verify. None on success.

    `ready` is awaited before each operation, so a window put away partway
    through a step stops the next action rather than the step (`_Run.ready`).
    """
    # The lock (`safety.py`, 2026-11-19): whoever built this move, a change
    # nobody agreed to is not made, and on a live site neither is a press
    # whose words commit that the gate did not clear.
    locked = safety.refusal(move, live=not on_replica(page.url))
    if locked is not None:
        log.info("the lock refused a move: %s", kind_of(move))
        return locked
    for operation in move.operations:
        if ready is not None:
            await ready()
        if operation.kind == "open":
            # A page of this website only, by an address the planner checked
            # against the site's notes (2026-11-21). Nothing is pressed.
            here, there = urlsplit(page.url), urlsplit(urljoin(page.url, operation.value or ""))
            if there.scheme not in ("http", "https") or there.netloc != here.netloc:
                return "that page is not on this website"
            try:
                await page.goto(there.geturl(), wait_until="domcontentloaded",
                                timeout=OPEN_TIMEOUT_MS)
            except PlaywrightError as error:
                return f"could not open that page: {str(error).splitlines()[0]}"
            continue
        if operation.kind == "back":
            # The page before (2026-11-19): nothing on the page is pressed.
            try:
                went = await page.go_back(wait_until="domcontentloaded",
                                          timeout=OPEN_TIMEOUT_MS)
            except PlaywrightError as error:
                return f"could not go back: {str(error).splitlines()[0]}"
            if went is None:
                return "there is no page before this one"
            continue
        # Perceive fresh each time: the previous operation may have navigated.
        elements, now, _ = await perceive(page)
        # A checkout, payment or booking stage, by the address or a heading
        # (2026-11-24): there a press whose words say nothing is not taken
        # for a plain one (`safety.unknown_effect`).
        stage = safety.transaction_stage(page.url, [h.text for h in now.content.headings])

        # The element chosen, found again in this reading: never the number
        # alone, which names something else once the page has moved.
        element_id = fresh_id(elements, operation)
        if element_id is None or not any(e.id == element_id for e in elements):
            return f"could not find {operation.target.label!r} on the page"

        element = next(e for e in elements if e.id == element_id)
        # The lock again, on what the page holds now, not on what the move
        # calls it; and never a card or bank box, whatever cleared the move.
        locked = safety.refuses_element(operation.kind, element.label or "", move.cleared,
                                        live=not on_replica(page.url), element=element,
                                        stage=stage)
        if locked is None and operation.kind == "fill":
            try:
                completes = await resolve(page, elements, element_id).get_attribute(
                    "autocomplete", timeout=2000)
            except PlaywrightError:
                completes = None
            if safety.is_payment_box(element.label or "", element.name or "",
                                     completes or ""):
                locked = (f"SIMBA never types into {element.label or 'a card box'!r}: "
                          "card details are yours to type")
        if locked is not None:
            log.info("the lock refused an operation: %s", operation.kind)
            return locked
        value, refusal = resolve_value(element, operation, input_values)
        if refusal is not None:
            return refusal

        if (operation.kind == "click" and len(move.operations) == 1
                and await already_chosen(page, elements, element_id)):
            log.info("choice already made: nothing to press")
            return None

        # Only what clicks can be stopped by something on top (BUGS.md O3,
        # 2026-11-19: OLX dims the page behind its suggestions once its search box
        # has text in it). Typing the first way (`fill`) into a box that takes
        # typing, choosing from a list the page draws itself, and a key press do
        # not click, so a cover does not stop them.
        clicks = operation.kind == "click" or (operation.kind == "fill" and (
            strategy != 0 or await _read_only(page, elements, element_id)))
        # The second try at a plain link (it only opens another page: an
        # address, no script) is not stopped by a cover (2026-11-20, FCCU live:
        # "Bachelor's Programs" sits in a menu that opens only on hover, and the
        # page's banner lies over it). Following a link is what the person does
        # by opening the menu; it changes nothing, and the lock above has
        # already refused any link whose words commit.
        if clicks and strategy != 0 and operation.kind == "click" \
                and await _plain_link(page, elements, element_id):
            clicks = False
        if clicks:
            covered = await covering(page, element)
            if covered is not None:
                return covered

        try:
            await act(page, elements, element_id, operation, value, strategy)
        except PlaywrightError as error:
            first_line = str(error).split("\n")[0]
            return f"{operation.kind} on {operation.target.label!r} failed: {first_line}"

        if operation.kind == "fill":
            typed = await verify_typed(page, element_id, element, value)
            if typed is not None:
                return typed
        if operation.kind == "select":
            chosen = await verify_chosen(page, element_id, value)
            if chosen is not None:
                return chosen

    # Typing and key presses change no URL, title or label, so a move made
    # only of those is verified by the read-back above and nothing else.
    # Demanding a page change here would fail every correctly typed field. A
    # move that clicks, or that states an expectation of its own, still has to
    # prove it on the page — and so does a move of presses alone, which has no
    # read-back to stand on.
    kinds = {operation.kind for operation in move.operations}
    only_input = kinds <= {"fill", "press", "select"} and bool(kinds & {"fill", "select"})
    if only_input and move.expect == Expectation():
        return None

    return await verify(page, before, move.expect, patient=move.changes)


async def _plain_link(page: Page, elements: list[Element], element_id: int) -> bool:
    """Whether an element is a link that only opens another web page: an
    `<a>` with an http(s) address of its own, not `#` or a script. Unknown
    counts as not."""
    try:
        return bool(await resolve(page, elements, element_id).evaluate(
            "e => e.tagName === 'A' && /^https?:/i.test(e.href || '')"
            " && !(e.getAttribute('href') || '').startsWith('#')"
            " && (e.getAttribute('target') || '') !== '_blank'", timeout=3000))
    except PlaywrightError:
        return False


async def _read_only(page: Page, elements: list[Element], element_id: int) -> bool:
    """Whether a box is read-only, so the first way of typing clicks it
    (`act`). Unknown counts as read-only: then it is checked for a cover."""
    try:
        return bool(await resolve(page, elements, element_id).evaluate(
            "e => !!e.readOnly", timeout=3000))
    except PlaywrightError:
        return True


#: How often a run goes back to put right what a website said it refused.
MOST_REFUSALS_RIGHTED = 2

#: In `covering`'s refusal: the click was never made.
NOT_LANDED = "so a click there cannot land"

#: The sentences of a covering message worth saying to the person; never its
#: other lines (a name the site greets them with).
_COVER_SAYS = re.compile(r"session|expired|log ?in|sign ?in|error|fail|try again|not available"
                         r"|unavailable|maintenance|please", re.IGNORECASE)

_COVER_JS = """() => {
  const big = [...document.querySelectorAll('body *')].filter(e => {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return (s.position === 'fixed' || s.position === 'absolute') && +s.zIndex >= 1000
      && s.display !== 'none' && s.visibility !== 'hidden'
      && r.width * r.height >= 0.5 * innerWidth * innerHeight && (e.innerText || '').trim();
  });
  if (!big.length) return '';
  const top = big.sort((a, b) => +getComputedStyle(b).zIndex - +getComputedStyle(a).zIndex)[0];
  const copy = top.cloneNode(true);
  copy.querySelectorAll('button, a, input, select').forEach(e => e.remove());
  return copy.textContent || '';
}"""


#: What a website says over the page when it has signed the person out
#: (2026-11-28, R25: Pakistan Railways' "Your session has expired. Please log in
#: again!").
SESSION_ENDED = re.compile(r"session (has )?(expired|ended|timed out)|log ?in again|"
                           r"sign ?in again|re-?login", re.IGNORECASE)


async def open_sign_in(page: Page) -> bool:
    """Press the website's own Re-login or Log in, the one in sight, so its
    sign-in form is open when it is handed to the person. Opening a form only:
    no details typed. True once a password box shows."""
    for role in ("button", "link"):
        found = page.get_by_role(role, name=helpme.SIGN_IN_PRESS)
        try:
            for index in range(min(await found.count(), 4)):
                target = found.nth(index)
                if await target.is_visible():
                    await target.click(timeout=3000)
                    return await helpme.wait_for_sign_in(page)
        except PlaywrightError:
            continue
    return False


async def cover_text(page: Page) -> str:
    """What the thing covering the page says, its plain sentences only."""
    try:
        text = " ".join(str(await page.evaluate(_COVER_JS) or "").split())
    except PlaywrightError:
        return ""
    kept = [part for part in re.split(r"(?<=[.!?])\s+", text) if _COVER_SAYS.search(part)]
    return " ".join(kept)[:200]


async def covering(page: Page, element: Element) -> str | None:
    """Refuse to act on an element something is sitting on top of.

    Asked per element and per attempt, because the thing this catches appears
    *between* perceiving and acting: a dropdown the previous operation opened
    is not in the perceive that chose this element.

    The refusal is narrower than the detection deliberately. `analyse` reports
    anything overlapping the target at all, however slightly; this only stops
    the move when the blocker covers the point a click would actually land on.
    An overlap at the edge of a bounding box does not stop a click, and
    refusing there would fail moves that would have worked.
    """
    report = await blockers_for_target_async(page, element)
    if not report.blockers:
        return None
    if element.backend_node_id not in report.occluded_ids:
        return None
    blocker = report.target_blockers[0] if report.target_blockers else report.blockers[0]
    return (
        f"{element.label or 'the element'} is covered by something else "
        f"({blocker.reason}), {NOT_LANDED}"
    )


@dataclass(frozen=True)
class FilledValue:
    """A value this run put into a field, and where it put it."""

    role: str
    label: str
    value: str
    url: str


async def record_fills(page: Page, move: Move) -> list[FilledValue]:
    """What the fields a move filled actually hold, now that it has finished.

    Read from the page rather than taken from the plan: the point is to
    capture what is really there at the end of a successful step, so that the
    next step can be told if it stopped being there.
    """
    fills = [o for o in move.operations if o.kind == "fill"]
    if not fills:
        return []
    elements, _, _ = await perceive(page)
    recorded: list[FilledValue] = []
    for operation in fills:
        element_id = pick(elements, operation.target)
        if element_id is None:
            continue
        element = next(e for e in elements if e.id == element_id)
        if element.is_password:
            continue  # never hold a secret in run state, not even to check it
        try:
            actual = await resolve(page, elements, element_id).input_value()
        except PlaywrightError:
            continue
        if actual:
            recorded.append(
                FilledValue(
                    role=element.role, label=element.label, value=actual, url=page.url
                )
            )
    return recorded


async def recommitted(page: Page, filled: list[FilledValue], move: Move,
                      holds: tuple[FieldValue, ...] = ()) -> list[FilledValue]:
    """What the boxes hold after a move that chose from a list.

    Typing "LAH" and choosing "LAHORE CANTT" from the list it opens is one
    answer given in two moves, and the box then holds the choice. A box whose
    typed words are in the chosen option's words is read again, and holds
    that from now on; every other box is checked as before. A planner that
    types and chooses in one move never needed this (`TripPlanner` declares
    the station it chose); one that keeps them apart does (`routine_plan`).

    **Never past what the task declares.** A box the task names a value for
    (`About.holds`) is recommitted only to a value that is that value. A
    search typed toward Multan when the person asked for Peshawar still lapses
    at the next look, and the wrong search is never sent (`test_trip.py`).
    """
    chosen = [o.target.label.casefold() for o in move.operations
              if o.kind == "click" and o.target.role == "option" and o.target.label]
    if not chosen or not filled:
        return filled
    elements, _, _ = await perceive(page)
    kept: list[FilledValue] = []
    for record in filled:
        typed = record.value.casefold().strip()
        if not typed or not any(typed in label for label in chosen):
            kept.append(record)
            continue
        element_id = pick(elements, Target(record.role, record.label))
        try:
            now = (await resolve(page, elements, element_id).input_value()
                   if element_id is not None else None)
        except PlaywrightError:
            now = None
        declared = [held for held in holds if held.label == record.label]
        if now and all(held.accepts(now) for held in declared):
            kept.append(replace(record, value=now))
        else:
            kept.append(record)
    return kept


_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%d %B %Y",
                 "%d %b %Y", "%B %d, %Y", "%b %d, %Y", "%d %B", "%B %d", "%d %b", "%b %d")


def _as_date(text: str):
    """A date as a box may write it, or None. Without a year: the year of the
    other one it is compared with is the one meant (see `same_date`)."""
    import datetime

    text = " ".join((text or "").replace(",", ", ").split())
    for form in _DATE_FORMATS:
        try:
            return datetime.datetime.strptime(text, form).date(), "%Y" in form
        except ValueError:
            continue
    return None


def same_date(typed: str, actual: str) -> bool:
    """Whether a box now shows the date that was typed, written another way
    (2026-11-21 and 21-11-2026; "21 November" and 21-11-2026). A date picker
    rewrites what it is given, which is the date being set, not undone."""
    one, two = _as_date(typed), _as_date(actual)
    if one is None or two is None:
        return False
    (a, a_year), (b, b_year) = one, two
    if a_year and b_year:
        return a == b
    return (a.month, a.day) == (b.month, b.day)


async def lapsed_value(
    page: Page, recorded: list[FilledValue], holds: tuple[FieldValue, ...] = ()
) -> tuple[FilledValue, str] | None:
    """The first value this run typed that has since stopped being there.

    Reading a field back the instant after typing proves the keystrokes
    arrived. It does not prove the value *stays*, and on a real page that is a
    different question: a component-framework combobox clears its own input on
    blur unless a choice was committed, so a field can verify correctly and be
    empty by the time the step that depends on it runs. Verification that only
    ever looks at the moment of typing cannot see that. This looks again at
    the next perceive.

    A field that has gone from the page entirely is not a failure — the page
    navigated, which is the page-level check's business, not this one.

    **A field that now holds exactly what the task declared for it is not a
    failure either** (`holds`, from `Task.about.holds`). A page often commits
    a value by rewriting it: the live railways picker takes a typed
    `2026-10-15` and, once the day is picked, writes back `15-10-2026`. That
    is the value being set, not undone, and on 2026-09-17 this check stopped
    an LLM run with a correct form because it compared against the typed
    string alone (EVALUATION.md, 2026-09-17b).

    Nothing else is loosened. The record keeps the typed value, so a field
    accepted this way is still checked at every later look, and anything but
    the declared value is a lapse. A field the task did not declare gets no
    such allowance, and a reformat there still reads as a lapse — which is
    where an LLM planner, typing into whatever it chooses, usually is. See
    DECISIONS.md.
    """
    watching = [record for record in recorded if record.url == page.url]
    if not watching:
        return None

    # One read for every record, not one each. `perceive` is three CDP calls
    # plus a full snapshot parse — cheap once, and paid per watched field when
    # it sat inside the loop. All the records are being checked against the
    # same instant anyway, so re-reading between them was never buying
    # freshness, only latency.
    elements, _, _ = await perceive(page)

    for record in watching:
        element_id = pick(elements, Target(record.role, record.label))
        if element_id is None:
            continue
        try:
            actual = await resolve(page, elements, element_id).input_value()
        except PlaywrightError:
            continue
        if actual == record.value:
            continue
        if any(held.label == record.label and held.accepts(actual) for held in holds):
            continue
        if same_date(record.value, actual):
            continue
        return record, (
            f"{record.label!r} no longer holds what I put in it — it held "
            f"{record.value!r} and now holds {actual!r}"
        )
    return None


async def durability_failure(
    page: Page, recorded: list[FilledValue], holds: tuple[FieldValue, ...] = ()
) -> str | None:
    """`lapsed_value`, as just the message."""
    lapse = await lapsed_value(page, recorded, holds)
    return lapse[1] if lapse is not None else None


def resolve_value(
    element: Element, operation: Operation, input_values: dict[str, str]
) -> tuple[str, str | None]:
    """Vault values beat anything a planner supplied. Returns (value, refusal)."""
    if operation.kind == "press":
        # A key name, not data. It never comes from the vault and never comes
        # from the user's answers — "Enter" is part of the plan, not an input.
        return operation.value or "", None
    if operation.kind not in ("fill", "select"):
        return "", None

    key = operation.value_key or element.name
    # An answer that says nothing is not an answer. The overlay sends every
    # field of the step as it stands, and an LLM-planned step shows its field
    # empty — the model's value is not put in the box for the person to
    # confirm. So pressing "Yes, do that" without typing used to send `""`
    # and, on any input carrying a `name`, replace what the model chose: the
    # field was filled with nothing and read back as nothing, successfully.
    # A password with no answer falls through to the refusal below, which is
    # where it belongs.
    if key and input_values.get(key):
        return input_values[key], None
    if element.is_password:
        return "", (
            f"no vault value for {element.label!r}, and a password is never "
            f"filled from anything a planner supplied"
        )
    return operation.value or "", None


#: What a list the page draws itself holds: its value and the chosen option's words.
CHOSEN_JS = "s => [s.value, s.selectedOptions[0] ? s.selectedOptions[0].text.trim() : '']"


async def verify_chosen(page: Page, element_id: int, expected: str) -> str | None:
    """A choice from a list is checked by reading back what the list holds,
    as a typed value is (2026-11-04): choosing changes nothing perception
    compares, so the page-level check would call it no change."""
    elements, _, _ = await perceive(page)
    if not any(e.id == element_id for e in elements):
        return None  # the page moved on; the page-level check will judge that
    try:
        held = await resolve(page, elements, element_id).evaluate(CHOSEN_JS)
    except PlaywrightError as error:
        return f"could not read what the list holds: {str(error).splitlines()[0]}"
    if expected in held:
        return None
    return f"expected the list to hold {expected!r}, it holds {held[1]!r}"


async def verify_typed(
    page: Page, element_id: int, element: Element, expected: str
) -> str | None:
    """A typed value is verified by reading it back, not by assuming."""
    elements, _, _ = await perceive(page)
    # The same number on a page that moved on names something else (Readings:
    # a search's results put a "View All" link where the box was, 2026-11-17):
    # the page-level check will judge that.
    if not any(e.id == element_id and e.role == element.role and e.label == element.label
               for e in elements):
        return None
    try:
        actual = await resolve(page, elements, element_id).input_value(timeout=5000)
    except PlaywrightError as error:
        return f"could not read back what was typed: {str(error).splitlines()[0]}"
    if actual == expected:
        return None
    if element.is_password:
        # Never put a secret, or a near-miss of one, into a message or a log.
        return "the password field did not take the value"
    return f"expected the field to hold {expected!r}, it holds {actual!r}"
