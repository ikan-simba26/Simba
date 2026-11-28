"""Pakistan Railways' checkout, after the passenger page (2026-11-28).

Read from the website's own code (www.pakrailways.gov.pk, its Vue chunks for
/booking, /seat and /pay), not guessed:

* **/booking "Next"** only checks the passengers and opens /seat (`nextBtn`:
  `checkUserBuyTickets`, `checkRedundantLockSeat`, then `$router.push("/seat")`).
  Nothing is held or ordered, so it gets no final screen (`only_goes_to_seats`).
* **/seat** is a picture of each coach (an SVG). A free seat has a pointer
  cursor and is green, or red when the website recommends it; a click opens
  "Choose the passenger" with Confirm (`#seatConfirm`). **"Submit orders"**
  (`#sub`, `LockSeat`) holds the seats as an unpaid order with a number and
  opens /pay: that is a change, and keeps its final screen. The AI planner
  cannot read a seat picture, so SIMBA takes the website's recommended seat by
  code (`choose_seats`) and says which on the final screen.
* **/pay** shows the ticket, tabs of payment companies (Jazz Cash, Easypaisa,
  UBL, HBL, Time Pay) and in each its ways (Mobile Account, Credit/Debit Card,
  Cash Shop), each with its own service charge, the total and the minutes left
  to pay. **"Pay"** (`#pay`, `money`) asks the website for the payment
  company's page and opens it in a new window, which SIMBA loads in the same
  view; there the person types the card (the help-me step) and SIMBA presses
  that page's Pay only on "Pay now". The ways are read from the page's own
  state (`WAYS_JS`), asked of the person, and pressed by code (`choose_way`).
* **My orders** (/order/all) says whether the order is Paid, Ticketing,
  Ticketed or still Unpaid: the payment is checked there (`order_status`),
  because the page that would have waited for it is gone once the payment
  company's page is opened in its place.

Nothing here types, reads or keeps a card or a wallet number."""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

log = logging.getLogger("simba.orchestrator")

RAIL_SITE = "pakrailways.gov.pk"
ORDERS_URL = "https://www.pakrailways.gov.pk/order/all"
#: The id prefix of a way to pay in the person's answer.
WAY_PREFIX = "railpay:"
#: The website's words for its ways, by its method code, when the card's own
#: words cannot be read (`pay.jazzMob`, `pay.cre_de_card`, `pay.jazzShop`).
METHOD_WORDS = {"1": "Mobile Account", "2": "Credit/Debit Card", "3": "Cash Shop"}
#: A press on /booking that only moves on to the seats.
NEXT_WORDS = re.compile(r"^\s*next\s*$", re.IGNORECASE)
SUBMIT_WORDS = re.compile(r"^\s*submit orders?\s*$", re.IGNORECASE)
PAY_BUTTON_WORDS = re.compile(r"^\s*pay\s*$", re.IGNORECASE)
#: Boxes for military passengers only, by the website's own classes (its /train
#: and /booking chunks): the class dialog's "Rank:" list, and the passenger
#: page's Rank, Count and Military Coupon. A rank chosen makes the coupon
#: required ("Please enter Military Coupon!"); with none, the site asks for
#: neither, and Confirm clears a rank kept from before.
MILITARY_JS = "el => !!el.closest('.rank-selector, .rank-select, .military-form-item')"
#: A goal that says the person is in the forces: then the Rank is theirs to choose.
MILITARY_GOAL = re.compile(
    r"\b(military|army|navy|air force|armed forces|soldiers?|officers?|rank|"
    r"military coupon|fauji)\b", re.IGNORECASE)


async def military_box(locator) -> bool:
    """Whether this element is one of the military passengers' boxes."""
    try:
        return bool(await locator.evaluate(MILITARY_JS, timeout=2000))
    except Exception:  # noqa: BLE001 - a box that will not say is not one
        return False


#: The website's own words when a search has no train (its toast).
NO_TRAINS_WORDS = re.compile(r"\bno trains? (information|found|available)\b", re.IGNORECASE)
#: My orders' words for an order's state, most settled first.
ORDER_STATES = (
    ("ticketed", re.compile(r"\bticketed\b", re.IGNORECASE)),
    ("ticketing", re.compile(r"\bticketing\b", re.IGNORECASE)),
    ("paid", re.compile(r"\bpaid\b", re.IGNORECASE)),
    ("unpaid", re.compile(r"\bunpaid\b", re.IGNORECASE)),
    ("cancelled", re.compile(r"\bcancel(l)?ed\b", re.IGNORECASE)),
)
PAID_STATES = ("ticketed", "ticketing", "paid")


