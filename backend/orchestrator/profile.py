"""The details a form asks for, kept on this computer (2026-11-17).

A name, a CNIC, a phone number, an email, an address, a city: the boxes nearly
every booking and order form puts in front of a person. SIMBA asks for each
once, in its own screen with big boxes, offers to keep it, and the next time
types it itself. **They never go to the AI model**: the planner is told only
that a box wants "your phone number", never the number, and the loop redacts
any value it has typed from every prompt it sends (`llm_loop.keep_private`).

Kept encrypted with Windows' own key for this user (the same DPAPI as
`vault.py`), in `data/profile.json`, never committed. Another machine or
another Windows account cannot read it. `SIMBA_PROFILE` points elsewhere, which
the tests use.
"""

from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path

from backend.orchestrator.vault import REPO, VaultUnavailable, decrypt, encrypt

DEFAULT_PATH = REPO / "data" / "profile.json"

#: What a box is for, by what the page and the model call it. Tried in order.
KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("cnic", re.compile(r"\b(cnic|nic|national\s*id|identity\s*(card)?\s*(no|number)?|id\s*card)\b", re.I)),
    ("email", re.compile(r"e-?mail", re.I)),
    ("phone", re.compile(r"\b(phone|mobile|cell|contact\s*(no|number)|whatsapp|tel)\b", re.I)),
    ("dob", re.compile(r"(birth|\bdob\b)", re.I)),
    ("city", re.compile(r"\b(city|town)\b", re.I)),
    ("address", re.compile(r"\b(address|street)\b", re.I)),
    ("name", re.compile(r"\b(full\s*name|first\s*name|last\s*name|surname|passenger\s*name|"
                        r"your\s*name|name)\b", re.I)),
)

#: Said to the person, for the box that asks.
WORDS = {"name": "your name", "email": "your email", "phone": "your phone number",
         "cnic": "your CNIC number", "address": "your address", "city": "your city",
         "dob": "your date of birth"}


def kind_of(label: str, name: str | None = None, input_type: str | None = None) -> str | None:
    """Which kept detail a box wants, or None. A user name or a password is a
    sign-in, not a detail kept here."""
    said = " ".join(filter(None, [label, name]))
    if re.search(r"\b(user\s*name|username|login|password|passcode|pin|card|cvv|otp|code)\b",
                 said, re.I):
        return None
    if input_type == "email":
        return "email"
    if input_type == "tel":
        return "phone"
    for kind, pattern in KINDS:
        if pattern.search(said):
            return kind
    return None


#: A box for one part of a name (2026-11-28, live Readings: "First Name" and
#: "Last Name" each got the whole name).
FIRST_NAME = re.compile(r"\b(first|given|fore)\s*name\b", re.I)
LAST_NAME = re.compile(r"\b(last|family|sur)\s*name\b|\bsurname\b", re.I)


def name_part(label: str, name: str | None, full: str) -> tuple[str, str]:
    """The part of the kept full name a box wants, and how it is said: the
    first words for a first name, the last word for a last name, else all."""
    said = " ".join(filter(None, [label, name]))
    words = full.split()
    if len(words) >= 2 and FIRST_NAME.search(said):
        return " ".join(words[:-1]), "your first name"
    if len(words) >= 2 and LAST_NAME.search(said):
        return words[-1], "your last name"
    return full, WORDS["name"]


#: At most this many of one detail are kept: several addresses, several
#: phones, several emails — never an unbounded list.
MOST_PER_DETAIL = 5
#: The kinds that make up where an order goes: when the person sends it to a
#: new address, these are typed for that order only (2026-11-18).
RECIPIENT_KINDS = ("name", "phone", "address", "city")


def short_form(value: str, most: int = 34) -> str:
    """A kept value as a button says it: short, whole words."""
    value = " ".join(value.split())
    if len(value) <= most:
        return value
    cut = value[:most].rsplit(" ", 1)[0].rstrip(",;")
    return f"{cut}…"


class ProfileVault:
    """The person's own details, sealed with this Windows account's own key
    (2026-11-17). SIMBA is personal to one person (Raham, 2026-11-18): there
    are no other people kept here. Since 2026-11-18 a detail may hold several
    values — a home and an office address, two phones — each with an optional
    name ("Home"), and the person chooses between them; SIMBA never does.

    Kept as {kind: [{"label", "value"}]}. A file from before (one value each)
    is read as it was, and written in the new shape the next time something
    is kept."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or os.environ.get("SIMBA_PROFILE") or DEFAULT_PATH)

    @property
    def available(self) -> bool:
        try:
            return decrypt(encrypt(b"check")) == b"check"
        except VaultUnavailable:
            return False

    def _load(self) -> dict[str, list[dict[str, str]]]:
        try:
            sealed = json.loads(self.path.read_text(encoding="utf-8")).get("profile")
            opened = json.loads(decrypt(base64.b64decode(sealed)))
        except (OSError, ValueError, TypeError, VaultUnavailable):
            return {}
        if not isinstance(opened, dict):
            return {}
        if opened.get("version") != 2:   # before 2026-11-18: one value each
            return {k: [{"label": "", "value": v}] for k, v in opened.items()
                    if isinstance(v, str) and v}
        clean: dict[str, list[dict[str, str]]] = {}
        for kind, entries in (opened.get("details") or {}).items():
            if isinstance(entries, list):
                clean[str(kind)] = [{"label": str(e.get("label") or ""),
                                     "value": str(e["value"])}
                                    for e in entries if isinstance(e, dict) and e.get("value")]
        return clean

    def _save(self, details: dict[str, list[dict[str, str]]]) -> None:
        sealed = encrypt(json.dumps({"version": 2, "details": details}).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "about": "The person's details, encrypted with this Windows account's own "
                     "key (DPAPI). Not readable on another machine. Never commit.",
            "profile": base64.b64encode(sealed).decode(),
        }, indent=2), encoding="utf-8")

    def options(self, kind: str) -> list[tuple[str, str]]:
        """Every value kept of one detail, as (name for the button, value),
        oldest first. A value with no name of its own is named by itself."""
        return [(e["label"] or short_form(e["value"]), e["value"])
                for e in self._load().get(kind, [])]

    def all(self) -> dict[str, str]:
        """The details with exactly one value: what can be typed without asking."""
        return {k: v[0]["value"] for k, v in self._load().items() if len(v) == 1}

    def get(self, kind: str) -> str | None:
        """The one value kept, or None when there is none — or several, which
        are the person's to choose between, never SIMBA's."""
        values = self._load().get(kind, [])
        return values[0]["value"] if len(values) == 1 else None

    def put(self, kind: str, value: str, label: str = "") -> None:
        """Kept beside any other value of the same detail: a second address is
        a second address, not a replacement. Raises `VaultUnavailable` where
        this machine cannot encrypt."""
        value = " ".join((value or "").split())
        if not value:
            return
        details = self._load()
        entries = details.setdefault(kind, [])
        if any(e["value"].lower() == value.lower() for e in entries):
            return
        entries.append({"label": " ".join((label or "").split())[:30], "value": value})
        del entries[:-MOST_PER_DETAIL]
        self._save(details)

    def forget(self) -> bool:
        try:
            self.path.unlink()
            return True
        except FileNotFoundError:
            return False
