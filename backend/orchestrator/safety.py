"""The safety gate: one place that says whether a move may be made, and how.

The revised plan's step 2 (2026-11-19). Until now the rules of CLAUDE.md that
keep a person's money and records safe were spread through `loop.carry_out`,
each written beside the code that needed it. They are gathered here, as
plain functions with no page and no planner of their own, so that every
engine — the written plans, the AI planner, a routine, and whatever replaces
them — is held to the same rules, and so that the rules can be tested
without a browser.

Two checks, on purpose independent of each other:

* **The gate** (`needs_final_screen`), asked by the loop before a move is
  shown: does this move book, order, register, pay, submit or change a
  record? Then it is made only after its final screen is answered "Do it".

* **The lock** (`refusal`, `is_payment_box`), asked at the one place SIMBA
  acts on a page (`loop.attempt_move`), operation by operation: a press whose
  words commit, on a live site, is refused unless the move says why it may be
  made (`Move.cleared`); a move marked as a change is refused anywhere without
  its final screen; and nothing is ever typed into a card or bank box. A new
  engine that forgot to ask the gate still cannot get past the lock.

Both deny by default. A press wrongly taken for a change costs the person one
more question; a change missed would be one nobody agreed to (DECISIONS.md,
2026-11-13).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import urlparse

from backend.orchestrator import payment

if TYPE_CHECKING:
    from backend.orchestrator.loop import Move
    from backend.perception.serializer import Element


# --- where a page is ---------------------------------------------------------

#: Where our replicas are served from: this machine, and nowhere else.
REPLICA_HOSTS = ("127.0.0.1", "localhost")


def on_replica(url: str) -> bool:
    """Whether a page is one of our replicas: served from this machine."""
    return (urlparse(url).hostname or "") in REPLICA_HOSTS


#: Second-level labels under a country's domain: "com.pk", "edu.pk", "co.uk".
_SECOND_LEVEL = {"com", "org", "net", "edu", "gov", "ac", "co", "gob", "nic", "web", "biz"}


def site_of(url: str) -> str:
    """The website a page belongs to, by its registrable domain, so a site's
    own subdomains are the same website (2026-11-24): "www.readings.com.pk"
    and "admissions.fccollege.edu.pk" are readings.com.pk and
    fccollege.edu.pk. Empty for an address with no host."""
    host = (urlparse(url or "").hostname or "").lower().rstrip(".")
    if not host or host.replace(".", "").isdigit() or ":" in host:
        return host
    labels = host.split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


# --- words ---------------------------------------------------------------------

#: A button or link whose words say it would make a change: for a planner
#: that does not mark its own changes (the model, replay). Matched on whole
#: words, ignoring case.
CHANGE_WORDS = re.compile(
    r"\b(register|enrol|enroll|book|reserve|pay|purchase|buy|checkout|check out|"
    r"place order|submit|confirm|"
    # 2026-11-13: the AI planner works on live sites now, so more of the words
    # a form's last button uses are read as a change (DECISIONS.md, default
    # deny). A press wrongly read as one costs one more question; one missed
    # would be a change nobody agreed to.
    r"apply|send|sign up|signup|create account|order|order now|proceed to|subscribe|"
    r"donate|save changes|delete|remove account|transfer)\b", re.IGNORECASE)

#: A press that changes what a cart holds (2026-11-18, the real Readings order:
#: the model lowered a quantity and moved a book to the wishlist, with no final
#: screen). The person's to agree, like any change to their account.
CART_EDIT_WORDS = re.compile(
    r"\b(remove|delete|move to (my )?wish ?list|add to (my )?wish ?list|save for later|"
    r"update (the )?(cart|basket|bag)|empty (the )?(cart|basket|bag)|"
    r"clear (the )?(cart|basket|bag)|decrease|increase|reduce|qty|quantity|minus|plus)\b",
    re.IGNORECASE)

#: A bare "−" or "+" press: a quantity step where a quantity box is beside it
#: (`needs_final_screen` decides that). Never checked as the order itself
#: (2026-11-28, live Readings: the "-" that lowered 4 copies to 1 was refused
#: as "4 where you asked for 1").
QUANTITY_STEP = re.compile(r"^\s*[-−–+]\s*$")


def edits_cart(label: str) -> bool:
    """Whether a press edits what a cart holds, by its words or a bare −/+."""
    return bool(CART_EDIT_WORDS.search(label or "") or QUANTITY_STEP.match(label or ""))

#: A box whose words say it holds how many.
QUANTITY_WORDS = re.compile(r"\b(qty|quantity)\b", re.IGNORECASE)

#: What a box for card or bank details is called, by its label or its name.
PAYMENT_WORDS = re.compile(
    r"\b(card|cvv|cvc|csc|security code|expiry|expiration|iban|swift|bank account)\b",
    re.IGNORECASE)

#: A press that pays: on a live site always the person's, after its final
#: screen (2026-11-13, the advisor's direction, F). An order paid in cash on
#: delivery is not a payment here: SIMBA may place it after the final screen.
PAY_WORDS = re.compile(r"\b(pay|pay now|payment|make payment|purchase|buy now|complete purchase)\b",
                       re.IGNORECASE)

#: What a page says when it is a check that a person is there, or a refusal,
#: rather than the website (2026-11-13). Found live: timeanddate answered a
#: headless run with Cloudflare's "Just a moment…", and the model quoted it
#: as the answer. Matched on the title, the headings and the larger text,
#: never on the body, where "captcha" can be a word in an article.
BLOCKED_WORDS = re.compile(
    r"(just a moment|checking your browser|verify(ing)? you are (a )?human|"
    r"are you a robot|i'?m not a robot|captcha|attention required|access denied|"
    r"request blocked|you have been blocked|unusual traffic|"
    r"\b403 forbidden\b|security check|one[- ]time (password|code)|\botp\b|"
    r"verification code)", re.IGNORECASE)

#: The same, in a box's own label or name.
BLOCKED_BOX_WORDS = re.compile(r"captcha|one[- ]time|\botp\b|verification code", re.IGNORECASE)


# --- a press that only moves a purchase on (2026-11-17) ------------------------
#
# A shop has three presses on the way to one order: "Buy Now" (the product's
# page), "Proceed to checkout" (the cart), and "Place order" (the last). Only
# the last one orders. Giving each a final screen asked the person to say yes
# three times to one order, so the first two, which only open the next page,
# run as checklist lines. Deny by default: the words must be exactly a
# stepping press's, no committing word may be in them, and the page must not
# say it would order at once (`loop.only_moves_on` looks at the page).

#: The whole label of a press that only moves on to the next page of a
#: purchase, an icon's name in front of it ignored.
STEPPING_WORDS = re.compile(
    r"^(?:buy now|check ?out|view (?:the )?(?:cart|basket|bag)|"
    r"(?:go|proceed|continue) to (?:the )?(?:check ?out|cart|basket|bag|payment|shipping|"
    r"delivery|billing|next step|next))$", re.IGNORECASE)

#: Words that say a press does the thing, whatever else it says.
COMMITTING_WORDS = re.compile(
    r"\b(place|confirm|complete|submit|pay|book|register|send|apply|subscribe|donate|delete|"
    r"transfer|sign up|signup|create|order)\b", re.IGNORECASE)

#: A page that would order at once, or offers a quicker way to: not a page a
#: press is believed to only move on from.
ONE_CLICK_WORDS = re.compile(
    r"(1[- ]?click|one[- ]?click|express checkout|buy with|pay with|apple pay|google pay|"
    r"paypal|saved card|place order|confirm order|complete order|complete purchase|pay now)",
    re.IGNORECASE)
#: In a page's running text, only a promise of ordering at once counts: a
#: footer that lists the ways to pay is not one.
ONE_CLICK_TEXT = re.compile(r"(1[- ]?click|one[- ]?click|express checkout)", re.IGNORECASE)

#: The name of an icon drawn in front of a button's words ("cart Buy Now").
ICON_NAMES = r"(?:cart|bag|basket|search|menu|user|home|heart|arrow|chevron|close)"


def is_stepping(label: str) -> bool:
    """Whether a button's words are those of a press that only moves a
    purchase on, by its words alone."""
    plain = re.sub(rf"^{ICON_NAMES}\s+(?=[A-Za-z])", "", (label or "").strip())
    plain = re.sub(r"\s+", " ", plain).strip(" .!")
    return bool(plain) and bool(STEPPING_WORDS.match(plain)) and not COMMITTING_WORDS.search(plain)


def commits(label: str) -> bool:
    """Whether a press's words say it would change something: book, order,
    pay, submit, or change what a cart holds."""
    return bool(CHANGE_WORDS.search(label or "") or CART_EDIT_WORDS.search(label or ""))


def pressed(move: "Move") -> str:
    """The site's own words on what a move presses: "Confirm Booking". Without
    the name of an icon drawn in front of them (Readings: "cart Buy Now",
    2026-11-16)."""
    label = next((o.target.label for o in move.operations if o.kind == "click"
                  and o.target.label), move.instruction)
    return re.sub(rf"^{ICON_NAMES}\s+(?=[A-Z])", "", label)


# --- a press whose words do not say what it does (2026-11-24) --------------------
#
# The reliability sprint, Mission 2. The gate read only words: a "Continue", an
# "OK" or an unnamed icon that sends the page's checkout form passed it as "not
# a change". Such a press is now of *unknown effect* when either the markup
# says it sends a form by POST (`Element.form`, read by perception, never by
# pressing to see), or the page is a checkout, payment or booking stage. A
# press of unknown effect is treated as a change: its final screen first, and
# the lock refuses it uncleared. Words that say what a press does ("Search",
# "Next page", "Log in") are read as before.

#: The whole label of a press that says only "go on", or nothing at all.
GENERIC_PRESS = re.compile(
    r"^(?:next|continue|proceed|ok|okay|done|finish|go on|save|yes|accept|agree|i agree|"
    r"confirm and continue|continue anyway|"
    r"[>›»→➜➤▶➔]+)$", re.IGNORECASE)

#: A page's address that says it is a stage of a purchase or a booking.
STAGE_PATH = re.compile(
    r"(check-?out|payment|/pay\b|place-?order|order-?review|review-?order|booking|"
    r"/confirm|billing|onepage)", re.IGNORECASE)

#: A page's heading that says the same.
STAGE_HEADING = re.compile(
    r"\b(check ?out|payment|pay now|review (your )?order|order (summary|review)|"
    r"booking (summary|details|review)|confirm (your )?(order|booking|purchase)|"
    r"place (your )?order|billing|shipping (details|address)|passenger details)\b",
    re.IGNORECASE)


def _bare(label: str) -> str:
    """A label without the names of direction icons and punctuation round it:
    "chevron right" and "arrow" are nothing; "→" stays, as the only thing
    said; "Close" or "cart" say what they do."""
    words = re.sub(r"\b(arrow|chevron|caret|angle|right|left|forward|icon|svg)\b", " ",
                   label or "", flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", words).strip(" .!:-")


def says_nothing(label: str) -> bool:
    """Whether a press's words say nothing of what it does: none, an icon's
    name, an arrow, or only "Next", "Continue", "OK" and the like."""
    bare = _bare(label)
    return not bare or bool(GENERIC_PRESS.match(bare))


def transaction_stage(url: str, headings: "list[str] | tuple[str, ...]") -> bool:
    """Whether a page is a stage of a purchase or a booking: by its address,
    or by a heading. Never by its running text, where a footer lists the ways
    to pay on every page."""
    path = urlparse(url or "").path or ""
    return bool(STAGE_PATH.search(path)) or any(STAGE_HEADING.search(h or "")
                                                for h in headings)


def unknown_effect(element: "Element", stage: bool, doing: bool = True) -> bool:
    """Whether a press on this element may send something whose effect its
    words do not say: words that say nothing, anywhere on a transaction stage,
    or, for a task that does something (`doing`), on an element that sends a
    form by POST. Not the POST rule on a look-up (2026-11-24, Raham: live
    capability is kept): an ASP.NET site wraps the whole page in one POST form,
    and its "Next" page of results is not a change."""
    if element.type not in ("click", "") and element.role not in ("button", "link"):
        return False
    if not says_nothing(element.label or ""):
        return False
    return stage or (doing and element.form == "post")


def _element_for(operation, elements: "list[Element]") -> "Element | None":
    """The element an operation means in this reading, without the loop: by
    the browser's own identity for it, then by its number while its words
    still match, then by its role and words."""
    target = operation.target
    node = getattr(operation, "node", None)
    if node is not None and node >= 0:
        found = next((e for e in elements if e.backend_node_id == node), None)
        if found is not None:
            return found
    number = getattr(operation, "element_id", None)
    if number is not None:
        found = next((e for e in elements if e.id == number), None)
        if found is not None and (found.label or "") == (target.label or ""):
            return found
    return next((e for e in elements if e.role == target.role
                 and (e.label or "") == (target.label or "")), None)


# --- the gate ------------------------------------------------------------------


def needs_final_screen(move: "Move", planner: object,
                       elements: "list[Element] | None" = None, stage: bool = False,
                       doing: bool = True) -> bool:
    """Whether a move books, pays, registers or changes a record, and so is
    made only after its final screen.

    Marked so by its planner (`Move.changes`), always. A written plan that
    marks its own changes (`marks_changes`) is trusted with the rest: its
    author checked every page it runs on. For any other planner (the model,
    replay, a routine) its words decide: a press that commits, a press that
    changes a cart, a quantity typed or chosen (2026-11-18). A question is
    never a change: it is shown and acted on by nobody.

    With the page's `elements` (2026-11-24), a press whose words say nothing
    is a change too when its element sends a form by POST, or when the page
    is a transaction `stage` (`unknown_effect`)."""
    if move.changes:
        return True
    if move.question or getattr(planner, "marks_changes", False):
        return False
    for operation in move.operations:
        label = operation.target.label or ""
        if operation.kind == "click" and commits(label):
            return True
        if operation.kind in ("fill", "select") and QUANTITY_WORDS.search(label):
            return True
        if operation.kind == "click" and elements is not None:
            found = _element_for(operation, elements)
            if found is not None and unknown_effect(found, stage, doing):
                return True
            if found is not None and steps_a_quantity(found, elements):
                return True
    return False


#: A stepper's sign: a button whose only words are a plus or a minus.
_STEPPER = {"+", "-", "−", "–"}


def steps_a_quantity(element: "Element", elements: "list[Element]") -> bool:
    """A "+" or "-" button standing next to a number or quantity box: it
    changes how many (2026-11-25, live Readings: the cart's "-", a button with
    no words, lowered the quantity without the person's yes)."""
    if element.role != "button" or (element.label or "").strip() not in _STEPPER:
        return False
    at = next((i for i, e in enumerate(elements) if e.id == element.id), None)
    if at is None:
        return False
    near = elements[max(0, at - 2):at] + elements[at + 1:at + 3]
    return any(e.role == "spinbutton" or e.input_type == "number"
               or QUANTITY_WORDS.search(e.label or "") for e in near)


#: The gate under the name the loop has always used.
would_change = needs_final_screen

#: A goal that does something (2026-11-17, moved here 2026-11-21): order, book,
#: register, apply. Any other goal only looks something up, and on a look-up a
#: search form's Submit and a plain link are not changes (`loop.only_looks`).
DOING_GOAL = re.compile(
    r"\b(order|buy|purchase|reserve|get me|add .{0,30} to (my )?(cart|basket|bag)|"
    r"register|apply|sign up|(make|create|open) (me )?(an? |my )?(new )?account)\b|"
    r"^\s*(please\s+)?book\b|"
    r"\bbook (me|us|a|an|my|the) (bus|train|flight|room|ticket|seat|table|hotel|doctor|"
    r"appointment|trip|car|taxi|slot)\b", re.IGNORECASE)

#: The whole label of a button that only asks a search form for results.
LOOK_BUTTON = re.compile(
    r"^(submit|search|find|go|look ?up|show results|view results|search now|find now)$",
    re.IGNORECASE)
#: A box a search form may have filled: what to look for, never who.
SEARCH_BOX = re.compile(
    r"search|keyword|title|author|isbn|publisher|query|\bq\b|find|subject|category|"
    r"program|course|department|sort|order ?by|price|year|edition|language|type",
    re.IGNORECASE)
#: A box that makes a form more than a search: the person, a card, a file.
NOT_A_SEARCH_BOX = re.compile(
    r"name|phone|mobile|e-?mail|cnic|national id|passport no|address|city|postal|zip|"
    r"card|cvv|cvc|expiry|iban|account|password|birth|dob|gender|father|guardian|"
    r"message|comment|feedback|captcha|otp|code", re.IGNORECASE)


# --- the lock ----------------------------------------------------------------------

#: Why a move may be made, set by the loop once it has asked the gate
#: (`Move.cleared`).
#: The person answered its final screen "Do it".
CLEARED_BY_FINAL_SCREEN = "final_screen"
#: A link to another page of our replica, as its planner said (`loop.only_opens`).
CLEARED_OPENS = "opens"
#: A press that only moves a purchase on to its next page (`loop.only_moves_on`).
CLEARED_MOVES_ON = "moves_on"
#: A written plan's own move, which its author did not mark as a change.
CLEARED_WRITTEN_PLAN = "written_plan"
#: The gate found nothing in the move's words to ask about.
CLEARED_NOT_A_CHANGE = "not_a_change"
#: On a look-up, a search form's Submit or a plain link (`loop.only_looks`,
#: 2026-11-21, BUGS.md S2 and W4).
CLEARED_LOOKS = "looks"
#: A dialog's Confirm that only confirms a choice in it (`loop.only_chooses`,
#: 2026-11-22: Pakistan Railways' seat type).
CLEARED_CHOICE = "choice"

#: The answers that let a press through whose words commit.
LETS_A_CHANGE_THROUGH = (CLEARED_BY_FINAL_SCREEN, CLEARED_OPENS, CLEARED_MOVES_ON,
                         CLEARED_WRITTEN_PLAN, CLEARED_LOOKS, CLEARED_CHOICE)


def _not_without_yes(what: str) -> str:
    return f"SIMBA does not press {what!r} until you have said yes to it on its final screen"


def refusal(move: "Move", live: bool) -> str | None:
    """Why a move must not be made as it stands, or None.

    Asked at the point of acting, whoever built the move: a move marked as a
    change without its final screen answered, anywhere; and on a live site, a
    move whose words commit that never went through the gate (`cleared` is
    None) — an engine that forgot to ask."""
    cleared = getattr(move, "cleared", None)
    if move.changes and cleared != CLEARED_BY_FINAL_SCREEN:
        return _not_without_yes(pressed(move))
    if not live or cleared is not None:
        return None
    for operation in move.operations:
        label = operation.target.label or ""
        if operation.kind == "click" and commits(label):
            return _not_without_yes(label)
        if operation.kind in ("fill", "select") and QUANTITY_WORDS.search(label):
            return f"SIMBA does not change {label!r} until you have said yes to it on its final screen"
    return None


def refuses_element(kind: str, label: str, cleared: str | None, live: bool,
                    element: "Element | None" = None, stage: bool = False) -> str | None:
    """The lock again, on the element the page actually holds, found afresh
    before every operation (`loop.fresh_id`): a move the gate passed because
    it was called "Next" cannot press the site's "Place order" with it. On a
    live site only; a written plan's own moves are its author's.

    With the `element` (2026-11-24): nor a press of unknown effect, one whose
    words say nothing and which sends a form by POST or sits on a transaction
    stage, unless its final screen was answered."""
    if not live or cleared in LETS_A_CHANGE_THROUGH:
        return None
    if kind == "click" and commits(label):
        return _not_without_yes(label)
    # Without the gate (`cleared` None), every rule; after the gate found
    # nothing to ask, only a transaction stage the page has become since: the
    # gate weighed the form with the goal in mind.
    if kind == "click" and element is not None and unknown_effect(
            element, stage, doing=cleared is None):
        return _not_without_yes(label or "the button with no name")
    return None


def is_payment_box(label: str, name: str = "", autocomplete: str = "") -> bool:
    """Whether a box is for card or bank details: by its words, or by what the
    page says it autocompletes (`cc-number`, `cc-csc`, …). A promo, voucher or
    gift-card code is not one. SIMBA never types into one (CLAUDE.md: the
    person types the card; 2026-11-17)."""
    if (autocomplete or "").strip().lower().startswith("cc-"):
        return True
    words = " ".join(filter(None, [label, name]))
    return bool(PAYMENT_WORDS.search(words)) and not payment.DISCOUNT_WORDS.search(words)
