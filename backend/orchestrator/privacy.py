"""What a goal may carry to a model (2026-11-24, the reliability sprint,
Mission 4).

The page, the feedback and the history were already redacted of what the
person typed (`llm_loop.LLMPlanner._redacted`). The goal itself was not: it
went to the router, the read-back and every planner prompt as the person typed
it, and into the model transcripts in `logs/`. A goal can hold the person's own
details. `redact_goal` takes out, before any model sees a goal:

* by pattern: a CNIC, a phone number, an email address, a card number (by its
  Luhn check), an IBAN;
* by value: the person's kept details (`profile.ProfileVault`) and anything
  typed in this run, three characters or more, except a detail that is a
  place (a city is what a travel goal names on purpose).

What the task needs to be understood — places, dates, titles, amounts — is
left as it is. This is enforced in code, never by asking a model nicely.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

#: What a detail is replaced with in anything sent to a model.
MARK = "[your details]"

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")
#: A Pakistani CNIC: 5-7-1 digits, dashes optional.
_CNIC = re.compile(r"\b\d{5}-?\d{7}-?\d\b")
#: A phone: +92 or 0, then a mobile or landline number, spaces or dashes inside.
_PHONE = re.compile(r"(?<![\w-])(?:\+?92[\s-]?|0)3\d{2}[\s-]?\d{7}\b|"
                    r"(?<![\w-])\+\d{1,3}[\s-]?\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z]{4}\d{10,24}\b")
#: A run of 13 to 19 digits, spaces or dashes between groups: checked by Luhn.
_CARDISH = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")

#: Kept details that are never taken out of a goal: places the person names.
PLACE_KINDS = frozenset({"city"})


def _luhn(digits: str) -> bool:
    total, double = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if double:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
        double = not double
    return total % 10 == 0


def _cards(text: str, mark=lambda value: MARK) -> str:
    def swap(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return (mark(match.group(0)) if 13 <= len(digits) <= 19 and _luhn(digits)
                else match.group(0))
    return _CARDISH.sub(swap, text)


def kept_details() -> list[str]:
    """The person's kept details that are not places, or none where they
    cannot be read (no DPAPI, no file)."""
    try:
        from backend.orchestrator.profile import ProfileVault
        found = ProfileVault()._load()
    except Exception:  # noqa: BLE001 - nothing kept, or not readable here
        return []
    return [entry.get("value", "") for kind, entries in found.items()
            if kind not in PLACE_KINDS for entry in entries if isinstance(entry, dict)]


def redact_goal(goal: str | None, private: Iterable[str] = ()) -> str:
    """`goal` with the person's details taken out: by pattern, and every
    value of `private` of three characters or more that is not a single
    capitalised word (a place, a title word), longest first."""
    return mask_goal(goal, private, numbered=False)[0]


#: A numbered mark for one of the person's values in a goal (2026-11-25).
NUMBERED = "[your detail {}]"
#: Told to the model with a goal that has marks in it.
MARKS_NOTE = (" (Marks like [your detail 1] are the person's own values, kept private. "
              "To type one, give the mark itself as the value; it is typed for you.)")


def mask_goal(goal: str | None, private: Iterable[str] = (),
              numbered: bool = True) -> tuple[str, dict[str, str]]:
    """`goal` with the person's details taken out, as `redact_goal`, and each
    one's mark with the value it stands for (2026-11-25, the independent
    review: a phone or a reference in the goal was taken out, and the model
    could then not type it). With `numbered`, each value has its own mark,
    "[your detail 1]", which the backend turns back into the value when the
    model types it (`unmask`): the value is typed, never seen by a model."""
    text = goal or ""
    marks: dict[str, str] = {}

    def mark(value: str) -> str:
        if not numbered:
            return MARK
        for key, held in marks.items():
            if held == value:
                return key
        key = NUMBERED.format(len(marks) + 1)
        marks[key] = value
        return key

    def swap(pattern: re.Pattern[str]):
        return lambda t: pattern.sub(lambda m: mark(m.group(0)), t)

    text = swap(_EMAIL)(text)
    text = swap(_IBAN)(text)
    text = _cards(text, mark)
    text = swap(_CNIC)(text)
    text = swap(_PHONE)(text)
    values = {" ".join(str(v or "").split()) for v in private}
    for value in sorted(values, key=len, reverse=True):
        # A value of one word is a place or an ordinary word far more often
        # than it is the person: "Lahore", "Ali". Two words or more, or one
        # with a digit in it, is theirs.
        if len(value) < 3 or (" " not in value and not re.search(r"\d", value)):
            continue
        text = re.sub(re.escape(value).replace(r"\ ", r"\s+"), lambda m: mark(m.group(0)),
                      text, flags=re.IGNORECASE)
    return text, marks


def unmask(value: str | None, marks: dict[str, str]) -> str | None:
    """A value a model gave, with each mark turned back into what it stands
    for. Never sent anywhere: typed by the backend."""
    if not value or not marks:
        return value
    for key, held in marks.items():
        value = value.replace(key, held)
    return value


# --- a page (2026-11-25, evening) -------------------------------------------------------
# Live, Pakistan Railways: signed in, the passenger page showed the account
# holder's name in the site's own spelling, and the page reached the model as
# it was. A page is redacted by value only, never by pattern: a helpline or a
# reference number on a page may be what a look-up is for.

#: A run of words of the person's name: two or more, one after another.
_WORD = r"[A-Za-z]+"


def name_words(names: Iterable[str]) -> frozenset[str]:
    """The words of the person's names, three letters or more, in lower case."""
    return frozenset(word.lower() for name in names for word in re.findall(_WORD, name or "")
                     if len(word) >= 3)


def kept_name_words() -> frozenset[str]:
    """The words of the person's kept name, or none where it cannot be read."""
    try:
        from backend.orchestrator.profile import ProfileVault
        found = ProfileVault()._load()
    except Exception:  # noqa: BLE001 - nothing kept, or not readable here
        return frozenset()
    return name_words(entry.get("value", "") for entry in found.get("name", [])
                      if isinstance(entry, dict))


def redact_page(text: str | None, kept: Iterable[str] = (),
                name_words: Iterable[str] = ()) -> str:
    """`text` with the person's kept values taken out (as in a goal, by value:
    two words or more, or one with a digit), and any run of two or more words
    of their name, however the page spells or capitalises it."""
    text = text or ""
    values = {" ".join(str(v or "").split()) for v in kept}
    for value in sorted(values, key=len, reverse=True):
        if len(value) < 3 or (" " not in value and not re.search(r"\d", value)):
            continue
        text = re.sub(re.escape(value).replace(r"\ ", r"\s+"), MARK, text, flags=re.IGNORECASE)
    words = sorted({w.lower() for w in name_words}, key=len, reverse=True)
    if words:
        one = r"(?:" + "|".join(re.escape(w) for w in words) + r")"
        text = re.sub(rf"\b{one}(?:[ \t]+{one})+\b", MARK, text, flags=re.IGNORECASE)
    return text