def on_railways(url: str | None) -> bool:
    host = (urlsplit(url or "").hostname or "").lower()
    return host == RAIL_SITE or host.endswith("." + RAIL_SITE)


def stage(url: str | None) -> str:
    """"booking", "seat", "pay", "orders" or "" for any other page."""
    if not on_railways(url):
        return ""
    path = (urlsplit(url or "").path or "").rstrip("/").lower()
    for name in ("booking", "seat", "pay"):
        if path.endswith("/" + name):
            return name
    return "orders" if "/order" in path else ""


def only_goes_to_seats(url: str, label: str) -> bool:
    """A press of "Next" on the passenger page: it checks and opens the seats,
    nothing more (the website's `nextBtn`)."""
    return stage(url) == "booking" and bool(NEXT_WORDS.match(label or ""))


# --- the seats ---------------------------------------------------------------

#: The seat page's own state: the passengers' seats, and the free seats of the
#: coach shown. Read, never written.
SEATS_JS = r"""
() => {
  const sub = document.querySelector('#sub');
  let v = sub && sub.__vue__;
  while (v && !(v.$data && 'nameArr' in v.$data && 'capacityList' in v.$data)) v = v.$parent;
  if (!v) return null;
  const rows = (v.nameArr || []).map(p => ({
    seat: String(p.seatName || ''), coach: String(p.coachNo || ''), held: !!p.disable}));
  const free = [];
  for (const s of (v.capacityList || [])) {
    if (!s || !s.seatNumber || s.selected) continue;
    const id = String(s.elementId || '').replace('#', '@');
    const el = id ? document.getElementById(id) : null;
    if (!el || !/pointer/.test(el.getAttribute('style') || '')) continue;
    if (el.getClientRects().length === 0) continue;
    free.push({id, seat: String(s.elementId).split('#')[1] || '', recommended: !!s.isRecommended});
  }
  const coaches = [...document.querySelectorAll('.navSeat .el-tabs__item')].map(t => ({
    id: t.id, active: t.classList.contains('is-active'),
    vacant: Number(((t.textContent || '').match(/Vacant\s*:\s*(\d+)/i) || [0, 0])[1])}));
  return {rows, free, coaches, dialog: !!v.dialogVisible,
          submit: !!sub && !sub.disabled && !sub.classList.contains('is-disabled')};
}
"""


@dataclass(frozen=True)
class Seats:
    rows: list[dict]
    free: list[dict]
    coaches: list[dict]
    dialog: bool
    submit: bool

    @property
    def unseated(self) -> int:
        return sum(1 for r in self.rows if not r.get("seat"))

    def said(self) -> str:
        return "; ".join(f"Coach {r['coach']}, seat {r['seat']}" for r in self.rows
                         if r.get("seat"))


async def seats(page: Page) -> Seats | None:
    try:
        got = await page.evaluate(SEATS_JS)
    except PlaywrightError:
        return None
    if not got:
        return None
    return Seats(rows=got["rows"], free=got["free"], coaches=got["coaches"],
                 dialog=bool(got["dialog"]), submit=bool(got["submit"]))


async def _click(page: Page, selector: str) -> bool:
    """A press on the page's own element, brought to the middle of the view
    first: scrolled only "into view", a seat at the top of the picture sits
    under the website's fixed header, which takes the click (2026-11-28 live,
    seat 70B under the menu's "nav-item"). If something still covers it, the
    click is sent to the element itself, which is where the website listens."""
    target = page.locator(selector).first
    try:
        await target.evaluate("e => e.scrollIntoView({block: 'center', inline: 'center'})",
                              timeout=3000)
    except PlaywrightError:
        pass
    try:
        await target.click(timeout=4000)
        return True
    except PlaywrightError as error:
        log.info("railways: a press covered (%.80s), sent to the element", str(error))
    try:
        await target.dispatch_event("click", timeout=3000)
        return True
    except PlaywrightError:
        return False


