"""The payment page and what it says after Pay (2026-11-28).

Raham's direction, 28 Nov: show paying working on real websites without
spending money, a real payment company's checkout in test mode included
(Stripe's public demo, checkout.stripe.dev). Read that day: its card form is
Stripe's own, in a frame from js.stripe.com inside a frame of the page. Until
now the result of a payment was read from the page's main document only
(`loop.done_words`, `loop.blocked`, `loop.site_sentence`), so a payment
company's "Payment successful", "Your card has been declined" or its 3-D
Secure check, all inside frames, were never seen: a paid payment was said to
be "not confirmed", and a declined one too.

Three things here, none specific to a website:

* `card_page_problem`: whether the card boxes are on the shop's own website
  or a known payment company's, over https. A card form anywhere else is not
  shown to the person to fill in.
* `lines`: every frame's visible text, as lines; `outcome`: what the lines
  that are *new since the press* say — paid, declined (with the page's own
  sentence), a bank's check, something missing on the form, still working.
  Only new lines count, so a "declined" in the terms below the form, or a
  "thank you for shopping" in a footer, says nothing.
* `wait_for_outcome`: the page read until it says one of those, or a time
  limit passes.

Nothing here reads a box anyone typed in: `innerText` holds no input values.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Frame, Page

#: Payment companies whose pages may hold a card form for a shop, by the end
#: of their host. A bank's own 3-D Secure page is reached from one of these
#: and is never where SIMBA shows card boxes, so banks are not listed.
KNOWN_PAYMENT_HOSTS = (
    # International
    "stripe.com", "stripe.network", "stripe.dev", "paypal.com", "braintreegateway.com",
    "adyen.com", "checkout.com", "cybersource.com", "authorize.net", "2checkout.com",
    "razorpay.com", "gateway.mastercard.com", "mastercard.com", "visa.com", "squareup.com",
    # Pakistan
    "gopayfast.com", "payfast.pk", "getsafepay.com", "safepay.pk", "jazzcash.com.pk",
    "easypaisa.com.pk", "1link.net.pk", "paypro.com.pk", "paymob.com", "paymob.pk",
    "simpaisa.com", "keenu.pk", "bankalfalah.com", "hbl.com", "ubldigital.com", "ubl.com.pk",
    "meezanbank.com", "mcb.com.pk", "nift.pk",
    # XPay by XStak: Readings' card form (js.xstak.com, read 28 Nov).
    "xstak.com", "xpay.app",
)
#: Second-level endings under which a website's own name is the third label.
_SECOND_LEVEL = {"com", "gov", "org", "edu", "net", "co", "ac", "web", "biz", "gob"}
LOCAL = {"127.0.0.1", "localhost", "::1"}


def registrable(host: str) -> str:
    """The part of a host a company registers: "www.readings.com.pk" →
    "readings.com.pk", "js.stripe.com" → "stripe.com"."""
    labels = [part for part in (host or "").lower().strip(".").split(".") if part]
    if len(labels) <= 2:
        return ".".join(labels)
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _known(host: str) -> bool:
    host = host.lower()
    return any(host == known or host.endswith("." + known) for known in KNOWN_PAYMENT_HOSTS)


def payment_company_page(url: str, home_url: str | None = None) -> bool:
    """Whether the page is a known payment company's, over https, and not the
    task's own website (2026-11-28, Pakistan Railways: its Pay opens JazzCash's
    or Easypaisa's page in place of its own). Everything on such a page is the
    person's: a card, a wallet number, a code."""
    scheme, host = _place(url)
    if scheme != "https" or not host or not _known(host):
        return False
    home = _place(home_url or "")[1]
    return not home or registrable(home) != registrable(host)


def _place(url: str) -> tuple[str, str]:
    parts = urlsplit(url or "")
    return (parts.scheme or "").lower(), (parts.hostname or "").lower()


