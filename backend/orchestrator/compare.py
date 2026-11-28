"""Comparing what a results page lists, by arithmetic (2026-11-27).

Which listing is cheapest is a sum, not a judgement. The model chose a laptop
battery as "the cheapest laptop" on OLX (26 Nov, BUGS.md O8), and on PakWheels
"PKR 24 lacs" was read as "PKR 24", so no comparison of cars could be right.
Here the options a page showed (each a card the page drew, its name and price
read off the page) are filtered and ordered by code:

  * amounts as Pakistani sites write them: "Rs. 12,899", "PKR 24 lacs" (24 x
    100,000), "1.2 crore" (12,000,000), "Rs 15,000/-";
  * a model year from a listing's name ("Suzuki Alto 2019 VXR");
  * a limit the goal sets ("under Rs 50,000", "below 80k", "within 30 lac");
  * accessories left out unless they are what was asked for (a battery is not
    a laptop, a strap is not a watch);
  * the choice the goal asks for: the cheapest, the most expensive, the newest
    or the oldest. A goal that asks none of these is left to the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_NUMBER = r"(\d[\d,]*(?:\.\d+)?)"
_UNITS = {"lac": 100_000, "lacs": 100_000, "lakh": 100_000, "lakhs": 100_000,
          "crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000,
          "k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000,
          # Urdu "thousand", as people here write a price (2026-11-27).
          "hazar": 1_000, "hazaar": 1_000, "hajar": 1_000}
_UNIT = r"(lacs?|lakhs?|crores?|cr|k|thousand|million|m|hazaa?r|hajar)"
_AMOUNT = re.compile(
    r"(?:(?:rs\.?|pkr|₨|\$|£|€|usd)\s*)?" + _NUMBER
    + r"\s*(lacs?|lakhs?|crores?|cr|k|thousand|million|m)?\b(?:\s*/-)?"
    # The currency after the amount: "53,999 - PKR" (mega.pk, 2026-11-27).
    + r"(?:\s*-?\s*(?:pkr|rs)\b\.?)?", re.IGNORECASE)
_CURRENCY = re.compile(r"rs\.?|pkr|₨|\$|£|€|usd|/-|\blacs?\b|\blakhs?\b|\bcrores?\b", re.IGNORECASE)
_YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_LIMIT = re.compile(
    r"\b(?:under|below|less than|within|max(?:imum)?|up to|upto|not more than|budget(?: of)?|"
    r"till)\s*"
    r"(?:rs\.?|pkr|₨)?\s*" + _NUMBER + r"\s*" + _UNIT + r"?\b"
    # Urdu, after the amount: "50 hazar se kam".
    r"|\b(?:rs\.?|pkr|₨)?\s*" + _NUMBER.replace("(", "(?P<urdu>", 1) + r"\s*"
    + _UNIT.replace("(", "(?P<urdu_unit>", 1) + r"?\s*(?:se|say) kam\b",
    re.IGNORECASE)
#: The least, when the goal says so (2026-11-27): "above 1 lakh", "over 30k".
_FLOOR = re.compile(
    r"\b(?:over|above|more than|at least|min(?:imum)?|starting (?:at|from))\s*"
    r"(?:rs\.?|pkr|₨)?\s*" + _NUMBER + r"\s*" + _UNIT + r"?\b", re.IGNORECASE)
#: Both: "between 30,000 and 50,000", "30k to 50k", "Rs 30,000 - 50,000".
_RANGE = re.compile(
    r"\b(?:between\s*)?(?:rs\.?|pkr|₨)?\s*" + _NUMBER + r"\s*" + _UNIT + r"?\s*"
    r"(?:and|to|-|–)\s*(?:rs\.?|pkr|₨)?\s*" + _NUMBER + r"\s*" + _UNIT + r"?\b",
    re.IGNORECASE)
_ACCESSORIES = re.compile(
    r"\b(batter(?:y|ies)|charger|adapter|cable|case|cover|sleeve|bag|strap|band|protector|"
    r"skin|stand|mount|holder|keyboard cover|screen guard|spare|parts?|replacement|"
    r"box only|empty box|dummy)\b", re.IGNORECASE)

CHEAPEST = re.compile(r"\b(cheapest|lowest|least expensive|most affordable|best price|"
                      r"lowest price|budget|cheap|sab se sast[ae]|sast[ae])\b", re.IGNORECASE)
DEAREST = re.compile(r"\b(most expensive|highest price|priciest|costliest|dearest|"
                     r"sab se mehng[ae]|mehng[ae])\b",
                     re.IGNORECASE)
NEWEST = re.compile(r"\b(newest|latest|most recent|newer)\b", re.IGNORECASE)
OLDEST = re.compile(r"\b(oldest|earliest)\b", re.IGNORECASE)


def amount(text: str) -> float | None:
    """The amount a price says, in its own currency's units, or None."""
    text = text or ""
    for found in _AMOUNT.finditer(text):
        whole = found.group(0)
        unit = (found.group(2) or "").lower()
        if not _CURRENCY.search(whole) and unit not in _UNITS:
            continue  # a bare number is not a price
        try:
            value = float(found.group(1).replace(",", ""))
        except ValueError:
            continue
        return value * _UNITS.get(unit, 1)
    return None


