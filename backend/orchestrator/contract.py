"""The task's contract and the action's contract (2026-11-24, the reliability
sprint, Missions 1 and 2).

Three small, pure pieces, so that what SIMBA does on a page is held to what
the person asked for and what they agreed to, whoever planned the move:

* `intent_of` reads a goal's **mandatory constraints** — how many, which
  class, which day, which edition or format, from where to where, which field
  of a look-up — and keeps apart what it leaves open (`Intent.unresolved`).
  Nothing is guessed: a constraint the goal does not state is not one.
  `conflicts` says where the site's page, as it stands before a final screen,
  shows something else; `Intent.chose` takes a choice the person made later
  in the run as their new word on it.

* `ActionContract` is what a final screen showed and the person said "Do it"
  to: the website, the press, the amounts and the choices, as the page stated
  them. `drift` compares two readings of it: the one reviewed and the one
  read straight before the press. Any difference and the yes does not stand.

* `outcome` says what came of a press that changes something: "confirmed"
  only by the site's own confirmation appearing after it; "refused" when the
  site says why not; anything else "uncertain". A changed page is not proof.

No browser and no planner here: `loop.carry_out` reads the page and asks.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field, replace

from shared.schema import Detail

#: An amount as a page writes it (the same as `loop.MONEY`).
MONEY = re.compile(r"(rs\.?|pkr|usd|us\$|\$|£|€)\s?[\d,]+(\.\d+)?|[\d,]+(\.\d+)?\s?(rs|pkr)\b",
                   re.IGNORECASE)


def amount_key(value: str) -> str:
    """An amount as a number, so "Rs.5600.0" and "Rs 5,600" are one."""
    digits = "".join(ch for ch in value if ch.isdigit() or ch == ".").strip(".")
    try:
        return f"{float(digits):.2f}"
    except ValueError:
        return value.strip().lower()


def amounts_in(text: str) -> frozenset[str]:
    """Every amount a text states, as numbers."""
    return frozenset(amount_key(m.group(0)) for m in MONEY.finditer(text or ""))


def _money(key: str) -> str:
    try:
        number = float(key)
    except ValueError:
        return key
    return f"Rs {number:,.0f}" if number == int(number) else f"Rs {number:,.2f}"


# --- what the person asked for -------------------------------------------------------

_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "a": 1, "an": 1, "single": 1}
_ORDINALS = {"first": "1st", "second": "2nd", "third": "3rd", "fourth": "4th", "fifth": "5th",
             "sixth": "6th", "seventh": "7th", "eighth": "8th", "ninth": "9th", "tenth": "10th"}

#: Seat and travel classes, longest first so "AC Business" is not "Business".
CLASSES = ("premium economy", "ac standard", "ac business", "ac sleeper", "ac parlor",
           "ac parlour", "ac lower", "first class", "economy", "business", "sleeper",
           "parlor")
# Not bare "standard": "Pakistan Standard Time" and "standard delivery" are on
# ordinary pages, and a final screen would read them as a class.
_CLASS = re.compile(r"\b(" + "|".join(c.replace(" ", r"\s+") for c in CLASSES) + r")\b",
                    re.IGNORECASE)
_EDITION = re.compile(r"\b(\d{1,2})(st|nd|rd|th)\s+ed(?:ition|\.|n)?\b|"
                      r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)"
                      r"\s+edition\b", re.IGNORECASE)
_FORMATS = {"hardcover": "hardcover", "hardback": "hardcover", "hard cover": "hardcover",
            "paperback": "paperback", "softcover": "paperback", "soft cover": "paperback",
            "ebook": "ebook", "e-book": "ebook", "kindle": "ebook"}
_FORMAT = re.compile(r"\b(" + "|".join(re.escape(k) for k in _FORMATS) + r")\b", re.IGNORECASE)

#: Ways to pay, by what a goal or a page calls them (2026-11-28, live Readings:
#: "pay by credit card" reached a final screen with cash on delivery chosen).
#: Not "Bank Card Discounts" or "Gift Card": a nav link is not a way to pay.
PAY_WAYS: tuple[tuple[str, re.Pattern], ...] = (
    ("jazzcash", re.compile(r"\bjazz ?cash\b", re.IGNORECASE)),
    ("easypaisa", re.compile(r"\beasy ?paisa\b", re.IGNORECASE)),
    ("bank", re.compile(r"\b(online |direct )?bank transfer\b|\bbank deposit\b", re.IGNORECASE)),
    ("card", re.compile(r"\b(credit|debit)( or (credit|debit))?( / (credit|debit))? cards?\b|"
                        r"\bcard payment\b|\bpay(ing)? (online )?(by|with) (a |my )?(credit |"
                        r"debit )?card\b|\bvisa\b|\bmaster ?card\b|\bby card\b",
                        re.IGNORECASE)),
    ("cash", re.compile(r"\bcash on deli(very|every)\b|\bcod\b|\bpay(ing)? on delivery\b|"
                        r"(?<!jazz)(?<!jazz )\bcash\b(?!\s*back)", re.IGNORECASE)),
)
PAY_SHOWN = {"card": "card", "cash": "cash on delivery", "bank": "bank transfer",
             "jazzcash": "JazzCash", "easypaisa": "Easypaisa"}
_PAY_LABEL = re.compile(r"\b(pay|paying|payment)\b", re.IGNORECASE)


def payment_way(text: str) -> str | None:
    """The way to pay a goal or a page's line names, or None."""
    return next((key for key, words in PAY_WAYS if words.search(text or "")), None)


