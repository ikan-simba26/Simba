"""What a typed goal asks for, read once by the configured model (2026-11-26).

Until this module, three keyword classifiers each decided what a goal was:
`router.by_keywords` (which built-in flow), `contract.intent_of` (shopping,
travel or a look-up) and `safety.DOING_GOAL` (whether it does something).
None of them read negation: "which paperback is cheapest. Don't order
anything" matched "order", so a comparison was run as a purchase and stopped
at the first list of editions (DECISIONS.md, *One reading of the goal*).

Now one call to the configured model reads the whole request and returns a
`TaskSpec`, validated here. The router, the planner and the task's contract
read the same spec, and the read-back the person agrees to is its `outcome`.
It is asked once per goal and reused for the whole run.

What the spec may and may not do:

* It shapes **behaviour**: whether the planner compares or opens one result,
  whether a sign-in is handed over, what it reports, when it is done.
* It can only **tighten** safety. A press that books, orders, registers,
  submits or pays still gets its final screen from what the press and the
  page are (`safety.needs_final_screen`, `loop.carry_out`), whatever the spec
  says; the gate is asked with the stricter of the spec and the keywords
  (`doing_for_gate`). And a goal that forbids a change (`forbidden`) stops
  before any such press instead of offering it (`forbids_press`).
* It never authorises anything by itself.

With no spec — a written plan on a replica, a tile, a test — everything reads
the goal by keywords as before. On a live website there is always a spec: if
the model cannot read the goal, the person is told why and offered the AI
setup (`app.py`), never a keyword guess.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError, field_validator

log = logging.getLogger("simba.task_spec")

Mode = Literal["lookup", "research", "compare", "navigate", "fill_form", "edit_cart",
               "transact", "greeting", "unclear"]
#: The modes that change something on a website when the person allows it.
DOING_MODES = ("fill_form", "edit_cart", "transact")
#: The modes that only read.
READING_MODES = ("lookup", "research", "compare", "navigate")
Forbidden = Literal["order", "book", "pay", "register", "submit", "add_to_cart", "sign_in",
                    "account_change"]
BUILTIN = ("none", "registration", "billing", "railways")

#: Seconds the model gets to read a goal. A planner model thinks; a person
#: waits for this once per task, never per move.
INTERPRET_TIMEOUT_S = 30.0


class Constraint(BaseModel):
    name: str
    value: str


class TaskSpec(BaseModel):
    """The validated reading of one goal."""

    mode: Mode
    #: One sentence, to the person, saying what SIMBA will do: the read-back.
    outcome: str
    domain: Literal["shopping", "travel", "other"]
    #: A built-in task the goal is, for a goal typed with no website.
    builtin: Literal["none", "registration", "billing", "railways"]
    #: The person asked SIMBA to make a change (order, book, register, submit,
    #: add to a cart, fill in and send a form). Never inferred from a page.
    changes_allowed: bool
    #: What the person said not to do, in the goal's own words read as these.
    forbidden: list[Forbidden]
    #: The thing to look for, as words for a website's search box. None if none.
    item: str | None
    #: What the goal fixes: a format, a budget, a city, a class, a date.
    constraints: list[Constraint]
    #: What to report about each thing found: price, edition, location...
    report: list[str]
    #: How to choose between several, when the goal asks for a choice or a
    #: comparison ("lowest price", "newest"). None if it does not.
    compare_by: str | None
    #: Choices the goal leaves to the person (which train, which size).
    decisions: list[str]
    #: What the page shows when the task is done, in a short phrase.
    done_when: str
    #: Whether the goal needs a website and names none it can be done on.
    needs_website: bool
    #: One short question for the person, only when `mode` is "unclear".
    question: str | None

    @field_validator("outcome", "done_when")
    @classmethod
    def _one_line(cls, value: str) -> str:
        return " ".join((value or "").split())[:300]

    @field_validator("forbidden")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))

    # --- what the rest of SIMBA asks of it ------------------------------------

    @property
    def doing(self) -> bool:
        """Whether this task makes a change the person asked for. A reading
        mode never does, whatever else the model answered; a forbidden change
        never does."""
        if self.mode not in DOING_MODES or not self.changes_allowed:
            return False
        if self.mode == "transact" and {"order", "book", "register", "submit"} <= set(self.forbidden):
            return False
        return True

    @property
    def compares(self) -> bool:
        """Whether several results are gathered and compared, not one opened."""
        return self.mode in ("compare", "research") or (
            self.mode == "lookup" and self.compare_by is not None)

    @property
    def forbids_changes(self) -> bool:
        """Whether the person said not to change anything that commits."""
        return bool(set(self.forbidden) & {"order", "book", "pay", "register", "submit"})

    def intent_kind(self) -> str:
        """`contract.Intent.kind` for this task: a reading task is a look-up,
        whatever its words; one that changes something is shopping or travel
        by its domain."""
        if not self.doing:
            return "lookup"
        return {"travel": "travel", "shopping": "shopping"}.get(self.domain, "lookup")

    def for_planner(self) -> str:
        """The task as the planner's prompt states it, every move."""
        lines = [f"Task: {self.mode.replace('_', ' ')} — {self.outcome}"]
        if self.item:
            lines.append(f"Looking for: {self.item}")
        for c in self.constraints:
            lines.append(f"Must hold: {c.name}: {c.value}")
        if self.report:
            lines.append("Report: " + ", ".join(self.report))
        if self.compare_by:
            lines.append(f"Choose by: {self.compare_by}")
        if self.forbidden:
            lines.append("The person said NOT to: " + ", ".join(
                f.replace("_", " ") for f in self.forbidden))
        if not self.doing:
            lines.append("This task only reads. Never order, book, register, submit, pay or "
                         "add to a cart.")
        if self.decisions:
            lines.append("Left to the person: " + ", ".join(self.decisions))
        lines.append(f"Done when: {self.done_when}")
        return "\n".join(lines)