def year_of(name: str) -> int | None:
    found = _YEAR.search(name or "")
    return int(found.group(1)) if found else None


def _value(number: str | None, unit: str | None) -> float | None:
    try:
        value = float((number or "").replace(",", ""))
    except ValueError:
        return None
    return value * _UNITS.get((unit or "").lower(), 1)


def _limit(found: re.Match) -> float | None:
    if found.group("urdu"):
        return _value(found.group("urdu"), found.group("urdu_unit"))
    return _value(found.group(1), found.group(2))


def range_of(goal: str) -> tuple[float | None, float | None]:
    """The least and the most the goal will pay, each when it says so:
    "under Rs 50,000" is (None, 50000), "above 1 lakh" (100000, None),
    "between 30k and 50k" (30000, 50000). A range with its unit said once
    ("30 to 50 thousand") reads that unit for both. Two bare numbers
    ("iPhone 13 to 15") are not a range: "between", a currency or a unit
    must say they are money."""
    text = goal or ""
    both = _RANGE.search(text)
    if both and (re.match(r"\s*between", both.group(0), re.IGNORECASE)
                 or _CURRENCY.search(both.group(0)) or both.group(2) or both.group(4)):
        low = _value(both.group(1), both.group(2) or both.group(4))
        high = _value(both.group(3), both.group(4) or both.group(2))
        if low is not None and high is not None and 0 < low < high:
            return low, high
    most = _LIMIT.search(text)
    least = _FLOOR.search(text)
    return (_value(least.group(1), least.group(2)) if least else None,
            _limit(most) if most else None)


def limit_of(goal: str) -> float | None:
    """The most the goal will pay, when it says so."""
    return range_of(goal)[1]


#: What a shop's search box cannot use (2026-11-27, live PriceOye: "Samsung
#: phones under 50000" was typed, and a shop's search matches words; it does
#: not read prices). Limits and orders are applied to the results instead.
_NOT_SEARCHED = [
    _LIMIT, _FLOOR,
    re.compile(r"\b(?:rs\.?|pkr|₨)\s*\d[\d,]*(?:\.\d+)?\s*" + _UNIT + r"?", re.IGNORECASE),
    re.compile(r"\b(?:the\s+)?(?:cheapest|lowest priced?|least expensive|most affordable|"
               r"best price|cheap|most expensive|priciest|costliest|newest|latest|oldest|"
               r"sab se sast[ae]|sast[ae]|sab se mehng[ae]|mehng[ae]|"
               r"compare|comparison of|prices? of|price list)\b", re.IGNORECASE),
]


def search_words(typed: str) -> str:
    """What a shop's search box should be given: the thing, without the
    limits and orders a search cannot use. "Samsung phones under 50000"
    becomes "Samsung phones". Nothing left, and the words are kept as typed."""
    text = typed or ""
    # A range only when it is money: "iPhone 13 to 15" keeps its numbers.
    text = _RANGE.sub(lambda found: " " if (
        re.match(r"\s*between", found.group(0), re.IGNORECASE) or _CURRENCY.search(found.group(0))
        or found.group(2) or found.group(4)) else found.group(0), text)
    for pattern in _NOT_SEARCHED:
        text = pattern.sub(" ", text)
    text = " ".join(text.split())
    text = re.sub(r"(?:\s+(?:in|for|on|with|of|and|the|a|an|me|under|below|above|over))+\s*$",
                  "", " " + text, flags=re.IGNORECASE)
    words = text.strip(" ,.-")
    return words if re.search(r"[a-z0-9]", words, re.IGNORECASE) else (typed or "").strip()