def _payment_ways(text: str) -> set[str]:
    return {key for key, words in PAY_WAYS if words.search(text or "")}

_TRAVEL = re.compile(r"\b(train|trains|bus|buses|flight|flights|ticket|tickets|seat|seats|"
                     r"berth|journey|railway|railways|coach)\b", re.IGNORECASE)
_SHOPPING = re.compile(r"\b(order|buy|purchase|add .{0,30} to (my )?(cart|basket|bag)|get me)\b",
                       re.IGNORECASE)
_LOOKUP_FIELDS = (("price", r"\b(price|cost|fee|fees|how much|fare|fares)\b"),
                  ("date", r"\b(deadline|when|date|last day)\b"),
                  ("time", r"\b(time|timing|timings|departure|arrival)\b"))
_FROM_TO = re.compile(r"\bfrom\s+([a-z][a-z .'-]*?)\s+to\s+([a-z][a-z .'-]*?)"
                      r"(?=\s+(?:on|by|at|in|for|tomorrow|today|next|this|economy|ac|business|"
                      r"first|sleeper|parlou?r|class|seat|train|leaving|departing)\b|[,.;]|$)",
                      re.IGNORECASE)
_QUANTITY_GOAL = re.compile(
    r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?!(?:st|nd|rd|th)\b)(copies|copy|units?|pieces?|items?|packs?|pairs?|bottles?|boxes|"
    r"books|notebooks|pens|tickets?|kg|of\b)", re.IGNORECASE)
_QUANTITY_SAID = re.compile(r"\b(?:qty|quantity)\s*[:=]?\s*(\d{1,3})\b", re.IGNORECASE)
_TIMES_SAID = re.compile(r"[a-z)\]]\s+[x×]\s?(\d{1,2})\b", re.IGNORECASE)

#: A final screen's line that names a day.
_DATE_LABEL = re.compile(r"\b(date|day|departure|departs|travel|journey|leaving)\b", re.IGNORECASE)
#: A choice's line that names a class, a day or a quantity.
_CLASS_LABEL = re.compile(r"\b(class|seat ?type|seat class|coach)\b", re.IGNORECASE)
_QTY_LABEL = re.compile(r"\b(qty|quantity|copies)\b", re.IGNORECASE)


def names_class(text: str) -> bool:
    """Whether these words name a travel class ("AC Lower / Standard (Berth)")."""
    return bool(_CLASS.search(text or ""))


def class_in(text: str) -> str | None:
    """The travel class these words name, as the contract keeps it ("ac lower")."""
    found = _CLASS.search(text or "")
    return _norm(found.group(1)) if found else None


def is_class_label(label: str) -> bool:
    """Whether a detail's name says it is the class (`Intent.chose`)."""
    return bool(_CLASS_LABEL.search(label or ""))

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _norm(words: str) -> str:
    plain = " ".join((words or "").lower().split())
    return plain.replace("parlour", "parlor")