#: Press words for each thing a goal may forbid.
_FORBIDDEN_WORDS = {
    "order": r"order|buy|purchase|checkout|check out",
    "book": r"book|reserve|confirm booking",
    "pay": r"pay|payment",
    "register": r"register|enrol|enroll|sign up",
    "submit": r"submit|send|apply|confirm",
    "add_to_cart": r"add to (cart|basket|bag)|add\b",
    "sign_in": r"sign ?in|log ?in",
    "account_change": r"save|update|delete|remove|change",
}


def forbids_press(spec: "TaskSpec | None", label: str) -> str | None:
    """The forbidden thing a press needing a final screen would do, if the
    person said not to do it; None otherwise. Only ever asked of a press the
    gate already holds for a final screen, so it can only stop, never allow.
    A reading task forbids every such press: it was never asked to change."""
    if spec is None:
        return None
    words = " ".join((label or "").lower().split())
    for thing in spec.forbidden:
        if re.search(rf"\b({_FORBIDDEN_WORDS[thing]})", words):
            return thing
    # A task that only reads makes no change at all; one the person asked to
    # do is stopped only by what they forbade ("book it, but don't pay").
    if not spec.doing:
        return "change"
    return None


def doing_for_gate(spec: "TaskSpec | None", goal: str) -> bool:
    """`doing` for the final-screen gate: the stricter of the spec and the
    goal's keywords, so a model's reading can only add a gate, never take one
    away (`safety.unknown_effect`)."""
    from backend.orchestrator import safety

    keywords = bool(safety.DOING_GOAL.search(goal or ""))
    return keywords or (spec is not None and spec.doing)


def doing(spec: "TaskSpec | None", goal: str) -> bool:
    """`doing` for behaviour (comparing, handing over a sign-in): the spec's
    when there is one, the goal's keywords when not (a written plan, a test)."""
    if spec is not None:
        return spec.doing
    from backend.orchestrator import safety

    return bool(safety.DOING_GOAL.search(goal or ""))


# --- asking the model ------------------------------------------------------------