async def choose_seats(page: Page, wait_s: float = 12.0) -> Seats | None:
    """A seat for every passenger without one: the website's recommended
    seat first, else any free one, in the coach shown, else the next coach
    with seats free. Each click is confirmed in the website's own "Choose the
    passenger". The seats as the page then states them, or None when they
    could not be chosen (the planner goes on as before). Nothing is held
    until "Submit orders", which keeps its final screen."""
    tried_coaches: set[str] = set()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_s
    state = await seats(page)
    while state is not None and loop.time() < deadline:
        if state.unseated == 0:
            log.info("railways: seats chosen (%d)", len(state.rows))
            return state
        if state.dialog:
            await _click(page, "#seatConfirm")
            await asyncio.sleep(0.6)
        elif state.free:
            pick = next((s for s in state.free if s["recommended"]), state.free[0])
            log.info("railways: a seat, %s", "the recommended one" if pick["recommended"]
                     else "a free one")
            # The seat's group first: the website listens on it and on its box
            # (its `getSvg`: "v-on:click" on both), and the seat's number is
            # drawn over the box, so a press on the box alone lands on the
            # number, which is not inside it (2026-11-28, read live).
            group = pick["id"].replace("@", "#", 1)
            if not await _click(page, f'[id^="{group}%"], [id="{pick["id"]}"]'):
                return None
            # The website waits 300 ms before it opens "Choose the passenger".
            await asyncio.sleep(0.8)
        else:
            # The seat picture may still be coming; else another coach.
            active = next((c["id"] for c in state.coaches if c["active"]), "")
            tried_coaches.add(active)
            other = next((c for c in state.coaches if c["vacant"] > 0
                          and c["id"] not in tried_coaches and not c["active"]), None)
            if other is not None and loop.time() > deadline - wait_s + 3:
                log.info("railways: no free seat shown, another coach")
                tried_coaches.add(other["id"])
                await _click(page, f'[id="{other["id"]}"]')
            await asyncio.sleep(1.0)
        state = await seats(page)
    log.info("railways: seats not chosen by code")
    return None


# --- the ways to pay ---------------------------------------------------------

#: The pay page's own state: every way it offers, with its service charge and
#: the total that way, the way chosen, the total, the time left. Read only.
#: Hidden tabs are read by textContent (innerText of a hidden tab is empty).
WAYS_JS = r"""
() => {
  const pay = document.querySelector('#pay');
  let v = pay && pay.__vue__;
  while (v && !(v.$data && 'avail' in v.$data && 'payment' in v.$data)) v = v.$parent;
  if (!v) return null;
  const ways = [];
  for (const p of (v.avail || [])) {
    const platform = String(p.availablePlatform);
    const tab = document.getElementById('tab-' + platform);
    const pane = document.getElementById('pane-' + platform);
    const cards = pane ? [...pane.querySelectorAll('.payCard')] : [];
    (p.availableMethods || []).forEach((m, j) => {
      const card = cards[j];
      const span = card ? card.querySelector('.pay-type span') : null;
      ways.push({platform, method: String(m.method), index: j,
                 company: ((tab && tab.textContent) || '').trim(),
                 kind: platform === '5' ? '' : ((span && span.textContent) || '').trim(),
                 charge: String(m.serviceCharge), total: Number(m.totalFare).toFixed(2)});
    });
  }
  return {ways,
          chosen: {platform: String(v.payment.paymentPlatform || ''),
                   method: String(v.payment.paymentType || '')},
          total: Number(v.totalFare || 0).toFixed(2), time: String(v.time || ''),
          paying: !!v.isPaying, ready: !v.load};
}
"""


@dataclass(frozen=True)
class Way:
    platform: str
    method: str
    index: int
    company: str
    kind: str
    charge: str
    total: str

    @property
    def key(self) -> str:
        return f"{WAY_PREFIX}{self.platform}:{self.method}"

    @property
    def name(self) -> str:
        if self.platform == "5":  # Time Pay: the company is the way
            return self.company
        kind = self.kind or METHOD_WORDS.get(self.method, "")
        return f"{self.company} {kind}".strip()

    @property
    def button(self) -> str:
        return f"{self.name}, Rs.{_money(self.total)}"