def card_page_problem(card_url: str, page_url: str, home_url: str | None = None) -> str | None:
    """None when card boxes at `card_url` (the frame holding them) may be
    filled in for a task on the page at `page_url`, started at `home_url`;
    else the host that is not allowed.

    Allowed: the page's own website or the task's, a known payment company,
    over https; this computer (replicas, tests) and a frame with no address of
    its own (`about:srcdoc`, `data:`), which is the page's."""
    def check(url: str, homes: set[str]) -> str | None:
        scheme, host = _place(url)
        if scheme in ("about", "data", "blob", "") or not host or host in LOCAL:
            return None
        if scheme != "https":
            return host
        if registrable(host) in homes or _known(host):
            return None
        return host

    # The page must be the task's own website or a payment company's; the card
    # frame, the page's website, the task's, or a payment company's.
    home = _place(home_url or "")[1]
    page_host = _place(page_url)[1]
    homes = {registrable(home)} if home else {registrable(page_host)}
    bad = check(page_url, homes)
    if bad is not None:
        return bad
    if page_host:
        homes.add(registrable(page_host))
    return check(card_url, homes)


# --- what the page says after Pay -------------------------------------------------

#: Read each frame's visible text; a frame that will not answer is skipped.
_TEXT_JS = "() => document.body ? document.body.innerText.slice(0, 20000) : ''"

DECLINED = re.compile(
    r"(declined|insufficient (funds|balance)|card (has )?expired|expired card|"
    r"(card number|security code|cvc|cvv) is (incorrect|invalid)|incorrect (card number|cvc|"
    r"security code)|do not honou?r|not (been )?approved|payment (has )?failed|"
    r"payment (was )?unsuccessful|transaction (has )?failed|could not be (processed|completed|"
    r"authenticated)|authentication (has )?failed|unable to (authenticate|process))",
    re.IGNORECASE)
PAID = re.compile(
    r"(payment (was |has been )?(successful|succeeded|complete|completed|received|confirmed|"
    r"approved)|paid successfully|thanks?( you)? for (your )?(payment|order|purchase)|"
    r"order (is |has been |was )?(placed|confirmed|received)|transaction (was )?(successful|"
    r"approved|complete)|booking (is |has been )?confirmed|your (payment|order) is complete)",
    re.IGNORECASE)
#: A bank's check (3-D Secure), by its words …
CHECK_WORDS = re.compile(
    r"(3-?d secure|3ds|verified by visa|mastercard (identity check|securecode)|"
    r"complete authentication|authenticate (this|your) (payment|purchase|transaction)|"
    r"one-time (password|passcode|code)|enter (the |your )?(otp|code|passcode)|"
    r"verify (this|your) (payment|purchase|transaction))", re.IGNORECASE)
#: … or by the address of the frame it is shown in.
CHECK_ADDRESS = re.compile(r"(3d_?secure|three-?d|threeds|\b3ds\d?\b|\bacs\b|challenge|"
                           r"authenticat)", re.IGNORECASE)
MISSING = re.compile(
    r"(is required|required field|this field is required|incomplete|is invalid|isn't valid|"
    r"is not valid|enter a valid|please (enter|fill|complete)|missing)", re.IGNORECASE)
WORKING = re.compile(r"(processing|please wait|do not (close|refresh|press back)|"
                     r"redirecting|verifying)", re.IGNORECASE)


@dataclass
class Reading:
    """The page at one moment: its lines of text, and its frames' addresses."""

    lines: list[str] = field(default_factory=list)
    frames: list[str] = field(default_factory=list)


async def read(page: Page) -> Reading:
    """Every frame's visible text, as lines, and every frame's address."""
    reading = Reading()
    for frame in list(page.frames):
        reading.frames.append(frame.url or "")
        try:
            text = await asyncio.wait_for(frame.evaluate(_TEXT_JS), 3.0)
        except (PlaywrightError, asyncio.TimeoutError):
            continue
        for line in (text or "").splitlines():
            line = " ".join(line.split())
            if 2 <= len(line) <= 300:
                reading.lines.append(line)
    return reading