def is_accessory(name: str, item: str) -> bool:
    """A name that is an accessory of the thing, not the thing asked for."""
    word = _ACCESSORIES.search(name or "")
    return bool(word) and not re.search(rf"\b{re.escape(word.group(1))}", item or "", re.IGNORECASE)


#: Kinds of thing a listing can be. One of another kind than the thing asked
#: for is not it (2026-11-27, live PriceOye: "P9 Wireless On-Ear Stereo
#: Earphones" and "Samsung Galaxy Fit 3" compared as Samsung phones; Daraz: a
#: Spiderman "Wrist" toy as a Casio wrist watch).
_KINDS = {
    "phone": r"(smart ?|cell ?|mobile ?)?phones?|mobiles?",
    "audio": r"ear ?phones?|ear ?buds?|buds|head ?phones?|head ?sets?|airpods|hands ?free|speakers?",
    "wearable": r"smart ?watch(es)?|watch(es)?|fitness band|smart ?band|galaxy fit|trackers?",
    "computer": r"laptops?|notebooks?|macbook|chromebook",
    "tablet": r"tablets?|ipad|tab",
    "power": r"chargers?|power ?banks?|cables?|adapters?",
    "cover": r"cases?|covers?|protectors?|screen ?guards?",
    "toy": r"toys?",
    "car": r"cars?|sedan|hatchback",
}
_KIND = {kind: re.compile(rf"\b({words})\b", re.IGNORECASE) for kind, words in _KINDS.items()}
#: Capitalised words of an item that say nothing of which one it is.
_PLAIN_WORDS = frozenset("used new old cheap cheapest best original genuine men men's mens women "
                         "women's womens kids the a an any all some latest top good".split())


def _kinds(text: str) -> set[str]:
    found = {kind for kind, pattern in _KIND.items() if pattern.search(text or "")}
    # "Smart watch" is a watch, not a phone; "earphones" is not a phone.
    return found - {"phone"} if found & {"audio", "wearable"} and not re.search(
        r"\b(smart ?|cell ?|mobile ?)?phones?\b(?!.*\b(ear|head))", text or "", re.IGNORECASE
    ) else found


def names(item: str) -> list[str]:
    """The brands and models an item names: its capitalised words that are not
    plain words ("Casio", "Samsung", "Suzuki", "Alto")."""
    return [w for w in re.findall(r"\b[A-Z][\w'-]*", item or "")
            if w.lower() not in _PLAIN_WORDS]


def relevant(name: str, item: str) -> bool:
    """Whether a listing is the thing asked for: it names every brand and model
    the item names, as whole words, and is not another kind of thing."""
    for word in names(item):
        if not re.search(rf"\b{re.escape(word)}\b", name or "", re.IGNORECASE):
            return False
    wanted = _kinds(item)
    found = _kinds(name)
    if wanted and found and not (found & wanted):
        return False
    return not is_accessory(name, item)


def wanted_order(goal: str, compare_by: str | None) -> str | None:
    """What the goal asks to choose by: cheapest, dearest, newest, oldest, or None."""
    said = f"{goal or ''} {compare_by or ''}"
    if DEAREST.search(said):
        return "dearest"
    if CHEAPEST.search(said):
        return "cheapest"
    if NEWEST.search(said):
        return "newest"
    if OLDEST.search(said):
        return "oldest"
    # "By price and model year" (the reading of a PakWheels goal, 26-27 Nov):
    # compared by price, the lowest first, which is how a listing site sorts.
    if re.search(r"\b(price|prices|cost|fee)\b", compare_by or "", re.IGNORECASE):
        return "cheapest"
    return None


@dataclass(frozen=True)
class Option:
    name: str
    price: str
    amount: float | None
    year: int | None


@dataclass(frozen=True)
class Choice:
    chosen: Option
    #: Every option compared, the chosen one first, then by the order asked;
    #: those over the goal's limit after those within it.
    options: list[Option]
    order: str
    left_out: int
    #: The goal's own words for its limit ("under Rs 50,000") when nothing
    #: listed is within it: the choice is then the nearest, said as such.
    over: str = ""


