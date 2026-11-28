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
import weakref
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

log = logging.getLogger("simba.orchestrator")

RAIL_SITE = "pakrailways.gov.pk"
ORDERS_URL = "https://www.pakrailways.gov.pk/order/all"
RAILWAYS_BUY_URL = "https://www.pakrailways.gov.pk/buy"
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
#: The website's check before a booking (its class dialog's Confirm, 2026-11-29,
#: live): `checkUserBuyTickets` answers code 500 with "E0109" when the account
#: already has an order not yet paid ("please process the order first"), and the
#: dialog then does nothing at all, with no message. One unpaid order at a time.
BUY_CHECK_PATH = "/order/checkUserBuyTickets"
UNPAID_ORDER_CODE = "E0109"
_buy_checks: "weakref.WeakKeyDictionary[Page, dict]" = weakref.WeakKeyDictionary()


def watch_buy_check(page: Page) -> None:
    """Listen, once per page, for the website's answer to its booking check.
    Only its code and short message code are kept: nothing else of the reply."""
    if page in _buy_checks:
        return
    state: dict = {"refused": None}
    _buy_checks[page] = state

    async def on_response(response) -> None:
        if BUY_CHECK_PATH not in response.url:
            return
        try:
            body = await response.json()
        except Exception:  # noqa: BLE001 - a reply that is not JSON says nothing
            return
        code = body.get("code") if isinstance(body, dict) else None
        state["refused"] = None if code == 200 else str(body.get("msg") or code)
        if state["refused"]:
            log.info("railways: the booking check refused: %s", state["refused"][:40])

    page.on("response", on_response)


def buy_refused(page: Page) -> str | None:
    """The website's last refusal of a booking check, if it refused."""
    state = _buy_checks.get(page)
    return state["refused"] if state else None


