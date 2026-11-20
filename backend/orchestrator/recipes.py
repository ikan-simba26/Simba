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
"""

from __future__ import annotations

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


@dataclass(frozen=True)
class RecipeStep:
    kind: str
    role: str
    label: str
    #: Only a value the goal itself says, or a search's words.
    value: str | None = None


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

    def find(self, goal: str, url: str) -> list[RecipeStep]:
        rows = self._load().get(f"{site_of(url)}|{goal_key(goal)}") or []
        steps: list[RecipeStep] = []
        for row in rows[:MOST_STEPS]:
            if isinstance(row, dict) and row.get("kind") in KINDS and row.get("label"):
                steps.append(RecipeStep(kind=row["kind"], role=str(row.get("role") or ""),
                                        label=str(row["label"]),
                                        value=row.get("value") if isinstance(row.get("value"),
                                                                             str) else None))
        return steps

    def save(self, goal: str, url: str, steps: list[RecipeStep]) -> bool:
        """Keep, replacing any recipe for the same goal on the same website.
        False where this machine cannot encrypt, or there is nothing to keep."""
        steps = [s for s in steps if s.kind in KINDS][:MOST_STEPS]
        if not steps or not goal_key(goal):
            return False
        recipes = self._load()
        key = f"{site_of(url)}|{goal_key(goal)}"
        recipes.pop(key, None)
        recipes[key] = [asdict(s) for s in steps]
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