@dataclass(frozen=True)
class Outcome:
    """What the page says now: `paid`, `declined`, `check` (a bank's check),
    `missing` (the form says something is not filled in), `working`, or None
    (nothing new it can be told by). `said` is the page's own sentence."""

    kind: str | None
    said: str | None = None
    #: Every line new since the press, for the receipt's number ("Receipt
    #: number: 2100-4471" is often a line below "Payment successful").
    new: tuple[str, ...] = ()


def outcome(before: Reading, now: Reading) -> Outcome:
    """What the lines and frames new since `before` say, most serious first:
    a decline over a thank-you, a bank's check over a "please wait"."""
    seen = set(before.lines)
    new = [line for line in now.lines if line not in seen]
    new_frames = [url for url in now.frames if url not in before.frames]
    for kind, words in (("declined", DECLINED), ("paid", PAID)):
        said = next((line for line in new if words.search(line)), None)
        if said is not None:
            return Outcome(kind, said, tuple(new))
    if any(CHECK_ADDRESS.search(urlsplit(url).path + " " + (urlsplit(url).hostname or ""))
           for url in new_frames if url.startswith("http")):
        return Outcome("check")
    said = next((line for line in new if CHECK_WORDS.search(line)), None)
    if said is not None:
        return Outcome("check", said)
    said = next((line for line in new if MISSING.search(line)), None)
    if said is not None:
        return Outcome("missing", said)
    if any(WORKING.search(line) for line in new):
        return Outcome("working")
    return Outcome(None)


#: How long a payment is given to say how it went, after Pay or a check.
RESULT_WAIT_S = 45.0
POLL_S = 1.0


async def wait_for_outcome(page: Page, before: Reading, seconds: float = RESULT_WAIT_S,
                           poll: float = POLL_S, ignore_check: bool = False) -> Outcome:
    """Read the page until it says paid, declined, a check or something
    missing; `Outcome(None)` when `seconds` pass with none of those. A page
    still saying it is working is waited for, within `seconds`.
    `ignore_check`: the bank's check was done already, and its frame may stay
    a moment after: waited past, not handed over again."""
    ends = time.monotonic() + seconds
    wanted = ("paid", "declined", "missing") if ignore_check else (
        "paid", "declined", "check", "missing")
    while True:
        found = outcome(before, await read(page))
        if found.kind in wanted:
            return found
        if time.monotonic() >= ends:
            return Outcome(None)
        await asyncio.sleep(poll)


#: Empty boxes a payment form shows besides the card's (an email, a postcode):
#: whether each is empty, never what it holds.
_OTHER_BOXES_JS = r"""() => [...document.querySelectorAll('input, select, textarea')].filter(e => {
  const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  if (!(r.width > 0 && r.height > 0) || s.visibility === 'hidden') return false;
  if (['hidden', 'submit', 'button', 'checkbox', 'radio'].includes((e.type || '').toLowerCase()))
    return false;
  const about = [e.autocomplete, e.name, e.id, e.placeholder,
                 e.getAttribute('aria-label')].join(' ');
  if (/cc-|card|cvc|cvv|csc|exp|security code|promo|coupon|discount/i.test(about)) return false;
  return (e.value || '').length === 0;
}).length"""


async def asks_more_than_the_card(frame: Frame) -> bool:
    """Whether the card form's frame has empty boxes besides the card's, so
    the help-me step asks for the whole form rather than only the card."""
    try:
        return bool(await asyncio.wait_for(frame.evaluate(_OTHER_BOXES_JS), 3.0))
    except (PlaywrightError, asyncio.TimeoutError):
        return False


def frame_of(page: Page, frame: Frame) -> str:
    """The address of the frame card boxes are in (the page's, for the main
    one)."""
    try:
        return frame.url or page.url
    except PlaywrightError:
        return page.url