def has_unpaid_order(page: Page) -> bool:
    """Whether the website refused a booking because an order is unpaid. Said
    once: the refusal is then forgotten, so the next run (after the person has
    paid or cancelled it) is not stopped by an old answer."""
    if UNPAID_ORDER_CODE not in (buy_refused(page) or ""):
        return False
    _buy_checks[page]["refused"] = None
    return True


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
    nothing more (the website's `nextBtn`). Or the class dialog's "Confirm" on
    the ticket page (2026-11-29): it asks whether the account may book and
    opens the passenger page (`backSeatPage`); nothing is held or ordered."""
    if stage(url) == "booking" and bool(NEXT_WORDS.match(label or "")):
        return True
    path = (urlsplit(url or "").path or "").rstrip("/").lower()
    return on_railways(url) and path.endswith("/buy") and bool(CONFIRM_WORDS.match(label or ""))


# --- the account's rules ------------------------------------------------------

#: The website's own settings for orders (its store, `basicData.trainBasicInfo`,
#: read 2026-11-29): an unpaid order is cancelled by the website this many
#: minutes after it was made, and an account may cancel this many a day.
ORDER_RULES_JS = r"""() => {
  const app = document.querySelector('#app');
  const g = app && app.__vue__ && app.__vue__.$store && app.__vue__.$store.getters;
  return g ? {expiry: g.unpaidOrderExpiration, cancels: g.cancelOrderCountPerDay} : null;
}"""
#: As the website said on 2026-11-29, for a page whose store cannot be read.
UNPAID_EXPIRY_MIN = 30
CANCELS_PER_DAY = 3


async def order_rules(page: Page) -> tuple[int, int]:
    """(minutes an unpaid order is kept, cancellations allowed a day), as the
    website says; its 2026-11-29 values when they cannot be read."""
    try:
        raw = await page.evaluate(ORDER_RULES_JS)
    except PlaywrightError:
        raw = None
    def number(value: object, fallback: int) -> int:
        try:
            n = int(str(value))
        except (TypeError, ValueError):
            return fallback
        return n if 0 < n < 24 * 60 else fallback
    raw = raw or {}
    return number(raw.get("expiry"), UNPAID_EXPIRY_MIN), number(raw.get("cancels"), CANCELS_PER_DAY)


# --- an unpaid order in the way ---------------------------------------------------

#: The website's list of orders not yet paid ("Undone", its /order/undone).
#: Each row: the order's number, "Unpaid", its Cancel (`button.esc`, disabled
#: once cancelled) and its Pay (`button.buy`). Cancel asks first in the
#: website's own box ("Are you sure you want to cancel this order? Each account
#: can only be cancelled N times a day, and tickets cannot be purchased on the
#: same day after exceeding N times", Yes / No), then `/order/cancelOrder`.
UNDONE_URL = "https://www.pakrailways.gov.pk/order/undone"
CANCEL_PREFIX = "railcancel:"
UNPAID_JS = r"""() => {
  const number = /\b[A-Z]{0,2}\d{9,}\b/;
  const rows = [];
  for (const b of document.querySelectorAll('button.esc')) {
    if (b.disabled || b.offsetParent === null) continue;
    let row = b;
    for (let i = 0; i < 8 && row && !number.test(row.innerText || ''); i++) row = row.parentElement;
    if (!row) continue;
    const text = (row.innerText || '').replace(/\s+/g, ' ').trim();
    const found = text.match(number);
    if (found && !rows.some(r => r.orderNo === found[0])) rows.push({orderNo: found[0], text});
  }
  return rows;
}"""
#: Numbers a row may hold that are the person's, never shown back: a CNIC, a phone.
_PRIVATE_NUMBERS = re.compile(r"\b\d{5}-?\d{7}-?\d\b|\b(?:\+?92|0)3\d{2}-?\d{7}\b")


@dataclass(frozen=True)
class UnpaidOrder:
    order_no: str
    summary: str

    @property
    def key(self) -> str:
        return f"{CANCEL_PREFIX}{self.order_no}"


def on_undone(url: str | None) -> bool:
    path = (urlsplit(url or "").path or "").rstrip("/").lower()
    return on_railways(url) and path.endswith("/order/undone")


async def unpaid_orders(page: Page, wait_s: float = 10.0) -> list[UnpaidOrder]:
    """The orders not yet paid that the website lets the person cancel, once
    its list has arrived (it is fetched after the page opens)."""
    rows: list = []
    deadline = asyncio.get_running_loop().time() + wait_s
    while True:
        try:
            rows = await page.evaluate(UNPAID_JS) or []
        except PlaywrightError:
            rows = []
        if rows or asyncio.get_running_loop().time() > deadline:
            break
        await asyncio.sleep(0.5)
    orders = []
    for row in rows:
        summary = _PRIVATE_NUMBERS.sub("", str(row.get("text") or ""))
        summary = re.sub(r"\b(cancel|pay)\b", "", summary, flags=re.IGNORECASE)
        summary = re.sub(r"\s+", " ", summary).strip(" ,.-")[:220]
        orders.append(UnpaidOrder(order_no=str(row["orderNo"]), summary=summary))
    return orders


async def cancel_unpaid(page: Page, order: UnpaidOrder, wait_s: float = 12.0) -> bool:
    """Press that order's own Cancel and the website's own "Yes", and whether
    the website then shows it cancelled (its success message, or the order
    gone from the list or its Cancel disabled)."""
    marked = await page.evaluate(r"""(no) => {
      for (const b of document.querySelectorAll('button.esc')) {
        let row = b;
        for (let i = 0; i < 8 && row && !(row.innerText || '').includes(no); i++) row = row.parentElement;
        if (row && !b.disabled) { b.setAttribute('data-simba-cancel', no); return true; }
      }
      return false;
    }""", order.order_no)
    if not marked:
        return False
    if not await _click(page, f'button[data-simba-cancel="{order.order_no}"]'):
        return False
    yes = page.locator(".el-message-box__btns .el-button--primary")
    try:
        await yes.first.wait_for(state="visible", timeout=8000)
    except PlaywrightError:
        log.info("railways: the website's cancel question did not open")
        return False
    try:
        await yes.first.click(timeout=4000)
    except PlaywrightError:
        try:
            await yes.first.dispatch_event("click")
        except PlaywrightError:
            return False
    deadline = asyncio.get_running_loop().time() + wait_s
    while asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.5)
        try:
            done = await page.evaluate(r"""(no) => {
              if (document.querySelector('.el-message--success')) return true;
              const b = document.querySelector('button[data-simba-cancel="' + no + '"]');
              return !b || b.disabled || b.offsetParent === null;
            }""", order.order_no)
        except PlaywrightError:
            continue
        if done:
            log.info("railways: an unpaid order was cancelled")
            return True
    log.info("railways: the website did not show the order cancelled")
    return False


# --- the class dialog ------------------------------------------------------------

#: "Select Seat Type" after a train's Booking (the /buy page's `book`): one radio
#: per class with its fare, disabled and "SOLD OUT" when none is left; the
#: website selects the first open one itself. Its Confirm (`backSeatPage`) asks
#: the server first (`BUY_CHECK_PATH`) and opens /booking only if it agrees.
CLASS_JS = r"""() => {
  const d = [...document.querySelectorAll('.el-dialog')]
    .find(e => e.offsetParent !== null && e.querySelector('label.el-radio'));
  if (!d) return null;
  const radios = [...d.querySelectorAll('label.el-radio')].map(r => ({
    text: (r.innerText || '').replace(/\s+/g, ' ').trim(),
    checked: r.classList.contains('is-checked'),
    disabled: r.classList.contains('is-disabled')}));
  const confirm = [...d.querySelectorAll('button')].some(b => /^\s*confirm\s*$/i.test(b.innerText));
  return {radios, confirm};
}"""
CLASS_RADIOS = ".el-dialog label.el-radio"
CONFIRM_WORDS = re.compile(r"^\s*confirm\s*$", re.IGNORECASE)
CLASS_PREFIX = "railclass:"
_FARE = re.compile(r"Rs\.?\s*[\d,]+(?:\.\d+)?", re.IGNORECASE)
_SOLD_OUT = re.compile(r"\bsold\s*out\b", re.IGNORECASE)


@dataclass(frozen=True)
class SeatClass:
    """One class in the dialog, as the page shows it."""
    index: int
    name: str
    fare: str
    sold_out: bool
    checked: bool

    @property
    def key(self) -> str:
        return f"{CLASS_PREFIX}{self.index}"

    @property
    def button(self) -> str:
        return f"{self.name}, {self.fare}" if self.fare else self.name


def read_classes(raw: dict | None) -> list[SeatClass] | None:
    """The dialog's classes from `CLASS_JS`, or None when no dialog is open."""
    if not raw or not raw.get("radios") or not raw.get("confirm"):
        return None
    classes = []
    for index, radio in enumerate(raw["radios"]):
        text = radio.get("text") or ""
        fare = _FARE.search(text)
        name = _SOLD_OUT.split(text)[0]
        name = _FARE.split(name)[0].strip(" -,")
        classes.append(SeatClass(index=index, name=name or text, fare=fare.group(0) if fare else "",
                                 sold_out=bool(radio.get("disabled")) or bool(_SOLD_OUT.search(text)),
                                 checked=bool(radio.get("checked"))))
    return classes


async def class_dialog(page: Page) -> list[SeatClass] | None:
    """The open "Select Seat Type" dialog's classes, or None."""
    if not on_railways(page.url):
        return None
    try:
        return read_classes(await page.evaluate(CLASS_JS))
    except PlaywrightError:
        return None


async def pick_class(page: Page, seat: SeatClass) -> bool:
    """Select this class in the dialog, and whether the page shows it selected."""
    if seat.sold_out:
        return False
    if not seat.checked:
        radio = page.locator(CLASS_RADIOS).nth(seat.index)
        try:
            await radio.click(timeout=4000)
        except PlaywrightError:
            try:
                await radio.dispatch_event("click")
            except PlaywrightError:
                return False
        await asyncio.sleep(0.3)
    now = await class_dialog(page)
    taken = bool(now) and seat.index < len(now) and now[seat.index].checked
    if taken:
        log.info("railways: class chosen, %s", seat.name)
    return taken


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