def choose(listed: list[tuple[str, str]], goal: str, item: str,
           compare_by: str | None = None) -> Choice | None:
    """The option the goal asks for among (name, price) pairs the page listed,
    or None when the goal asks no order code can work out, or fewer than two
    of the thing asked for can be compared. Listings of another thing are
    left out (`relevant`); a limit the goal sets keeps the ones within it
    first, and when none is within it the cheapest is said to be over it."""
    order = wanted_order(goal, compare_by)
    if order is None:
        return None
    least, most = range_of(goal)
    options: list[Option] = []
    left_out = 0
    seen: set[tuple[str, str]] = set()
    for name, price in listed:
        key = (" ".join(name.split()).lower(), price)
        if key in seen:
            continue
        seen.add(key)
        if not relevant(name, item):
            left_out += 1
            continue
        options.append(Option(name=name, price=price, amount=amount(price), year=year_of(name)))
    if order in ("cheapest", "dearest"):
        usable = [o for o in options if o.amount is not None and o.amount > 0]
        usable.sort(key=lambda o: o.amount, reverse=order == "dearest")
    else:
        usable = [o for o in options if o.year is not None]
        usable.sort(key=lambda o: (o.year, -(o.amount or 0)), reverse=order == "newest")
    if len(usable) < 2:
        return None
    if most is None and least is None:
        return Choice(chosen=usable[0], options=usable, order=order, left_out=left_out)
    within = [o for o in usable if o.amount is None
              or ((most is None or o.amount <= most) and (least is None or o.amount >= least))]
    beyond = [o for o in usable if o not in within]
    if within:
        return Choice(chosen=within[0], options=within + beyond, order=order,
                      left_out=left_out)
    limit = _RANGE.search(goal or "") or _LIMIT.search(goal or "") or _FLOOR.search(goal or "")
    # The nearest to the range, from whichever side it was missed.
    edge = most if most is not None else least
    nearest = sorted(beyond, key=lambda o: abs((o.amount or 0) - (edge or 0)))
    return Choice(chosen=nearest[0], options=nearest, order="cheapest", left_out=left_out,
                  over=" ".join(limit.group(0).split()) if limit else "within your limit")


#: The longest sentence a comparison is said in.
SAID_MOST = 300

_SAID = {"cheapest": "The cheapest", "dearest": "The most expensive",
         "newest": "The newest", "oldest": "The oldest"}


def sentence(choice: Choice) -> str:
    """One plain sentence, every name and amount as the page wrote it."""
    first = choice.chosen
    others = choice.options[1:3]
    if choice.over:
        said = (f"Nothing listed is {choice.over}; the closest I found is {first.name}, "
                f"at {first.price}")
    else:
        said = f"{_SAID[choice.order]} I found is {first.name}, at {first.price}"
    # Short enough to be said (a sentence past about 300 characters is not shown,
    # `answer_sentence`): fewer options named when the page's names are long
    # (mega.pk, 2026-11-27: three phone names of 50 characters each).
    for named in (others, others[:1], []):
        line = said
        if named:
            line += ", compared with " + " and ".join(f"{o.name} at {o.price}" for o in named)
        line += "; nothing was ordered."
        if len(line) <= SAID_MOST or not named:
            return line
    return said + "; nothing was ordered."


#: "… by Paulo Coelho": the author a goal names after a title (2026-11-28).
_BY_AUTHOR = re.compile(
    r"\bby\s+([a-z][\w.'-]*(?:\s+[a-z][\w.'-]*){0,3}?)(?=\s+(?:and|on|from|with|for|in|at|"
    r"pay|paying)\b|\s*[,.;!?]|\s*$)", re.IGNORECASE)
_NOT_AN_AUTHOR = {"card", "cash", "delivery", "bank", "transfer", "post", "courier", "air",
                  "train", "bus", "road", "hand", "phone", "email", "jazzcash", "easypaisa",
                  "credit", "debit", "visa", "mastercard", "cod", "myself", "me", "tomorrow"}


def without_author(typed: str, goal: str) -> str:
    """A search for a book by its title: the author the goal names after
    "by" left out of what is typed, when two or more words remain (2026-11-28,
    live Readings: "The Alchemist Paulo Coelho" found nothing; "The Alchemist"
    is how its search finds the book). Not a way to pay or travel ("by card")."""
    found = _BY_AUTHOR.search(goal or "")
    if not found:
        return typed
    author = {word.lower().strip(".'") for word in found.group(1).split()}
    if author & _NOT_AN_AUTHOR:
        return typed
    kept = [word for word in (typed or "").split()
            if word.lower().strip(".,'") not in author | {"by"}]
    return " ".join(kept) if len(kept) >= 2 and len(kept) < len((typed or "").split()) else typed