#: The JSON schema a provider pins the reading to (strict: every field required).
SPEC_SCHEMA = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": list(Mode.__args__)},
        "outcome": {"type": "string"},
        "domain": {"type": "string", "enum": ["shopping", "travel", "other"]},
        "builtin": {"type": "string", "enum": list(BUILTIN)},
        "changes_allowed": {"type": "boolean"},
        "forbidden": {"type": "array", "items": {"type": "string",
                                                 "enum": list(Forbidden.__args__)}},
        "item": {"type": ["string", "null"]},
        "constraints": {"type": "array", "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "value": {"type": "string"}},
            "required": ["name", "value"], "additionalProperties": False}},
        "report": {"type": "array", "items": {"type": "string"}},
        "compare_by": {"type": ["string", "null"]},
        "decisions": {"type": "array", "items": {"type": "string"}},
        "done_when": {"type": "string"},
        "needs_website": {"type": "boolean"},
        "question": {"type": ["string", "null"]},
    },
    "required": ["mode", "outcome", "domain", "builtin", "changes_allowed", "forbidden", "item",
                 "constraints", "report", "compare_by", "decisions", "done_when",
                 "needs_website", "question"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """\
You read one request typed by a person who finds cluttered websites hard, and \
say exactly what they want an assistant to do on a website. Read the whole \
request. Answer only with the JSON asked for.

mode:
- lookup: find one fact (a price, a fee, a deadline, a timing).
- research: gather information about several things.
- compare: gather several options and compare them ("which is cheapest", \
"compare", "show me the editions", "the options under 5 lakh").
- navigate: just open or show a page or a process ("show me how to apply").
- fill_form: fill in a form, and send it only if they ask.
- edit_cart: put something in a cart or change the cart, without buying.
- transact: order, buy, book, register, apply, pay or submit.
- greeting: small talk only.
- unclear: you cannot tell what they want; then ask one short question.

Negation and limits matter more than anything else. "Don't order", "just \
compare", "without buying", "only show me", "don't submit", "find prices" \
are never transact. A request that asks which option is cheapest or best is \
compare, even if it names a product. A request to buy or book is transact \
even if it also asks for a price first.

changes_allowed: true only when the person asks for a change (order, book, \
register, submit, add to cart, fill in and send). forbidden: only what the \
request itself says not to do, by "don't", "without", "never", "just" or \
"only"; with "don't order anything" list order, pay and add_to_cart; with no \
such words, an empty list (a request that only reads never changes anything \
anyway). \
item: the words to search the website for, or null. constraints: what the \
request fixes (format, budget, city, class, date, quantity), each as name and \
value in the request's own words. report: what to tell them about each thing \
found. compare_by: how to choose between several, or null. decisions: what \
the request leaves for the person to choose. done_when: what the page shows \
when it is done, a short phrase. builtin: "railways" for trains between two \
cities in Pakistan, "billing" for an electricity bill by reference number, \
"registration" for a university course registration, otherwise "none". \
needs_website: true when it must be done on a website and the request gives \
none that fits it. outcome: one plain sentence to the person, starting with a \
verb, saying what will be done and what will not, like: Find every edition \
of The Alchemist, compare the paperback prices, and order nothing. \
question: null unless mode is unclear.
"""


@dataclass(frozen=True)
class Reading:
    """A goal read: the spec, or why there is none (`error`, said to the person)."""

    spec: TaskSpec | None
    error: str | None = None


def _user_prompt(goal: str, site: str | None) -> str:
    where = f"\nWebsite chosen: {site}" if site else "\nWebsite chosen: none"
    return f"Request: {goal}{where}"


async def interpret(provider, goal: str, site: str | None = None,
                    timeout: float = INTERPRET_TIMEOUT_S) -> Reading:
    """One reading of `goal` by `provider`, with the person's details taken
    out first (CLAUDE.md: a model never sees them). Never raises: a provider
    that fails or answers out of shape gives a `Reading` with its `error`."""
    from backend.orchestrator.privacy import kept_details, redact_goal

    asked = redact_goal((goal or "").strip(), kept_details())
    try:
        raw = await asyncio.wait_for(provider.interpret(SYSTEM_PROMPT, _user_prompt(asked, site)),
                                     timeout)
        spec = TaskSpec.model_validate(raw if isinstance(raw, dict) else raw.model_dump())
    except asyncio.TimeoutError:
        log.info("task spec: no reading in %.0fs", timeout)
        return Reading(None, "slow")
    except ValidationError as error:
        log.info("task spec: reading out of shape (%d errors)", len(error.errors()))
        return Reading(None, "shape")
    except Exception as error:  # noqa: BLE001 - the provider's own failure, kept apart
        text = str(error)
        log.info("task spec: provider failed: %s", type(error.__cause__ or error).__name__)
        return Reading(None, error_kind(text))
    if spec.mode == "unclear" and not (spec.question or "").strip():
        spec = spec.model_copy(update={"question": "What would you like me to do there?"})
    log.info("task spec: mode=%s doing=%s forbidden=%s compares=%s builtin=%s",
             spec.mode, spec.doing, ",".join(spec.forbidden) or "-", spec.compares, spec.builtin)
    return Reading(spec)


def error_kind(text: str) -> str:
    """A provider's failure as a kind the person is told in words: `key` (the
    key or its credit), `model` (a model the service does not offer) or
    `slow`. Never the provider's own text, which can carry an account id."""
    from backend.orchestrator.llm_loop import KEY_REFUSED, MODEL_REFUSED

    if MODEL_REFUSED.search(text or ""):
        return "model"
    # A quota used up (HTTP 429 "insufficient_quota") is the account's, like a
    # refused key: not a wait (the regression gate, 2026-11-26).
    if KEY_REFUSED.search(text or "") or re.search(r"insufficient_quota|exceeded your "
                                                   r"current quota", text or "", re.I):
        return "key"
    return "slow"
