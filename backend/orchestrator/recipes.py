"""Recipes: what the AI planner did on a task that worked, done again with no
model call where the page is the same (2026-11-18, "learn from success").

A run of the AI planner that ends with its answer, and with any change behind
its final screen, is kept as a recipe: the moves the model chose, in order, by
perception's role and label — never an element id, never a selector (CLAUDE.md).
The next time the same goal is asked on the same website, each of those moves
is taken from the recipe instead of from the model, **inside the AI planner**
(`llm_loop.OpenGoalPlanner`), so everything else that planner and the loop do
is unchanged: "Which one?" cards, the person's own details, the questions, the
final screen before any change, the help-me step, and what is kept private.
The moment a move from the recipe is not on the page, or did not work, the
model takes over for the rest of the run; a run that then succeeds replaces
the recipe, so it corrects itself.

What a recipe keeps is only what the model chose:

  * the kind of move (click, type, select, ask) and the element's role and label;
  * a typed value only when it is words of the goal itself or a search box's —
    never a password, never the person's details (those are asked or typed from
    their kept details again, as on the first run);
  * no answer: the answer is read again from the page by the model, every time.

Encrypted with this Windows account's own key, like the routines and tiles
(`data/recipes.json`, never committed).

**Provenance (2026-11-24, R7).** A run priced "The Alchemist (Translation)"
for "The Alchemist", and its recipe made the next run do the same. A recipe
now keeps where it started (the page's path), the item it opened (`entity`),
and the day it was kept, under a format version; one kept before that is not
replayed. A press on a variant of the goal's item (`entity_mismatch`) is never
kept in a recipe, and never taken from one: the model decides, and its pick
is checked as its own.
"""

from __future__ import annotations

import datetime
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from backend.orchestrator.vault import REPO, VaultUnavailable, decrypt, encrypt

DEFAULT_PATH = REPO / "data" / "recipes.json"
#: The most moves a recipe keeps, and the most recipes kept.
MOST_STEPS = 30
MOST_RECIPES = 60
KINDS = ("click", "type", "select", "ask")
#: The format a recipe is kept in. One without it is not replayed (2026-11-24).
VERSION = 2

#: Words of a goal that are not its item: what to do with it, and small words.
_NOT_ITEM = frozenset({
    "find", "price", "cost", "order", "book", "books", "buy", "purchase", "the", "for", "with",
    "please", "what", "when", "where", "which", "how", "much", "does", "from", "that", "this",
    "tell", "show", "check", "look", "lookup", "about", "deliver", "delivery", "cash", "copy",
    "copies", "into", "cart", "me", "my", "get", "website", "site", "online", "search"})
#: Words that make a listing another edition or form of the same item.
_VARIANT = re.compile(
    r"\b(translation|translated|edition|ed\.|abridged|unabridged|revised|hardcover|hardback|"
    r"paperback|vol\.?|volume|part|box ?set|deluxe|special|illustrated|summary|workbook|"
    r"study guide|graphic novel|collector'?s|anniversary|urdu|english|large print)\b",
    re.IGNORECASE)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _item_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", (text or "").lower()) if w not in _NOT_ITEM}


def entity_mismatch(label: str, goal: str) -> bool:
    """Whether a press's words name a *variant* of the goal's item: they share
    its words, are not named in the goal as they stand, and either hold every
    word of the goal's item and more, or add an edition, a translation, a
    form, or words in brackets the goal does not say. "The Alchemist
    (Translation)" for "the book The Alchemist" is; "The Alchemist" is not;
    "Bachelor's Programs" for an admissions deadline is a menu, not one."""
    label_plain, goal_plain = _plain(label), _plain(goal)
    if not label_plain or f" {label_plain} " in f" {goal_plain} ":
        return False
    goal_words, label_words = _item_words(goal), _item_words(label)
    shared = goal_words & label_words
    if not shared:
        return False
    if goal_words and goal_words <= label_words:
        return True
    added = [m.group(0) for m in _VARIANT.finditer(label or "")
             if m.group(0).lower() not in (goal or "").lower()]
    bracketed = [inner for inner in re.findall(r"[(\[]([^)\]]+)[)\]]", label or "")
                 if _plain(inner) and f" {_plain(inner)} " not in f" {goal_plain} "]
    return bool(added or bracketed)


@dataclass(frozen=True)
class Recipe:
    """A kept recipe with its provenance: where it started (a path), the item
    it opened, and the day it was kept."""

    steps: list["RecipeStep"]
    start: str | None = None
    entity: str | None = None
    saved: str | None = None