def dates_in(text: str, today: datetime.date) -> list[datetime.date]:
    """Every whole day a short text names: 28-11-2026, 2026-11-28, 28/11,
    "28 Nov 2026", "Nov 28, 2026", "28 November"."""
    found: list[datetime.date] = []
    lowered = (text or "").lower()

    def add(year: int, month: int, day: int) -> None:
        try:
            found.append(datetime.date(year, month, day))
        except ValueError:
            pass

    for m in re.finditer(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", lowered):
        add(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    for m in re.finditer(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", lowered):
        add(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3})[a-z]*\.?,?\s*(\d{4})?\b",
                         lowered):
        if m.group(2) in _MONTHS:
            add(int(m.group(3) or today.year), _MONTHS[m.group(2)], int(m.group(1)))
    for m in re.finditer(r"\b([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(\d{4})?\b",
                         lowered):
        if m.group(1) in _MONTHS:
            add(int(m.group(3) or today.year), _MONTHS[m.group(1)], int(m.group(2)))
    return list(dict.fromkeys(found))


@dataclass(frozen=True)
class Intent:
    """What a goal asks for. `wanted` holds only what it states, by name:
    quantity, class, date (ISO), origin, destination, edition, format,
    field. `unresolved` names what a task of its kind needs and the goal left
    open: asked or chosen on the way, never assumed."""

    kind: str
    wanted: dict[str, str] = field(default_factory=dict)
    unresolved: tuple[str, ...] = ()
    today: datetime.date = field(default_factory=datetime.date.today, compare=False)
    #: What the goal itself states: mandatory, never replaced by what a page
    #: or a model later says (2026-11-25, the independent review, A).
    stated: frozenset[str] = frozenset()

    def chose(self, facts: list[Detail], by_person: bool = False) -> "Intent":
        """Choices made in this run. Facts read off a page or picked by a model
        fill only what the goal left open; a requirement the goal states is
        changed only by the person's own answer (`by_person`): a model's pick
        of AC Business does not make a goal's "economy" AC Business
        (2026-11-25, the independent review, A)."""
        wanted = dict(self.wanted)
        found: dict[str, str] = {}
        for fact in facts:
            label, value = fact.label or "", fact.value or ""
            if _CLASS_LABEL.search(label):
                seat = _CLASS.search(value)
                found["class"] = _norm(seat.group(1)) if seat else _norm(value)
            elif _DATE_LABEL.search(label):
                days = dates_in(value, self.today)
                if days:
                    found["date"] = days[0].isoformat()
            elif _QTY_LABEL.search(label) and re.search(r"\d+", value):
                found["quantity"] = re.search(r"\d+", value).group(0)
            elif _PAY_LABEL.search(label) and payment_way(value):
                found["payment"] = payment_way(value)
        for key, value in found.items():
            if key in self.stated and not by_person:
                continue
            wanted[key] = value
        unresolved = tuple(u for u in self.unresolved if u not in wanted)
        return replace(self, wanted=wanted, unresolved=unresolved)


def intent_of(goal: str, today: datetime.date | None = None, kind: str | None = None) -> Intent:
    """The mandatory constraints a goal states, and what it leaves open.

    `kind`: what the task is, as the model read the whole goal (2026-11-26,
    `task_spec.TaskSpec.intent_kind`). Given, it decides; the words below only
    decide for a goal with no reading (a written plan, a test), because they
    cannot read "don't order"."""
    today = today or datetime.date.today()
    text = " ".join((goal or "").split())
    wanted: dict[str, str] = {}
    if kind in ("travel", "shopping", "lookup"):
        pass
    elif _TRAVEL.search(text) or (_FROM_TO.search(text) and re.search(r"\bbook\b", text, re.I)):
        kind = "travel"
    elif _SHOPPING.search(text):
        kind = "shopping"
    else:
        kind = "lookup"

    edition = _EDITION.search(text)
    if edition:
        wanted["edition"] = (f"{int(edition.group(1))}{edition.group(2).lower()}"
                             if edition.group(1) else _ORDINALS[edition.group(3).lower()])
    found_format = _FORMAT.search(text)
    if found_format:
        wanted["format"] = _FORMATS[found_format.group(1).lower()]

    most = _MOST.search(text)
    if most:
        wanted["most"] = amount_key(most.group("amount"))
    if kind in ("shopping", "travel"):
        way = payment_way(text)
        if way:
            wanted["payment"] = way
    unresolved: list[str] = []
    if kind == "shopping":
        said = _QUANTITY_GOAL.search(text)
        number = (int(said.group(1)) if said and said.group(1).isdigit()
                  else _NUMBERS.get(said.group(1).lower(), 1) if said else 1)
        # Never more than one of anything unless the goal says so (CLAUDE.md).
        wanted["quantity"] = str(number if 1 <= number <= 20 else 1)
    if kind == "travel":
        seat = _CLASS.search(text)
        if seat:
            wanted["class"] = _norm(seat.group(1))
        days = _travel_day(text, today)
        if days is not None:
            wanted["date"] = days.isoformat()
        train = _train_of(text)
        if train:
            wanted["train"] = train
        places = _FROM_TO.search(text)
        if places:
            wanted["origin"] = _norm(places.group(1))
            wanted["destination"] = _norm(places.group(2))
        unresolved = [k for k in ("origin", "destination", "date", "class") if k not in wanted]
    if kind == "lookup":
        for name, pattern in _LOOKUP_FIELDS:
            if re.search(pattern, text, re.IGNORECASE):
                wanted["field"] = name
                break
        else:
            unresolved.append("field")
    return Intent(kind=kind, wanted=wanted, unresolved=tuple(unresolved), today=today,
                  stated=frozenset(wanted))


#: A most the goal sets on the price: "under Rs 2000", "at most 1,500 rupees".
_MOST = re.compile(r"\b(?:under|below|less than|up to|at most|not more than|no more than|"
                   r"max(?:imum)?(?: of)?|within|budget(?: of)?)\s*(?P<amount>" + MONEY.pattern
                   + r"|[\d,]{3,}\s*(?:rupees|rs\b))", re.IGNORECASE)
_TRAIN_NAME = re.compile(r"\b([a-z]+(?:\s[a-z]+)?)\s+(express|line|mail)\b", re.IGNORECASE)
_TRAIN_CODE = re.compile(r"\b(\d{1,3})\s?(up|dn)\b", re.IGNORECASE)
_NOT_A_NAME = {"the", "a", "an", "on", "by", "in", "take", "book", "seat", "ticket", "train"}


def _train_of(text: str) -> str | None:
    """A train the goal names: "the Green Line", "Karakoram Express", "6DN"."""
    code = _TRAIN_CODE.search(text)
    if code:
        return f"{int(code.group(1))}{code.group(2).lower()}"
    named = _TRAIN_NAME.search(text)
    if not named:
        return None
    words = [w for w in named.group(1).lower().split() if w not in _NOT_A_NAME]
    return " ".join(words + [named.group(2).lower()]) if words else None


def _travel_day(text: str, today: datetime.date) -> datetime.date | None:
    """The day a travel goal names, by the same reader the travel planner
    uses (`details.find_day`): "tomorrow", "next Friday", "28 November"."""
    try:
        from backend.orchestrator.details import find_day
    except ImportError:  # pragma: no cover - the module is always there
        return None
    when, _ = find_day(text, today)
    return when


# --- the page against it --------------------------------------------------------------


def _all(pattern: re.Pattern[str], text: str) -> list[re.Match[str]]:
    return list(pattern.finditer(text or ""))


#: A line that names what is chosen, as a page labels it.
_CLASS_LINE = re.compile(r"\b(?:class|seat\s*type|seat\s*class|coach\s*class|berth)\b"
                         r"\s*[:\-\u2013]?\s*(" + "|".join(c.replace(" ", r"\s+") for c in CLASSES)
                         + r")\b", re.IGNORECASE)
_DATE_LINE = re.compile(r"\b(?:(?:travel|journey|departure)\s+)?(?:date|departs?|departure|leaving)"
                        r"\b\s*[:\-\u2013]?\s*([^\n]{0,40})", re.IGNORECASE)
_NOT_THE_TRIP = re.compile(r"(booking|order|issue|issued|print|printed|current|today'?s|"
                           r"birth|expiry)\s*$", re.IGNORECASE)
_ITEM_LABEL = re.compile(r"\b(item|you chose|chosen|product|title|book|in the order|ordering)\b",
                         re.IGNORECASE)
_TRAIN_LABEL = re.compile(r"\b(train|you chose|chosen|ride)\b", re.IGNORECASE)
_TRAIN_LINE = re.compile(r"\btrain\b\s*[:\-\u2013]\s*([^\n]{2,60})", re.IGNORECASE)


def _editions(text: str) -> set[str]:
    return {(f"{int(m.group(1))}{m.group(2).lower()}" if m.group(1)
             else _ORDINALS[m.group(3).lower()]) for m in _all(_EDITION, text)}


def _formats(text: str) -> set[str]:
    return {_FORMATS[m.group(1).lower()] for m in _all(_FORMAT, text)}


@dataclass(frozen=True)
class Finding:
    """One requirement against the page (2026-11-25, the second independent
    review): "match" when the page states the wanted value as the chosen one;
    "mismatch" when it states another; "ambiguous" when it names several and
    does not say which is chosen; "missing" when it says nothing either way.
    Only a match is a verified match: a page silent on a requirement has not
    shown that it is met."""

    key: str
    status: str
    said: str = ""


def _one_of(name: str, wanted: str, selected: set[str], anywhere: set[str],
            shown) -> Finding:
    """The selected value against the wanted one: what is selected when the
    page says (`selected`); else what the page names at all, and several
    names with the wanted one among them are not taken as right — which one
    is in the order cannot be told (2026-11-25, the independent review, B)."""
    if selected:
        other = sorted(selected - {wanted})
        if other:
            return Finding(name, "mismatch",
                           f"The page has {shown(other)} chosen, not {shown([wanted])}.")
        return Finding(name, "match")
    if not anywhere:
        return Finding(name, "missing", f"The page does not show {shown([wanted])}, so I "
                                        f"can't check the {name} is the one you asked for.")
    if anywhere == {wanted}:
        return Finding(name, "match")
    if wanted not in anywhere:
        return Finding(name, "mismatch", f"The page shows {shown(sorted(anywhere))}, not "
                                         f"{shown([wanted])} as you asked.")
    return Finding(name, "ambiguous", f"I can't tell which {name} is chosen: the page shows "
                                      f"{shown(sorted(anywhere))}.")


def _payment_finding(wanted: str, chosen: set[str], anywhere: set[str]) -> Finding:
    """The way to pay against the page: what is chosen when the page says;
    else the one way it names, when it names only one. Several named with
    none chosen is not held against it: pages list every way they take ("We
    accept Visa, Mastercard, cash on delivery")."""
    def shown(ways) -> str:
        return " or ".join(PAY_SHOWN.get(x, x) for x in sorted(ways))
    if chosen:
        if chosen - {wanted}:
            return Finding("payment", "mismatch", f"The page has {shown(chosen - {wanted})} "
                                                  f"chosen, not {shown([wanted])}.")
        return Finding("payment", "match")
    if len(anywhere) == 1 and wanted not in anywhere:
        return Finding("payment", "mismatch", f"The page shows {shown(anywhere)}, not "
                                              f"{shown([wanted])} as you asked.")
    return Finding("payment", "match" if wanted in anywhere else "missing",
                   "" if wanted in anywhere else
                   f"The page does not show {shown([wanted])}.")


def material(intent: Intent) -> tuple[str, ...]:
    """The requirements a press that books or orders must see met on the page
    itself, not merely not contradicted (2026-11-25, the second independent
    review: a review with no class on it passed as "no conflict"). A travel
    booking: which day, which class, and the train when the goal names one.
    Not the stations: they are set in the site's own search form, read back to
    the person and agreed, and a booking's pages name the train chosen from
    that search's results (the train fixes the route) rather than repeating
    the stations — Pakistan Railways' passenger and summary pages do; a page
    that names other stations is still caught (`assess`). An order: the
    edition and format the goal names, a quantity other than one, and a price
    limit. One copy is what an order holds when its page does not say
    otherwise, so a page silent on a quantity of one is not held against it."""
    if intent.kind == "travel":
        keys: tuple[str, ...] = ("date", "class", "train")
    elif intent.kind == "shopping":
        keys = ("edition", "format", "most") + (
            ("quantity",) if intent.wanted.get("quantity", "1") != "1" else ())
    else:
        keys = ()
    return tuple(k for k in keys if k in intent.wanted)


def _place_named(place: str, text: str) -> bool:
    words = [w for w in _norm(place).split() if len(w) > 1]
    plain = set(re.findall(r"[a-z0-9]+", _norm(text)))
    return bool(words) and words[0] in plain


def assess(intent: Intent, text: str, details: list[Detail],
           quantities: "list[str] | tuple[str, ...]" = (),
           selected: "list[str] | tuple[str, ...]" = (),
           context: str = "") -> list[Finding]:
    """Each requirement the goal (or the person, later) set, against the page
    as it stands before a final screen. What is compared is what is *chosen*
    — a labelled line ("Seat type: AC Business"), a line read off the page
    (`details`, which must be the page's own, never SIMBA's memory of a
    choice), a ticked choice or a list's value (`selected`) — and, only when
    none of those says, what the review's text names at all. `text` is the
    review's own text (the open dialog's when one is on top); `context` is the
    whole page behind it, read only for where from, where to and which day —
    a search summary behind a class dialog states those — never for a class,
    an edition or an amount, which a fare table or a carousel names for
    everything on offer."""
    found: list[Finding] = []
    wanted = intent.wanted
    lines = " ".join(f"{d.label}: {d.value}" for d in details)
    seen_text = f"{text or ''} {lines}"
    picked = " ".join(selected)
    items = " ".join(d.value for d in details if _ITEM_LABEL.search(d.label or ""))

    if "edition" in wanted:
        found.append(_one_of("edition", wanted["edition"], _editions(f"{items} {picked}"),
                             _editions(seen_text),
                             lambda xs: "the " + ", ".join(xs) + " edition"))
    if "format" in wanted:
        found.append(_one_of("format", wanted["format"], _formats(f"{items} {picked}"),
                             _formats(seen_text), lambda xs: ", ".join(xs)))
    if "payment" in wanted:
        # Not `material`: a review that does not say how it will be paid is
        # not held against it; another way chosen, or several with none
        # chosen, is (2026-11-28).
        chosen_ways = _payment_ways(picked) | {
            way for d in details if _PAY_LABEL.search(d.label or "")
            for way in _payment_ways(d.value)}
        found.append(_payment_finding(wanted["payment"], chosen_ways, _payment_ways(seen_text)))
    if "class" in wanted:
        chosen = {_norm(m.group(1)) for m in _all(_CLASS_LINE, text)}
        chosen |= {_norm(m.group(1)) for d in details if _CLASS_LABEL.search(d.label or "")
                   for m in _all(_CLASS, d.value)}
        chosen |= {_norm(m.group(1)) for m in _all(_CLASS, picked)}
        found.append(_one_of("class", wanted["class"], chosen,
                             {_norm(m.group(1)) for m in _all(_CLASS, seen_text)},
                             lambda xs: "the class " + ", ".join(xs)))
    if "train" in wanted:
        named = [d.value for d in details if _TRAIN_LABEL.search(d.label or "")]
        named += [m.group(1) for m in _all(_TRAIN_LINE, text)]
        title = wanted["train"].title()
        if named and not any(_names_train(n, wanted["train"]) for n in named):
            found.append(Finding("train", "mismatch", f"The page has {named[0].strip()} "
                                                      f"chosen, not the {title} you asked for."))
        elif named or _names_train(seen_text, wanted["train"]):
            found.append(Finding("train", "match"))
        else:
            found.append(Finding("train", "missing", f"The page does not name the {title}, "
                                                     f"so I can't check it is the train you "
                                                     f"asked for."))
    if "date" in wanted:
        want = datetime.date.fromisoformat(wanted["date"])
        day = f"{want.day} {want.strftime('%B %Y')}"
        stated = [(d.label, d.value) for d in details if _DATE_LABEL.search(d.label or "")]
        stated += [(m.group(0)[:m.start(1) - m.start(0)].strip(" :-–"), m.group(1))
                   for m in _all(_DATE_LINE, text)
                   if not _NOT_THE_TRIP.search(text[max(0, m.start() - 12):m.start()])]
        result: Finding | None = None
        for label, value in stated:
            days = dates_in(value, intent.today)
            if days and want not in days:
                result = Finding("date", "mismatch",
                                 f"The page says {label} {value.strip()}, not {day}.")
                break
            if days:
                result = Finding("date", "match")
        if result is None:
            result = (Finding("date", "match")
                      if want in dates_in(f"{seen_text} {context}", intent.today) else
                      Finding("date", "missing", f"The page does not show the day, {day}, so "
                                                 f"I can't check it is the one you asked for."))
        found.append(result)
    for key, word in (("origin", "from"), ("destination", "to")):
        if key in wanted:
            place = wanted[key].title()
            found.append(Finding(key, "match")
                         if _place_named(wanted[key], f"{seen_text} {context}") else
                         Finding(key, "missing", f"The page does not show {place}, so I can't "
                                                 f"check the journey is {word} it."))
    if "quantity" in wanted:
        counts = [m.group(1) for m in _all(_QUANTITY_SAID, seen_text)]
        counts += [m.group(1) for m in _all(_TIMES_SAID, seen_text)]
        counts += [q.strip() for q in quantities if (q or "").strip().isdigit()]
        other = sorted({str(int(c)) for c in counts} - {wanted["quantity"]})
        if other:
            found.append(Finding("quantity", "mismatch",
                                 f"The page has {', '.join(other)} where you asked for "
                                 f"{wanted['quantity']}."))
        elif counts:
            found.append(Finding("quantity", "match"))
        else:
            found.append(Finding("quantity", "missing", f"The page does not say how many, so "
                                                        f"I can't check it is "
                                                        f"{wanted['quantity']}."))
    if "most" in wanted:
        total = total_of(text)
        if total is not None and float(total) > float(wanted["most"]):
            found.append(Finding("most", "mismatch",
                                 f"The total is {_money(total)}, more than the "
                                 f"{_money(wanted['most'])} you said."))
        elif total is not None:
            found.append(Finding("most", "match"))
        else:
            found.append(Finding("most", "missing", f"The page does not show one total, so I "
                                                    f"can't check it is under "
                                                    f"{_money(wanted['most'])}."))
    return found


def conflicts(intent: Intent, text: str, details: list[Detail],
              quantities: "list[str] | tuple[str, ...]" = (),
              selected: "list[str] | tuple[str, ...]" = (),
              context: str = "", strict: bool = True) -> list[str]:
    """Where the page, as it stands before a final screen, does not show what
    was asked for: each as a plain sentence (`assess`). A wrong value, or
    several with nothing saying which is chosen, always. A requirement the
    page is silent on, when it is `material` to the press (`strict`, the
    default since 2026-11-25): a review that does not show the class asked
    for has not shown it is the class asked for. `strict=False` reads only
    what the page contradicts."""
    keep = set(material(intent)) if strict else set()
    return [f.said for f in assess(intent, text, details, quantities, selected, context)
            if f.status in ("mismatch", "ambiguous")
            or (f.status == "missing" and f.key in keep)]


def _names_train(text: str, train: str) -> bool:
    plain = _norm(re.sub(r"(\d{1,3})\s?(up|dn)\b", r"\1\2", text, flags=re.IGNORECASE))
    return all(word in plain.split() or word in plain for word in train.split())


# --- the total of what is agreed ----------------------------------------------------------

#: Labels of a transaction's total, strongest first. Never "Subtotal"; never a
#: bare amount: a recommendation strip or another train's fare is not it.
_TOTAL_LABELS = (
    r"grand\s+total",
    r"(?:order|cart|basket|booking|ticket)\s+total|total\s+(?:amount|payable|due|price|fare|"
    r"to\s+pay|bill)|amount\s+(?:payable|due|to\s+pay)|net\s+payable|you\s+pay|payable",
    r"total",
)


def total_of(text: str) -> str | None:
    """The total a page labels as the transaction's own, as a number; None
    when it labels none, or labels several that differ (a list of trains each
    with its own total): then there is no one total to hold a yes to."""
    for label in _TOTAL_LABELS:
        pattern = re.compile(r"\b(?:" + label + r")\b[^\S\n]*(?:\([^)\n]{0,30}\))?[^\S\n]*"
                             r"[:\-\u2013]?\s{0,3}(?P<amount>" + MONEY.pattern + r")",
                             re.IGNORECASE)
        found = {amount_key(m.group("amount")) for m in pattern.finditer(text or "")}
        if len(found) == 1:
            return next(iter(found))
        if found:
            return None
    return None


# --- what the person agreed to -----------------------------------------------------------


@dataclass(frozen=True)
class ActionContract:
    """One reading of what a final screen is about: the website, the press
    (its words and the browser's identity for it), every amount the review
    text states, and the person's choices the page states. Taken when the
    final screen is shown, and again straight before the press."""

    host: str
    target: str | None
    node: int | None
    amounts: frozenset[str] = frozenset()
    choices: frozenset[tuple[str, str]] = frozenset()
    #: The transaction's own total, as the page labels it (`total_of`).
    total: str | None = None
    #: What is being ordered or booked, by the name the run gave it.
    item: str | None = None
    #: What a press on the target would do, read from the element itself:
    #: its tag, type, the form's method and where it sends (or the link's
    #: address). Two buttons with the same words are not the same press.
    effect: tuple[str, ...] | None = None


def drift(agreed: ActionContract, now: ActionContract) -> list[str]:
    """What is different from what the person agreed to, in plain sentences.
    Empty: the yes stands. More on the page (a new line) is not a difference;
    anything agreed that is no longer there, or another website or button, is."""
    said: list[str] = []
    if now.host != agreed.host:
        said.append(f"The website is now {now.host or 'another one'}, not {agreed.host}.")
    if agreed.target is not None:
        if now.target is None:
            said.append(f"“{agreed.target}” is no longer on the page.")
        elif now.target != agreed.target:
            said.append(f"The button now says “{now.target}”, not “{agreed.target}”.")
    if agreed.effect is not None and now.target is not None and now.effect != agreed.effect:
        said.append(f"The button “{now.target}” on the page now is not the one you agreed to: "
                    f"it would do something else.")
    if agreed.total is not None and now.total != agreed.total:
        said.append(f"The total is now {_money(now.total)}, not {_money(agreed.total)}."
                    if now.total is not None else
                    f"I can no longer read the total of {_money(agreed.total)} on the page.")
    if agreed.item is not None and now.item != agreed.item:
        said.append(f"The page is now about {now.item}, not {agreed.item}."
                    if now.item else f"{agreed.item} is no longer on the page.")
    for key in sorted(agreed.amounts - now.amounts):
        said.append(f"The page no longer shows {_money(key)}.")
    for label, value in sorted(agreed.choices - now.choices):
        said.append(f"The page no longer shows {label}: {value}.")
    return said


# --- what came of it -------------------------------------------------------------------------

#: A site's own confirmation that an order, booking, registration or
#: application went through (`loop.ORDER_DONE_TEXT`, and more).
CONFIRMATION = re.compile(
    r"(thank you for your (order|purchase|booking|registration|application)|"
    r"your (order|booking) (no\.?|number|#|id|reference)|"
    r"(order|booking|reservation) (has been |was |is )?(placed|confirmed|received|successful)|"
    r"booking (is )?confirmed|payment (was )?successful|registration (is )?(complete|successful)|"
    r"application (has been |was )?(submitted|received))", re.IGNORECASE)


#: A reference the site gives a transaction: "Your order no. is 4711",
#: "Booking reference: PR-1". It has a digit in it.
_REFERENCE = re.compile(
    r"\b(?:order|booking|reference|ref|confirmation|transaction|ticket|pnr|receipt|tracking)"
    r"\s*(?:no\.?|number|#|id|code)?\s*(?:is|:|#)?\s*#?\s*"
    r"(?P<ref>[A-Z0-9][A-Z0-9-]{2,}\d|\d{2,}[A-Z0-9-]*)\b", re.IGNORECASE)
_SMALL = {"the", "and", "for", "with", "from", "book", "edition", "paperback", "hardcover", "by"}


def references(text: str) -> list[str]:
    """Every transaction reference a text states, in order."""
    return list(dict.fromkeys(m.group("ref").upper() for m in _REFERENCE.finditer(text or "")
                              if re.search(r"\d", m.group("ref"))))


def names_item(text: str, item: str) -> bool:
    words = [w for w in re.findall(r"[a-z0-9]+", item.lower()) if len(w) > 2 and w not in _SMALL]
    plain = " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))
    return bool(words) and all(w in plain.split() for w in words[:3])


@dataclass(frozen=True)
class Outcome:
    """What came of a press that changes something: "confirmed", "refused"
    or "uncertain"; the site's reference for it, when it gave a new one; and,
    when not confirmed, why, in a plain sentence the person is told."""

    kind: str
    reference: str | None = None
    why: str = ""


NO_PROOF = ("The site said thank you, but gave no order number and did not name what was "
            "ordered beside it, so I can't be sure this order went through.")
NO_WORD = "The site did not say that it went through."

#: Where a page goes on to something other than the confirmation: a list of
#: other products, recommendations, what others bought.
_ELSEWHERE = re.compile(
    r"(you (may|might) also (like|need|enjoy)|customers (also|who) (bought|viewed|purchased)|"
    r"frequently bought|related (products|items|books)|recommended (for you|products|books)?|"
    r"recently viewed|people also|similar (items|products|books)|best ?sellers?|trending|"
    r"top picks|new arrivals|more from|continue shopping|featured)", re.IGNORECASE)
#: How far from the site's confirmation its order number, the item and the
#: total may be and still be about it (characters): the confirmation's own
#: panel, not the rest of the page.
_BEFORE, _AFTER = 200, 450


def _regions(before: str, after: str) -> list[str]:
    """The parts of the page after the press that are a new confirmation and
    what stands next to it: each confirmation whose surroundings were not on
    the page before, from a little above it to a little below, and never past
    a heading for other things (recommendations, bestsellers)."""
    out: list[str] = []
    for m in CONFIRMATION.finditer(after or ""):
        near = (after or "")[max(0, m.start() - 40):m.end() + 40]
        if near in (before or ""):
            continue
        start = max(0, m.start() - _BEFORE)
        end = min(len(after), m.end() + _AFTER)
        head = after[start:m.start()]
        cut = None
        for other in _ELSEWHERE.finditer(head):
            cut = other.end()
        if cut is not None:
            start += cut
        tail = _ELSEWHERE.search(after, m.end(), end)
        if tail is not None:
            end = tail.start()
        out.append(after[start:end])
    return out


def judge(before: str, after: str, said: "list[str] | tuple[str, ...]",
          agreed: ActionContract | None = None) -> Outcome:
    """What came of the press, for *this* transaction (2026-11-25, the
    independent review, E; tightened the same day by the second review, 1).
    Confirmed only by a confirmation that is new (not a banner from before
    the press) **and** tied to this attempt by what stands beside it, in the
    confirmation's own panel (`_regions`), never by something elsewhere on
    the page:

    * a reference the page did not have before (the site's order or booking
      number), or
    * the item agreed to, named there, and — when a total was agreed — that
      total stated there too.

    A confirmation that states another total than the one agreed is not this
    order. A bare "Thank you for your order", or one with the item named only
    in a recommendation strip, is uncertain, and says so."""
    new_word = len(CONFIRMATION.findall(after or "")) > len(CONFIRMATION.findall(before or ""))
    if new_word:
        regions = _regions(before, after) or [after or ""]
        old = set(references(before))
        fresh = [r for region in regions for r in references(region) if r not in old]
        totals = {t for t in (total_of(region) for region in regions) if t is not None}
        total = next(iter(totals)) if len(totals) == 1 else total_of(after)
        if agreed is not None and agreed.total and total and total != agreed.total:
            return Outcome("uncertain", fresh[0] if fresh else None,
                           f"The site's confirmation says {_money(total)}, not the "
                           f"{_money(agreed.total)} you agreed to.")
        if fresh:
            return Outcome("confirmed", fresh[0])
        if agreed is not None and agreed.item:
            for region in regions:
                if not names_item(region, agreed.item):
                    continue
                if agreed.total is None or agreed.total in amounts_in(region):
                    return Outcome("confirmed")
        return Outcome("uncertain", None, NO_PROOF)
    if said:
        return Outcome("refused", None, " ".join(said))
    return Outcome("uncertain", None, NO_WORD)


def outcome(before: str, after: str, said: "list[str] | tuple[str, ...]",
            agreed: ActionContract | None = None) -> str:
    """`judge`'s kind alone."""
    return judge(before, after, said, agreed).kind