@dataclass(frozen=True)
class PayPage:
    ways: list[Way]
    chosen: tuple[str, str]
    total: str
    time: str
    paying: bool
    ready: bool


def _money(value: str) -> str:
    try:
        return f"{float(value):,.2f}"
    except ValueError:
        return value


async def pay_page(page: Page) -> PayPage | None:
    try:
        got = await page.evaluate(WAYS_JS)
    except PlaywrightError:
        return None
    if not got:
        return None
    ways = [Way(**w) for w in got["ways"]]
    return PayPage(ways=ways, chosen=(got["chosen"]["platform"], got["chosen"]["method"]),
                   total=got["total"], time=got["time"], paying=bool(got["paying"]),
                   ready=bool(got["ready"]))


async def ways_shown(page: Page, wait_s: float = 10.0) -> PayPage | None:
    """The pay page once its ways have arrived (they come a moment after it)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_s
    while True:
        found = await pay_page(page)
        if (found is not None and found.ways and found.ready) or loop.time() >= deadline:
            return found
        await asyncio.sleep(0.5)


async def choose_way(page: Page, way: Way) -> bool:
    """Press the company's tab, then its way, as a person would; True once
    the page's own state says that way is chosen."""
    for _ in range(2):
        await _click(page, f'[id="tab-{way.platform}"]')
        await asyncio.sleep(0.5)
        await _click(page, f'[id="pane-{way.platform}"] .payCard >> nth={way.index}')
        await asyncio.sleep(0.5)
        now = await pay_page(page)
        if now is not None and now.chosen == (way.platform, way.method):
            log.info("railways: way to pay chosen, %s", way.name)
            return True
    log.info("railways: the way to pay did not take")
    return False


# --- after paying ------------------------------------------------------------

#: The order the run made, and its line in My orders.
ORDER_JS = r"""
() => {
  let no = null;
  try { no = JSON.parse(localStorage.getItem('orderNo') || 'null'); } catch (e) {
    no = localStorage.getItem('orderNo'); }
  const text = document.body ? document.body.innerText : '';
  if (!no) return {no: '', line: ''};
  const at = text.indexOf(String(no));
  if (at < 0) return {no: String(no), line: ''};
  // Up to the next order's number, so its state is not read as this one's.
  const rest = text.slice(at + String(no).length);
  const next = rest.search(/Order No/i);
  return {no: String(no), line: String(no) + (next < 0 ? rest.slice(0, 600) : rest.slice(0, next))};
}
"""


@dataclass(frozen=True)
class Order:
    number: str
    state: str  # one of ORDER_STATES' names, or "" when My orders does not say

    @property
    def paid(self) -> bool:
        return self.state in PAID_STATES


def state_of(line: str) -> str:
    for name, words in ORDER_STATES:
        if words.search(line or ""):
            return name
    return ""


async def _read_order(page: Page, wait_s: float) -> dict:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_s
    found: dict = {}
    while loop.time() < deadline:
        try:
            found = await page.evaluate(ORDER_JS) or {}
        except PlaywrightError:
            found = {}
        if found.get("no") and found.get("line"):
            break
        await asyncio.sleep(1.0)
    return found


async def order_status(page: Page, wait_s: float = 20.0, settle_s: float = 45.0) -> Order | None:
    """The run's order as My orders states it, read on the website itself.
    Opens My orders; None when there is no order number to look for. A
    payment company tells the website a moment after it is paid, so an order
    still unpaid is read again, the page reloaded, for up to `settle_s`."""
    try:
        await page.goto(ORDERS_URL, timeout=30_000)
    except PlaywrightError:
        log.info("railways: My orders did not open")
        return None
    loop = asyncio.get_running_loop()
    deadline = loop.time() + settle_s
    found = await _read_order(page, wait_s)
    state = state_of(found.get("line", ""))
    while found.get("no") and state not in PAID_STATES and loop.time() < deadline:
        await asyncio.sleep(5.0)
        try:
            await page.reload(timeout=30_000)
        except PlaywrightError:
            break
        found = await _read_order(page, wait_s) or found
        state = state_of(found.get("line", ""))
    if not found.get("no"):
        return None
    log.info("railways: order in My orders, %s", state or "state not said")
    return Order(number=found["no"], state=state)