@dataclass(frozen=True)
class RecipeStep:
    kind: str
    role: str
    label: str
    #: Only a value the goal itself says, or a search's words.
    value: str | None = None


def start_of(url: str) -> str:
    """The path a recipe started from: the precondition for replaying it."""
    return urlsplit(url or "").path or "/"


def site_of(url: str) -> str:
    parts = urlsplit(url or "")
    host = parts.netloc.lower()
    return host[4:] if host.startswith("www.") else host


def goal_key(goal: str) -> str:
    """The same goal, however it was capitalised or punctuated."""
    return " ".join(re.findall(r"[a-z0-9]+", (goal or "").lower()))


class RecipeStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or os.environ.get("SIMBA_RECIPES") or DEFAULT_PATH)

    def _load(self) -> dict[str, list[dict]]:
        try:
            sealed = json.loads(self.path.read_text(encoding="utf-8")).get("recipes")
            opened = json.loads(decrypt(bytes.fromhex(sealed)))
        except (OSError, ValueError, TypeError, AttributeError, VaultUnavailable):
            return {}
        return opened if isinstance(opened, dict) else {}

    def recipe(self, goal: str, url: str) -> Recipe | None:
        """This goal's recipe on this website, with its provenance, or None.
        A recipe in the old format (a bare list of moves, before 2026-11-24)
        is not one: it carries nothing to check a replay against."""
        row = self._load().get(f"{site_of(url)}|{goal_key(goal)}")
        if not isinstance(row, dict) or row.get("v") != VERSION:
            return None
        steps: list[RecipeStep] = []
        for item in (row.get("steps") or [])[:MOST_STEPS]:
            if isinstance(item, dict) and item.get("kind") in KINDS and item.get("label"):
                steps.append(RecipeStep(kind=item["kind"], role=str(item.get("role") or ""),
                                        label=str(item["label"]),
                                        value=item.get("value") if isinstance(item.get("value"),
                                                                              str) else None))
        if not steps:
            return None
        return Recipe(steps=steps, start=row.get("start"), entity=row.get("entity"),
                      saved=row.get("saved"))

    def find(self, goal: str, url: str) -> list[RecipeStep]:
        """The moves to replay here, or none: only a recipe kept with its
        provenance, started from the same page as this run."""
        kept = self.recipe(goal, url)
        if kept is None or (kept.start is not None and kept.start != start_of(url)):
            return []
        return kept.steps

    def save(self, goal: str, url: str, steps: list[RecipeStep],
             entity: str | None = None) -> bool:
        """Keep, replacing any recipe for the same goal on the same website,
        with its provenance: the page it started from, the item it opened, the
        day. False where this machine cannot encrypt, or there is nothing to
        keep."""
        steps = [s for s in steps if s.kind in KINDS][:MOST_STEPS]
        if not steps or not goal_key(goal):
            return False
        recipes = self._load()
        key = f"{site_of(url)}|{goal_key(goal)}"
        recipes.pop(key, None)
        recipes[key] = {"v": VERSION, "steps": [asdict(s) for s in steps],
                        "start": start_of(url), "entity": entity,
                        "saved": datetime.date.today().isoformat()}
        while len(recipes) > MOST_RECIPES:
            recipes.pop(next(iter(recipes)))
        try:
            sealed = encrypt(json.dumps(recipes).encode()).hex()
        except VaultUnavailable:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "about": "Recipes: what worked before, by role and label. Encrypted with this "
                     "Windows account's own key (DPAPI). Never commit.",
            "recipes": sealed}, indent=2), encoding="utf-8")
        return True

    def forget(self, goal: str, url: str) -> bool:
        """Drop this goal's recipe on this website (2026-11-20: a recipe whose
        moves no longer work was replayed by every run, and every run began by
        failing). Whether there was one."""
        recipes = self._load()
        if recipes.pop(f"{site_of(url)}|{goal_key(goal)}", None) is None:
            return False
        try:
            sealed = encrypt(json.dumps(recipes).encode()).hex()
        except VaultUnavailable:
            return False
        self.path.write_text(json.dumps({
            "about": "Recipes: what worked before, by role and label. Encrypted with this "
                     "Windows account's own key (DPAPI). Never commit.",
            "recipes": sealed}, indent=2), encoding="utf-8")
        return True

    def count(self) -> int:
        return len(self._load())

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)
