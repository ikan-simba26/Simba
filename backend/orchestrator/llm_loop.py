"""The LLM planner.

This module decides *which* action comes next and nothing else. Presenting,
acting, verifying, retrying and giving up all live in `loop.py` and are the
same code the hardcoded planner runs, so an A/B between the two compares
planning and only planning.

The model never sees a selector — it answers with an integer element id from
the list it was shown — and it never sees a credential: the page it is given
carries labels, never values, and vault values are substituted at execution
time by `loop.resolve_value`.

Its schema has no "done" verb, by design, so completion is decided by the
task's success condition rather than by the model claiming to be finished.
"""

import asyncio
import datetime
import logging
import re
from collections import Counter
from urllib.parse import urlencode, urljoin, urlsplit
from dataclasses import dataclass, replace

from backend.orchestrator import cards as cardlib
from backend.orchestrator import profile as profilelib
from backend.orchestrator import recipes as recipelib
from backend.orchestrator.llm import PICTURE, Action, LLMError, Provider, picture_wanted
from backend.orchestrator.browser import picture_for_model
from backend.orchestrator.loop import (CHANGE_WORDS, Move, Task, already_chosen,
                                       flashed_messages, is_stepping, resolve, site_messages,
                                       watch_messages)
from backend.orchestrator import (compare, contract, privacy, safety, table_answer, task_spec,
                                  voice)
from backend.orchestrator import rail_checkout
from backend.orchestrator.helpme import SIGN_IN_PRESS
from backend.orchestrator.plan import About, Expectation, Operation, Target
from backend.perception.content import Content
# The page's text with spaces evened out exactly as `Content.shows` reads it,
# so a name and a value are found beside each other the same way (2026-11-22).
from backend.perception.content import _tight
from backend.perception.serializer import VIEWPORT, Element
from shared.schema import Detail, Finding, StepAction, StepField

log = logging.getLogger("simba.llm")

SYSTEM_PROMPT = """You operate a web page on behalf of someone who finds \
cluttered interfaces overwhelming.

You are given a goal and a numbered list of the page's interactive elements. \
Choose the single next action that makes progress toward the goal.

Rules:
- Answer with an element_id taken from the list. Never write a CSS selector, \
an XPath, or element text as the id.
- One action at a time. Do not plan ahead in the answer.
- Use "type" for text fields, "click" for buttons and links, "select" for \
dropdowns.
- For a password or username field, set value to null. Those are filled from \
the user's vault, not by you.
- If any element is marked [overlay], something is covering the page. Dismiss \
it first, using one of the [overlay] elements, before anything else. What it \
covers is not listed until it is gone.
- When the goal needs the user signed in, fill the sign-in fields on this page \
rather than navigating. Prefer form fields and buttons over navigation links.
- Keep reasoning to one short sentence, phrased for the person you are helping.
"""

REGISTRATION_TASK = Task(
    goal="Register for the course CS-401.",
    estimated_steps=4,
    success=Expectation(url_contains="/register", title_contains="Registration Confirmed"),
    # Changes something rather than finding something out. The course code is
    # in the goal, but the confirmation page states it as text, not in a field.
    about=About(),
)


@dataclass(frozen=True)
class _Choice:
    action: Action
    element: Element


#: The longest label put in the prompt (2026-11-13). Past it, the rest is cut:
#: a link that is a whole sentence is told apart by its first words.
LABEL_CHARS = 80
#: Input types that say nothing the role does not: shown only when they add
#: something (password, email, number, date, a checkbox drawn as a button…).
PLAIN_INPUTS = {"text", "search", "button", "submit", "reset", "image"}


def _without_icons(text: str) -> str:
    """`text` without icon-font characters (Unicode's private use area): a
    search button drawn as `\\uf002` has no words, and the model and the person
    were shown a glyph that means nothing ("Click .", 2026-11-13j)."""
    return " ".join("".join(ch for ch in text if not "" <= ch <= "").split())


def _label(text: str) -> str:
    """One line, no run of spaces, no icon glyphs, at most LABEL_CHARS."""
    text = _without_icons(text)
    return text if len(text) <= LABEL_CHARS else text[:LABEL_CHARS - 1].rstrip() + "…"


#: A field whose typing is a search: Enter sends it (2026-11-14). By role, or
#: by the words a shop's search box uses.
SEARCH_LABEL = re.compile(r"\b(search|keyword|find)\b", re.IGNORECASE)


def _off_the_side(element: Element) -> bool:
    """Wholly left or right of the page's width: a sliding banner's hidden
    slide. Below the fold is not out of sight — a click scrolls to it."""
    if element.rect is None:
        return False
    x, _y, width, _height = element.rect
    return x >= VIEWPORT[0] or x + width <= 0


#: A button that goes on from a choice: confirms, continues, proceeds.
ONWARD_WORDS = re.compile(r"\b(confirm|continue|proceed|next|ok|done|select|book|go on)\b",
                          re.IGNORECASE)


def _is_search(element: Element) -> bool:
    return element.role == "searchbox" or (
        element.role in ("combobox", "textbox") and bool(SEARCH_LABEL.search(element.label)))


_QUERY_SMALL = {"the", "and", "for", "with", "used", "new", "buy", "price", "find", "book", "a",
                "an", "of", "in", "on", "to"}


#: A site saying a search found nothing.
NO_RESULTS = re.compile(
    r"\b(no (results|products|items|matches|records|listings|ads)( were)? (found|returned|"
    r"available|match)|your search (returned|produced|found) no|returned no results|"
    r"0 (results|items|products|ads) found|nothing (was )?found|did not match any|"
    r"didn'?t match any|couldn'?t find (any|anything)|could not find (any|anything)|"
    r"we found no|no results for|sorry,? no (results|matches|products))", re.IGNORECASE)
#: A page that is the site failing, not its results.
SEARCH_FAILED = re.compile(
    r"\b(500 internal server error|502 bad gateway|503 service unavailable|"
    r"504 gateway time-?out|service (temporarily )?unavailable|something went wrong|"
    r"an error (has )?occurred|404 (not found|page not found)|page not found)\b",
    re.IGNORECASE)


#: A line that only says what was searched for.
_SAYS_SEARCH = re.compile(r"(results? (for|of|matching)|search(ed)? (for|results)|you searched|"
                          r"showing .{0,40} for|keyword|title \| author)", re.IGNORECASE)


def _query_words(query: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (query or "").lower())
            if len(w) > 2 and w not in _QUERY_SMALL]


def _names_query(words: list[str], text: str) -> bool:
    plain = set(re.findall(r"[a-z0-9]+", (text or "").lower()))
    return sum(w in plain for w in words) * 2 >= len(words)


def search_state(query: str, url: str, values: "list[str]", headings: "list[str]",
                 links: "list[str] | None" = None, text: str = "",
                 typed_on: str | None = None,
                 links_before: "list[str] | tuple[str, ...]" = ()) -> str:
    """Where a search stands, read from the page (2026-11-25, the second
    independent review: the query's words left in the search box were taken
    as its results). One of:

    * "results" — the site shows results that name what was searched: a
      result (`links`, the page's own result links and titles) holds the
      query's words, on a page that moved on from the one it was typed on
      (`typed_on`) or names the search, or as a result that was not there
      before (`links_before`: a page that searches in place);
    * "no_results" — the site says it found nothing;
    * "failed" — the page is the site failing (an error page);
    * "unmatched" — the search was sent (the address or a heading names it),
      but no result names it: still loading, or results for something else;
    * "entered" — the words are only in the box: nothing shows it was sent.

    A box's value is never evidence of results: a search box keeps what was
    typed in it whatever the page below shows. `links=None` (not read) falls
    back to the address and headings alone."""
    words = _query_words(query)
    if not words:
        return "results"
    from urllib.parse import unquote_plus
    moved = typed_on is None or (url or "") != typed_on
    named = _names_query(words, " ".join([unquote_plus(url or "") if moved else "",
                                          *headings]))
    if links is None:
        return "results" if named else "entered"
    # The site's own "nothing found" first: a no-results page often goes on to
    # recommend things that share a word with the search.
    if NO_RESULTS.search(text or ""):
        return "no_results"
    old = set() if moved else set(links_before)
    matching = [label for label in links
                if label and label not in old and _names_query(words, label)]
    if matching:
        return "results"
    # Results written as text, not links, on a page that moved on and names
    # the search: a line that names it and is not the page saying what was
    # searched ("Results for ...").
    if named and moved and any(_names_query(words, line) and not _SAYS_SEARCH.search(line)
                               for line in (text or "").splitlines()):
        return "results"
    if SEARCH_FAILED.search(text or ""):
        return "failed"
    if named:
        return "unmatched"
    return "unmatched" if moved and typed_on is not None else "entered"


def results_for(query: str, url: str, values: "list[str]", headings: "list[str]",
                links: "list[str] | None" = None, text: str = "",
                typed_on: str | None = None,
                links_before: "list[str] | tuple[str, ...]" = ()) -> bool:
    """Whether a page shows the results of `query` (`search_state`)."""
    return search_state(query, url, values, headings, links, text, typed_on,
                        links_before) == "results"


#: What the model is told when it answers before its search has results.
_SEARCH_TOLD = {
    # The same words as the older check for a search typed and not sent (O4).
    "entered": ("You typed in the search box but have not searched yet: what shows now is "
                "suggestions, not results. Press the search button (or the box's Search), "
                "then answer from the results page."),
    "unmatched": ("This page does not show a result that names your search for \"{query}\": "
                  "it may still be loading, or show something else. Open the result that "
                  "matches, or search again, then answer."),
    "no_results": ("The site says it found nothing for \"{query}\". Say that it is not "
                   "there, or search once more with fewer words. Do not answer from anything "
                   "else on the page."),
    "failed": ("The site failed to show results for \"{query}\" (an error page). Go back "
               "and search again, or say that the site is not answering."),
}


def result_labels(elements: "list[Element]") -> list[str]:
    """What a results page lists, by its words: its links and buttons, not
    the open suggestions over the search box (`overlay`)."""
    return [e.label for e in elements
            if e.role in ("link", "button") and e.label and not e.overlay]


#: Roles of a box a person types or chooses in.
ENTRY_ROLES = ("textbox", "searchbox", "combobox", "spinbutton")


def echoes(elements: list[Element]) -> set[int]:
    """The ids of floating labels read as buttons (2026-11-17): a `<label>` that
    perception took for a button because the page makes it pointable, standing
    just before the very box it names (Daewoo's sign-up form has one before
    every box). Choosing one to type in cannot work and was how a CNIC step
    failed in the real window; the box itself is what is offered."""
    found: set[int] = set()
    for index, element in enumerate(elements[:-1]):
        if element.tag == "label" and element.role == "button":
            following = elements[index + 1]
            if following.role in ENTRY_ROLES or following.input_type in ("password", "text"):
                found.add(element.id)
    return found


def usable(elements: list[Element],
           failed: "set[tuple[str, str]] | frozenset[tuple[str, str]]" = frozenset()
           ) -> list[Element]:
    """The elements a planner is shown, and so may choose (2026-11-14): what
    `render_page` lists. Part of an overlay, or neither behind one, nor a link
    that goes nowhere, nor off the side, nor something that just failed."""
    echo = echoes(elements)
    return [e for e in elements if e.id not in echo and (e.overlay
            or (not (e.occluded or e.dead_link) and not _off_the_side(e)
                and (e.role, e.label) not in failed))]


#: Said above the list, for a goal with no plan, when something is on top of
#: the page (2026-11-14). The written plans' banner says "dismiss it first",
#: which is right for a cookie notice and wrong for the sign-in dialog a goal
#: needs: on Readings the model was shown `link 'Register.' [overlay]` under
#: that banner and pressed Close instead, five times (EVALUATION.md, 2026-11-14c).
ON_TOP_BANNER = (
    "SOMETHING IS ON TOP OF THE PAGE. Only the elements marked [overlay] can be "
    "used now; what it covers is not listed until it is gone. If it is what the "
    "goal needs (a sign-in or sign-up form, a search), use it. If it is in the "
    "way (cookies, an advert, a notice), close it.")


def render_page(elements: list[Element],
                failed: "set[tuple[str, str]] | frozenset[tuple[str, str]]" = frozenset(),
                on_top: str | None = None) -> str:
    """The page as the model sees it: ids, roles, labels. Never values.

    Perception's structural flags are spelled out rather than left implicit.
    A model cannot infer from a list of sixty buttons that one of them belongs
    to a modal covering the rest — nor that six of them appeared a moment ago
    because someone started typing, and are the only way to commit a choice.

    **Trimmed on 2026-11-13** to spend fewer tokens on what no move can use,
    measured on seven pages to pick the same elements (EVALUATION.md):

    - what can never be chosen is not listed, only counted — an element behind
      the overlay, and a link that goes nowhere — unless it is part of the
      overlay itself, which is how the overlay is closed;
    - the marks are short (`[overlay]`, `[inferred]`), said once what they mean;
    - an input type is shown only where the role does not already say it;
    - a label is one line of at most LABEL_CHARS;
    - nor what is out of sight off the side of the page (a sliding banner's
      hidden slides), nor what the model chose and did not work just now
      (`failed`, by role and label) — both 2026-11-14.
    """
    blocked = any(element.overlay for element in elements)
    choices = [e for e in elements if e.inferred and e.role == "option"]
    behind = sum(1 for e in elements if e.occluded and not e.overlay)
    nowhere = sum(1 for e in elements if e.dead_link and not e.occluded and not e.overlay)
    aside = [e for e in elements if not e.overlay and not (e.occluded or e.dead_link)
             and _off_the_side(e)]
    tried = [e for e in elements if not e.overlay and not (e.occluded or e.dead_link)
             and not _off_the_side(e) and (e.role, e.label) in failed]
    echo = echoes(elements)
    gone = {id(e) for e in aside + tried} | {id(e) for e in elements if e.id in echo}
    listed = [e for e in elements if id(e) not in gone and (e.overlay
              or not (e.occluded or e.dead_link))]

    lines = []
    if blocked and on_top:
        lines += [on_top, ""]
    elif blocked:
        lines += [
            "AN OVERLAY IS COVERING THE PAGE. Dismiss it first, using an element "
            "marked [overlay]; what it covers is not listed until it is gone.",
            "",
        ]
    if choices:
        # A banner, not a rule in the list. The same move the OVERLAY case
        # makes, for the same reason and on the same evidence: told as one
        # rule among nine, a model reads it and proceeds anyway. The first
        # live LLM run was shown `option 'LAHORE CANTT'` and the rule saying
        # to click it, and typed into the next field instead — because from
        # where it sits, having typed the station name, the field is done.
        # The page disagrees, and says so only by silently emptying it.
        lines += [
            f"A LIST OF CHOICES IS OPEN, with {len(choices)} option(s) marked "
            "[inferred] below. Nothing is chosen yet. Typing the text is not "
            "choosing: click the option you want NOW, before touching any "
            "other field, or what you typed will be discarded."
        ]

        # And say what it is showing, if it says so itself.
        #
        # A month of day cells is not self-describing: every month has a 15th,
        # and which month is on screen is stated once, in a header, in text a
        # planner had no reason to single out. Both live LLM runs clicked the
        # 15th of the month the picker happened to open on, with the goal
        # naming a different one and `button 'September'` sitting unremarked
        # in a list of eighteen. Promoted here for the same reason the overlay
        # banner is promoted: a fact that changes which element is correct
        # belongs above the list, not in it.
        showing = _headings_of(choices)
        if showing:
            lines += [
                f"IT IS SHOWING: {showing}. Check that against the goal before "
                "picking anything. If it is the wrong one, the controls that "
                "change it are in the list below — use them first.",
            ]
        lines += [""]

    # Say that a role is a guess. The model is choosing partly on the strength
    # of the role word, and "option" read from the page and "option" worked
    # out from a mouse cursor are not the same claim. Said once here, and
    # marked on each line, rather than spelled out on all forty-two day cells.
    if any(e.inferred for e in listed):
        lines += ["[inferred] means the role was worked out from the layout, "
                  "not declared by the page."]
    hidden = []
    if behind:
        hidden.append(f"{behind} behind the overlay")
    if nowhere:
        hidden.append(f"{nowhere} links that go nowhere")
    if aside:
        hidden.append(f"{len(aside)} out of sight to the side (a sliding banner)")
    if tried:
        hidden.append(f"{len(tried)} that did not work just now")
    if hidden:
        lines += [f"Not listed, since none can be used: {', '.join(hidden)}."]
    if lines and lines[-1] != "":
        lines += [""]

    # A box with no name of its own is named by the floating label just before
    # it (2026-11-17): Daewoo's city list was "combobox (no name)", and the model
    # went on to press Register without ever choosing one.
    named = {}
    for index, element in enumerate(elements[:-1]):
        if element.id in echo and not elements[index + 1].label.strip():
            named[elements[index + 1].id] = element.label
    for element in listed:
        name = _label(element.label or named.get(element.id, ""))
        line = f"{element.id}. {element.role} {name!r}" if name else f"{element.id}. {element.role} (no name)"
        if element.qualifier:
            # Without this a month grid offers two elements called '30' and
            # nothing to choose between them.
            line += f" ({element.qualifier})"
        if (element.input_type and element.input_type not in PLAIN_INPUTS
                and element.input_type != element.role):
            line += f" [input type={element.input_type}]"
        if element.role in ("radio", "checkbox") and element.value == "checked":
            # Without this a choice already made looks unmade (Pakistan
            # Railways, 2026-11-22: Economy was ticked, and the model asked the
            # class again).
            line += " [checked]"
        if (element.role in ("textbox", "searchbox", "combobox") and element.value
                and element.value != "checked" and not element.is_password):
            # Filled, never with what (2026-11-28, live Readings: the model
            # could not tell "Last Name" was typed, typed it again, and the run
            # stopped as going nowhere). The value itself stays out.
            line += " [filled]"
        if element.overlay:
            line += " [overlay]"
        if element.inferred:
            line += " [inferred]"
        lines.append(line)
    return "\n".join(lines)


def _headings_of(choices: list[Element]) -> str:
    """What the open panels say they are showing, in the order they appear.

    Distinct, because forty-two day cells share one heading and repeating it
    forty-two times is how a banner stops being read.
    """
    seen: list[str] = []
    for element in choices:
        if element.panel and element.panel not in seen:
            seen.append(element.panel)
    return "; ".join(seen)


def describe(action: Action, element: Element) -> str:
    """The action as a sentence for the person being helped. See `voice.describe`."""
    name = _without_icons(element.label)
    if not name:
        name = "the button with no name" if element.role == "button" else f"item {element.id}"
    return voice.describe(action.action, name)


#: What a private value is replaced with in anything sent to a model.
PRIVATE_MARK = "[what you typed]"


class LLMPlanner:
    """Asks the model for one action and shapes it into a Move."""

    def __init__(self, provider: Provider, task: Task) -> None:
        self._provider = provider
        self._task = task
        self.calls_made = 0
        self.stuck_reason: str | None = None
        #: Everything the person typed in this run, and any saved sign-in
        #: used: never sent to a model, even when the site shows it back
        #: ("Deliver to: …", "Hello, …"). Free providers may keep what they
        #: are sent (2026-11-14; DECISIONS.md, 2026-11-13).
        self._private: set[str] = set()
        #: The person's kept details (not places), read once, on the first
        #: question to a model (`privacy.kept_details`).
        self._kept: list[str] | None = None
        #: The words of the person's kept name (`privacy.kept_name_words`).
        self._name_words: frozenset[str] | None = None
        #: The marks in the goal sent to a model, and the values they stand
        #: for (`privacy.mask_goal`, 2026-11-25): typed by the backend.
        self._marks: dict[str, str] = {}
        #: The element of the last choice, and those that did not work since
        #: the last move that did — by role and label, as ids change with
        #: every read (2026-11-14).
        self._last: tuple[str, str] | None = None
        self._failed: set[tuple[str, str]] = set()

    def keep_private(self, values) -> None:
        """Called by the loop with the values it is about to type."""
        for value in values:
            value = " ".join(str(value or "").split())
            # Two characters or fewer would blank out ordinary words ("No").
            if len(value) >= 3:
                self._private.add(value)

    def _unmask(self, value: str | None) -> str | None:
        """A model's value with the goal's marks turned back into the person's
        values, which are then kept out of anything later sent to a model."""
        real = privacy.unmask(value, self._marks)
        if real != value:
            self.keep_private([held for key, held in self._marks.items() if key in value])
        return real

    def _redacted(self, text: str | None) -> str | None:
        """`text` with every private value replaced, longest first."""
        if not text or not self._private:
            return text
        for value in sorted(self._private, key=len, reverse=True):
            text = re.sub(re.escape(value).replace(r"\ ", r"\s+"), PRIVATE_MARK, text,
                          flags=re.IGNORECASE)
        return text

    async def _decide(self, system: str, page: str, feedback: str | None,
                      history: list[str] | None) -> Action:
        """The one way a planner asks the model: with nothing private in it.
        Nor in the goal (2026-11-24): the person's details, by pattern and by
        value, are taken out of it too (`privacy.redact_goal`)."""
        if self._kept is None:
            self._kept = privacy.kept_details()
        if self._name_words is None:
            self._name_words = privacy.kept_name_words()

        def clean(text: str | None) -> str | None:
            # A page, its feedback and history: what was typed in this run, and
            # the person's kept details as the page shows them (2026-11-25).
            if text is None:
                return None
            return privacy.redact_page(self._redacted(text), self._kept, self._name_words)
        goal, marks = privacy.mask_goal(self._task.goal, [*self._private, *self._kept])
        self._marks.update(marks)
        if marks:
            goal += privacy.MARKS_NOTE
        token = PICTURE.set(getattr(self, "_shot", None))
        try:
            return await self._provider.decide(
                system, clean(page) or "", goal, clean(feedback),
                [clean(line) or "" for line in history] if history else history)
        finally:
            PICTURE.reset(token)

    def _note(self, setback: str | None) -> None:
        """A setback means the last choice did not work: not offered again
        until something works. No setback: the last move worked."""
        if setback and self._last is not None:
            self._failed.add(self._last)
        elif not setback:
            self._failed.clear()

    def _chose(self, choice: "_Choice | None") -> None:
        element = choice.element if choice is not None else None
        self._last = (element.role, element.label) if element is not None else None
        # A result opened by its name (2026-11-22): what is ordered, if it is.
        if (choice is not None and choice.action.action == "click" and element is not None
                and element.role == "link"):
            wanted = set(goal_words(self._task.goal)) - ASKING_WORDS
            if len(set(goal_words(element.label or "")) & wanted) >= 2:
                self._opened_item = _without_icons(element.label).strip()
        # A search typed and not yet sent (O4), until anything is pressed.
        if choice is not None and choice.action.action == "type" and element is not None \
                and _is_search(element) and getattr(self, "page", None) is not None:
            self._unsent_search = self.page.url
        elif choice is not None and choice.action.action in ("click", "select", "open"):
            # A press on the page the search was typed on sends it; any other
            # press opens something else, whose page need not name the search
            # (2026-11-25, `results_for`).
            here = getattr(self, "page", None)
            unsent = getattr(self, "_unsent_search", None)
            if unsent is None or here is None or here.url != unsent:
                self._query = None
            self._unsent_search = None

    async def next_move(
        self, elements: list[Element], history: list[str], setback: str | None
    ) -> Move | None:
        self._note(setback)
        choice = await self._choose(elements, history, setback)
        self._chose(choice)
        if choice is None:
            return None
        if (choice.action.action == "type" and choice.element is not None
                and _is_search(choice.element) and getattr(self, "page", None) is not None):
            self._query_typed_on = self.page.url
            self._query_links = result_labels(elements)
        return await self._shape(choice)

    async def _shape(self, choice: "_Choice") -> Move:
        """A chosen action as a Move: what is said, done and checked."""
        action, element = choice.action, choice.element
        operation = Operation(
            kind="fill" if action.action == "type" else action.action,
            target=Target(role=element.role, label=element.label),
            element_id=element.id,
            value=self._unmask(action.value),
        )
        operations = [operation]
        # Typing into a search box sends the search too (2026-11-14): a search
        # button is often only an icon, and Readings' was typed into seven
        # times and never sent (EVALUATION.md, 2026-11-13j).
        if action.action == "type" and _is_search(element):
            operations.append(Operation(kind="press", target=operation.target,
                                        element_id=element.id, value="Enter"))

        # A field for whatever is being typed, so the person can say it. A
        # password field is offered too, as a protected one, always empty: the
        # loop types a saved password itself and hides the field, or the person
        # types it and may keep it (`vault.py`). Until 2026-10-03 a password
        # step offered no field and, with no vault, could not be done at all.
        # The model's own value for a password is never used (`resolve_value`).
        fields = (
            [
                StepField(
                    id=element.name or str(element.id),
                    label=element.label,
                    type="password" if element.is_password else (element.input_type or "text"),
                    value="",
                )
            ]
            if action.action == "type"
            else []
        )

        return Move(
            instruction=describe(action, element),
            detail=action.reasoning,
            operations=operations,
            # The model declares no expectation, so the bar is the general one:
            # the page must actually have changed. A typed value is checked by
            # reading the field back, in loop.attempt_move.
            expect=Expectation(),
            fields=fields,
            actions=voice.actions(voice.GO_AHEAD),
        )

    async def _choose(
        self, elements: list[Element], history: list[str], setback: str | None
    ) -> _Choice | None:
        """One action, retried once with the specific error fed back."""
        feedback = setback
        valid = {element.id: element for element in elements}

        for _ in range(2):
            self.calls_made += 1
            try:
                action = await self._decide(SYSTEM_PROMPT,
                                            render_page(elements, self._failed),
                                            feedback, history)
            except LLMError as error:
                feedback = str(error)
                continue

            if action.element_id not in valid:
                feedback = (
                    f"element_id {action.element_id} is not on the page. "
                    f"Valid ids are 1 to {len(elements)}."
                )
                continue

            return _Choice(action=action, element=valid[action.element_id])

        self.stuck_reason = f"I could not work out the next step: {feedback}"
        return None



# --- any goal, on any website (2026-11-13, the advisor's direction) ----------
#
# A goal nobody wrote a plan for, on a live website. The model chooses one
# move at a time from the numbered elements, as `LLMPlanner` does, and also
# reads what the page says — headings, labelled values, tables — so it can
# tell when the answer is in front of it. Then it answers, copying the answer
# from the page. Nothing it answers is shown until SIMBA has found those exact
# words on the page itself. Everything else — what may be pressed, what is
# checked after each move, what is never typed — is the loop's, as for every
# planner.
#
# **Changed 2026-11-14 (Raham, after trying it in the real window)**: it works
# like the built-in tasks. What it is about to do is read back once and agreed
# once (`OpenGoalBrief`); then the moves that only look — searching, opening,
# reading, filling a box with something the goal said — run by themselves as
# lines of the checklist, with one Pause (`Move.safe`). It stops for the person
# only for a real choice, something only they can type, the final screen, the
# payment handover and a check that a person is there. It says what each move
# will do in plain words (`voice.plain_move`). And it stops, rather than
# wander, when it is not getting anywhere (`STALL_LIMIT`). Until then every
# move was asked: ten questions on Readings in one run (DECISIONS.md, *The AI
# planner asks once*).

#: The planner's own instructions for a goal with no plan (2026-11-14). Not
#: `SYSTEM_PROMPT`, which the measured registration benchmark uses unchanged.
OPEN_GOAL_SYSTEM = """You operate a web page for someone who finds cluttered \
websites overwhelming. They have agreed to the goal once; you do the looking \
and the clicking for them.

You are given the goal, what has been done so far, a numbered list of the \
page's elements, and what the page says. Choose the single next action that \
makes progress toward the goal.

Rules:
- Answer with an element_id taken from the list. Only ids in the list can be \
used. Never write a CSS selector, an XPath, or element text as the id.
- One action at a time. Use "type" for text boxes, "click" for buttons and \
links, "select" for dropdowns.
- Take the shortest way. If the goal names something to find and the page has \
a search box, search for it first. Open a result only when the answer is not \
already on the page.
- Never repeat an action from "Already done" that did not help. If you are \
back on a page you have already seen, choose something different.
- Elements marked [overlay] are on top of the page: a dialog, a pop-up, a \
cookie notice. If it is what the goal needs (a sign-in or sign-up form), use \
it. If it is in the way, close it, preferring "Reject", "No thanks" or \
"Close" to accepting.
- Never open a help chat, an advert, a social media link or an app download.
- Keep reasoning to one short sentence, phrased for the person you are helping.
"""

#: Changed 2026-11-14 (Raham; the advisor's "tasks carried out on live sites,
#: not only read"): the model may now press the button that orders, books,
#: registers, applies or pays when the goal asks for it. It never presses it
#: unseen — the loop puts every such press on the final screen first, and a
#: payment page is then handed to the person (`loop.carry_out`). Until then
#: the rule read "never press a button that pays, orders, books, registers or
#: submits", and the AI planner could only find things.
OPEN_GOAL_RULES = """
When the page shows what the goal asks for, answer instead of acting: \
action "answer", element_id 0, value the answer copied exactly, word for word, \
from "What the page says" below — the answer itself and nothing round it (a \
price, a date, a time, a name, a confirmation). Copy only words that are \
there; never rephrase, add or calculate. In reasoning, write one short \
sentence that tells the person the answer and contains the value exactly as \
you copied it, like: The kettle costs Rs. 4,500. Never take the example's \
figures or format: the value is whatever the page shows, as it shows it. The \
answer must be about what the goal asked for: never a cart, basket or order total, \
and never a zero or empty value such as "Rs 0"; if the page shows only those, keep \
looking and open the item itself. When the page lists several values that \
all answer the goal (application rounds, several deadlines, several dates or \
times), give every one of them in the page's order, separated by " | ", \
each copied word for word, and in reasoning say which comes next and which is \
the last, like: There are three rounds: 1 March, 1 April, and the last is 1 May. \
When the page puts a name right before a value (a row's name such as \
"Last date to apply" or "Entry test", a table's column heading), give the value \
under that name: the name, a colon and a space, then the value, both copied \
word for word, like: Last date to apply: 1 March. Choose the value whose name \
is what the goal asks for: a deadline to apply is not a test date, a merit list \
or a fee. Several editions or products are not several answers: open the one that fits. \
If the goal \
needs a search first, search first: choose "type" on the website's search box \
(a text box) with the words to look for. A menu that only sets what to search by \
(Keyword, Title, Author, a category) is not the search box; leave it as it is.
When the goal asks you to do something — order, book, register, apply, \
submit, pay — do it: fill in what is needed and press the button that does it. \
SIMBA shows the person what that button will do and presses it only if they \
say so, so press it when the form is ready. Once the page confirms it was \
done, answer with the confirmation copied word for word, with any order or \
reference number the page gives.
For the person's own details — name, address, phone, email, ID numbers — \
choose "type" with value null: the person types them. Use a value from the \
goal only if the goal gives it.
To make an account: fill in the form the same way; for every password box \
choose "type" with value null (SIMBA can make a strong password and keep it); \
tick a box agreeing to the website's terms when the form needs it (SIMBA asks \
the person first); then press the button that creates the account.
When the page offers ways to pay (cash on delivery, card, bank transfer, a \
wallet), choose the one the goal names. If the goal names none, choose action \
"ask" with options the ids of every way to pay the page shows and reasoning \
"How would you like to pay?". If the ways are behind a "Change" or "Select \
payment method", press that first to see them all. If the website says \
something is missing first (an address, an email), do that.
Never type card numbers, bank details, passwords or one-time codes: a payment \
page is handed to the person.
When the goal does not say which option to use for a choice the website offers \
(a bus or train time, a class, a seat type, a size, a delivery option), never \
pick one yourself: choose action "ask" with the element_id of that dropdown, or \
of one of its options, options the ids of every choice the page shows for it \
(its buttons, rows, links or radios), and reasoning a short question for the \
person, like: Which class? SIMBA shows the website's own options and presses \
the one they pick. The same for several editions or formats of one item \
(paperback, hardback): ask, with their ids as options.
Never add more than one item to a cart or a booking unless the goal says so.
When a search or list shows several results that fit the goal, never take the first one because it is first: SIMBA shows the matches and the person chooses. Read the whole page before choosing anything on it.
Before you press the button that sends a form, make sure every box and every drop-down list in it has been filled or chosen, the lists too (a city, a title). A box that says "Select …" or "Choose …" is a list: after typing in it, click the matching option it shows; typed text alone is not chosen. If a message on the page says something is missing, do that, not the message.
When the website says you must be signed in (a "session has expired", "please log in again", a "Re-login" or "Log in" button), do that first, with its own Log in button, before anything else: the person gives their details and password in SIMBA's own screens. Booking and buying sites usually need it, so sign in before you search.
If the form or button the goal needs (a search for a journey, a booking form, \
a cart) is not on the page, it may need the person to be signed in first: look \
for a "Sign In", "Login" or "Book" link or button and use it, before anything \
else. Never type into a box that is not for the goal (a refund status, a \
newsletter, a complaints form).
When what is known about this website names the page that has the answer by its \
address (like /bs-programs/) and the way there is missing, covered, or leads to \
"Page not found", choose action "open", element_id 0, value that address exactly \
as it is written there. Never any other address.
"""

#: A task that compares (2026-11-26, `task_spec.TaskSpec.compares`): several
#: results are what it asks for. Replaces the one-answer rules above for it.
COMPARE_RULES = """
This task compares. Several results are what it asks for, not a problem: \
never ask which one, and never open just one result and stop there.
- Search the website for what the task is looking for, then read the results.
- Every move, put in "notes" each option this page shows that fits the task \
and is not already in "Collected so far": item is its name as the page \
writes it; facts are the task's Report items (price, format, edition, place, \
year...), each value copied word for word from this page. Leave out a fact \
the page does not show; never guess one.
- Open an option's own page only when the list does not show a fact the task \
needs and the option could decide the comparison. Use the website's own \
filter or sort when it narrows the list to what the task fixes.
- An option is the thing the task looks for. An accessory, a part, a \
wanted advert or a sponsored link is not one: leave it out.
- When the options are collected (the results the search shows, or a few \
more pages would not change the choice), answer: action "answer", value the \
chosen option's name and its deciding value, each copied word for word \
from "Collected so far" or the page, separated by " | ". The value is the \
option your sentence chooses, never one you set aside. In reasoning, one \
or two short sentences for the person comparing them and naming the choice; \
say what you found, never what you could or could not see. \
If something the task asks for is shown nowhere, say that; never guess it.
- Never order, add to a cart, sign in, or press anything that changes something.
"""

#: The two one-answer rules a comparison replaces (`COMPARE_RULES`).
_ONE_ANSWER_RULES = (
    "Several editions or products are not several answers: open the one that fits. ",
    "When a search or list shows several results that fit the goal, never take the first "
    "one because it is first: SIMBA shows the matches and the person chooses. ",
)
#: Options kept for a comparison, at most.
MOST_OPTIONS_KEPT = 15

#: A goal that does something (2026-11-17): the person is asked "Which one?"
#: before one of several matches is opened, never left to the model's pick.
DOING_GOAL = safety.DOING_GOAL
#: A page that is the cart, a checkout or a payment is not a list of choices.
NOT_A_LIST = re.compile(r"(cart|basket|bag|checkout|payment|order|pay|thank|confirm)", re.IGNORECASE)
#: A link or button that is the way into a booking or search the page hides.
WAY_IN = re.compile(r"\b(sign ?in|log ?in|book(ing)?|reserve|buy ticket|my account)\b", re.IGNORECASE)
CARD_ID_PREFIX = "card:"
OPTION_ID_PREFIX = "opt:"
#: A page saying the person has to be signed in.
LOGIN_NEEDED = re.compile(
    r"(session (has )?expired|log ?in again|sign ?in again|please (log ?in|sign ?in)|"
    r"you (must|need to) (be )?(logged|signed) ?in|login required)", re.IGNORECASE)
#: A page that is the website saying it is down (2026-11-25, gutenberg.org's
#: maintenance notice). Whole phrases only: "car maintenance" is not one.
SITE_DOWN = re.compile(
    r"(down for (scheduled )?maintenance|under (scheduled )?maintenance|scheduled maintenance|"
    r"maintenance (mode|notice|in progress)|(site|website|service) is (temporarily |currently )?"
    r"(unavailable|down|offline)|temporarily unavailable|503 service unavailable|"
    r"we('| a)?ll be back (soon|shortly))", re.IGNORECASE)
#: At most this many usable elements on a "down" page: a real page that
#: mentions maintenance somewhere has far more.
SITE_DOWN_MOST = 30
#: A model call the service refused for the key itself: over its spending limit,
#: out of credit, or not accepted (2026-11-25, live: OpenRouter's "Key limit
#: exceeded", HTTP 403, was said as "taking too long").
KEY_REFUSED = re.compile(r"Error code: (401|402|403)\b|limit exceeded|insufficient (credit|quota)"
                         r"|invalid api key|no auth credentials", re.IGNORECASE)
#: A model name the service does not offer (2026-11-26, OpenRouter: "... is not
#: a valid model ID", HTTP 400; "No endpoints found", 404).
MODEL_REFUSED = re.compile(r"not a valid model|no endpoints found|model[^.]{0,40}not found"
                           r"|Error code: 404", re.IGNORECASE)


#: A box that holds a date, by its words, and the shape a box shows for one.
DATE_BOX = re.compile(r"(\bdate\b|birth|\bdob\b|dd.?mm.?yy|mm.?dd.?yy|yyyy.?mm)", re.IGNORECASE)
DATE_SHAPE = re.compile(r"(dd.?mm.?yy|mm.?dd.?yy|yyyy.?mm.?dd)", re.IGNORECASE)
#: The most options of one choice put in front of the person.
MOST_OPTIONS = 10
_OPTIONS_JS = """e => {
  const label = r => { const l = (r.labels && r.labels[0]) ? r.labels[0] : r.closest('label');
    return ((l ? l.innerText : '') || r.value || r.getAttribute('aria-label') || '').replace(/\\s+/g, ' ').trim(); };
  if (e.tagName === 'SELECT')
    return [...e.options].filter(o => !o.disabled && o.value !== '' && o.text.trim())
      .map(o => o.text.replace(/\\s+/g, ' ').trim());
  if (e.type === 'radio' && e.name)
    return [...document.querySelectorAll('input[type=radio]')].filter(r => r.name === e.name)
      .map(label).filter(Boolean);
  return [];
}"""
CART_GO_ID = "cart:go"
#: "Keep only the one I chose" (2026-11-28).
CART_ONLY_ID = "cart:only"
#: A question about which of the cart's things to keep (2026-11-28).
CART_QUESTION = re.compile(r"\b(cart|basket|bag|trolley)\b", re.IGNORECASE)
#: How many times the model is told to empty the rest of the cart before
#: the person is asked again.
MOST_CART_TOLD = 4
#: Which of the person's kept values (2026-11-18), and "A new one".
DETAIL_ID_PREFIX = "detail:"
NEW_DETAIL_ID = "detail:new"

#: How much of what the page says goes in the prompt. A free tier's tokens a
#: minute are the limit that bites (8,000 on Groq; EVALUATION.md, 2026-11-12).
CONTENT_CHARS = 6000
#: The most rows of one table put in the prompt.
TABLE_ROWS = 12


#: Of that room, the most given to the parts of a long page about the goal
#: (2026-11-18, BUGS.md W2): the rest still shows the page from the top.
ABOUT_CHARS = 3000
#: Words of a question that say how it is asked, not what it is about.
QUESTION_WORDS = {
    "how", "much", "many", "does", "did", "long", "take", "takes", "cost", "costs", "are",
    "was", "who", "why", "where", "according", "about", "there", "its", "their",
}


def _about_terms(goal: str) -> list[str]:
    """What a goal is about, for finding it on a page: words of three letters
    or more and every number ("36-page", "10 years"), a plural's last s off."""
    terms: list[str] = []
    for word in re.findall(r"[a-z]{3,}|[0-9]+", (goal or "").lower()):
        if word in GOAL_FILLER or word in QUESTION_WORDS:
            continue
        if word.isalpha() and len(word) >= 5 and word.endswith("s"):
            word = word[:-1]
        if word not in terms:
            terms.append(word)
    return terms


#: A month in a goal also finds the short form a page writes (2026-11-22: FCCU's
#: timeline says "Deadline for Dec applications"; the goal said "December").
MONTH_SHORT = {"january": "jan", "february": "feb", "march": "mar", "april": "apr",
          "june": "jun", "july": "jul", "august": "aug", "september": "sept?",
          "october": "oct", "november": "nov", "december": "dec"}


def _term_pattern(term: str) -> re.Pattern:
    if term.isdigit():
        return re.compile(rf"(?<![0-9]){term}(?![0-9])")
    if term in MONTH_SHORT:
        return re.compile(rf"\b({term}|{MONTH_SHORT[term]}\b)", re.IGNORECASE)
    return re.compile(rf"\b{re.escape(term)}", re.IGNORECASE)


#: The longest piece of a page's text judged as one. A run with no full stops
#: (a timeline, a menu) is split at spaces into pieces this long, never cut:
#: FCCU's answer sat at the end of one (2026-11-18).
PIECE_CHARS = 200


def _pieces_in_runs(text: str) -> list[tuple[str, int]]:
    """Each piece of `_pieces`, with the number of the sentence (the run) it
    was split from: pieces of one run are read together (2026-11-22)."""
    pieces: list[tuple[str, int]] = []
    for run, sentence in enumerate(re.split(r"(?<=[.!?:])\s+", text)):
        sentence = sentence.strip()
        while len(sentence) > PIECE_CHARS:
            cut = sentence.rfind(" ", 0, PIECE_CHARS)
            cut = cut if cut > PIECE_CHARS // 2 else PIECE_CHARS
            pieces.append((sentence[:cut].strip(), run))
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append((sentence, run))
    return pieces


def _pieces(text: str) -> list[str]:
    """A page's text as sentences, a long one split at spaces into pieces of
    at most PIECE_CHARS, so its end is judged as well as its start."""
    return [piece for piece, _ in _pieces_in_runs(text)]


#: Where a labelled fact sits among the parts `about_the_goal` weighs: after
#: table rows (below 10**6) and sentences (from 10**6), so neither is confused
#: with one (2026-11-27: shifting the sentences broke their joining, live NADRA).
FACTS_AT = 10**8


def about_the_goal(content: Content, goal: str, room: int = ABOUT_CHARS) -> str:
    """The parts of a page about the goal, best first, within `room`
    characters (2026-11-18, BUGS.md W2): table rows under their headers, and
    sentences of the page's own text. A word on most of the page ("passport"
    on a passport site) finds nothing by itself; a part needs a rarer one."""
    patterns = [_term_pattern(term) for term in _about_terms(goal)]
    if not patterns or not content:
        return ""
    # Every candidate part: (position, text, the terms it holds).
    parts: list[tuple[int, str, set[int]]] = []
    for t, table in enumerate(content.tables):
        header = " | ".join(table.headers)
        for r, row in enumerate(table.rows):
            line = " | ".join(row.values)
            held = {i for i, p in enumerate(patterns) if p.search(line) or p.search(header)}
            parts.append((t * 1000 + r, ("Table: " + table.caption + "\n" if table.caption else "")
                          + header + "\n" + line, held))
    # A labelled fact, before the loose sentences (2026-11-27, live Wikipedia:
    # "Population (2023) — Megacity: 13,004,135" in the fact box never reached
    # the model on a long page, and it answered with the 1941 census instead).
    named: set[int] = set()
    for f, pair in enumerate(content.pairs):
        line = f"{pair.label}: {pair.value}"
        held = {i for i, p in enumerate(patterns) if p.search(line)}
        parts.append((FACTS_AT + f, line, held))
        if any(p.search(pair.label) for p in patterns):
            named.add(FACTS_AT + f)
    pieces = _pieces_in_runs(content.text or "")
    for s, (sentence, _) in enumerate(pieces):
        held = {i for i, p in enumerate(patterns) if p.search(sentence)}
        parts.append((10**6 + s, sentence, held))
    # How many parts hold each term: one on more than a quarter of them is
    # common, and a part held only by common terms is not about the goal.
    counts = [sum(1 for _, _, held in parts if i in held) for i in range(len(patterns))]
    common = {i for i, n in enumerate(counts) if n > 3 and n > len(parts) / 4}
    scored = []
    for position, text, held in parts:
        rare = held - common
        if not rare:
            continue
        weight = sum(1.0 / counts[i] for i in held)
        # A fact whose own name says what was asked comes first: it is the
        # page's answer, where a sentence only mentions it.
        scored.append((-len(rare), position not in named, -weight, position, text))
    chosen: list[tuple[int, str]] = []
    used = 0
    seen_headers: set[str] = set()
    for _, _, _, position, text in sorted(scored):
        if position < 10**6:
            # A table row: its headers once, then each row under them.
            header, line = text.rsplit("\n", 1)
            piece = line if header in seen_headers else text
        else:
            piece = text
        if used + len(piece) + 1 > room:
            continue
        if position < 10**6:
            seen_headers.add(text.rsplit("\n", 1)[0])
        chosen.append((position, piece))
        used += len(piece) + 1
    # A piece cut from a longer run comes with the pieces either side of it in
    # that run, room allowing (2026-11-22): FCCU's timeline was cut after
    # "Deadline for Dec", and the date was the next piece's first words.
    taken = {position for position, _ in chosen}
    for position, _ in sorted(chosen):
        if not 10**6 <= position < FACTS_AT:
            continue
        s = position - 10**6
        for near in (s + 1, s - 1):
            if (0 <= near < len(pieces) and pieces[near][1] == pieces[s][1]
                    and 10**6 + near not in taken
                    and used + len(pieces[near][0]) + 1 <= room):
                chosen.append((10**6 + near, pieces[near][0]))
                taken.add(10**6 + near)
                used += len(pieces[near][0]) + 1
    # Pieces of one run, side by side, are one line again.
    lines: list[str] = []
    last = None
    for position, piece in sorted(chosen):
        if last is not None and position == last + 1 and 10**6 <= position < FACTS_AT and (
                pieces[position - 10**6][1] == pieces[last - 10**6][1]):
            lines[-1] += " " + piece
        else:
            lines.append(piece)
        last = position
    return "\n".join(lines)


def render_content(content: Content | None, limit: int = CONTENT_CHARS,
                   goal: str | None = None) -> str:
    """What the page says, for the model: headings, labelled values and the
    first rows of each table, cut at `limit` characters. A page too long to
    give whole leads with its parts about `goal` (2026-11-18, BUGS.md W2):
    on dgip.gov.pk the fee table sat past the cut, and the model never saw it."""
    if not content and not (content is not None and content.text):
        return "(the page says nothing readable)"
    lines: list[str] = []
    lines += [f"# {heading.text}" for heading in content.headings]
    lines += [f"{pair.label}: {pair.value}" for pair in content.pairs]
    lines += [value.text for value in content.values]
    for table in content.tables:
        if table.caption:
            lines.append(f"Table: {table.caption}")
        lines.append(" | ".join(table.headers))
        for row in table.rows[:TABLE_ROWS]:
            lines.append(" | ".join(row.values))
        if len(table.rows) > TABLE_ROWS:
            lines.append(f"(... {len(table.rows) - TABLE_ROWS} more rows)")
    # And the page's own text, in order, in whatever room is left (2026-11-14):
    # a confirmation's order number or a shop's price is often a plain
    # paragraph, in none of the parts above, and the model could not answer
    # with what it was never shown (EVALUATION.md, 2026-11-13h and -14a).
    text = "\n".join(line for line in lines if line.strip())
    if content.text:
        text = (text + "\n\n" if text else "") + "All the text, in order:\n" + content.text
    if len(text) <= limit:
        return text
    about = about_the_goal(content, goal or "", min(ABOUT_CHARS, limit // 2)) if goal else ""
    if about:
        lead = "Parts of the page about the goal:\n" + about + "\n\nThe page from the top:\n"
        return lead + text[:max(0, limit - len(lead))] + "\n(... the rest is cut)"
    return text[:limit] + "\n(... the rest is cut)"


# --- what runs by itself, and what stops (2026-11-14) --------------------------

#: A box for something about the person: theirs to type, never the model's to
#: make up, and asked for even when the goal gave it.
PERSONAL = re.compile(
    r"\b(name|e-?mail|phone|mobile|cell|contact|address|city|town|post ?code|postal|zip|"
    r"cnic|nic|passport|birth|dob|age|gender|user ?name|login|password|pin|card|cvv|iban|"
    r"account)\b", re.IGNORECASE)
#: A search form that sends its words in the address (2026-11-27): its address,
#: the name of its words box, and its hidden fields. None when the page has none.
SEARCH_FORM_JS = r"""() => {
  const named = /^(q|query|search|s|k|keyword|keywords|term|search_query|searchword|text|qs)$/i;
  for (const f of document.forms) {
    if ((f.getAttribute('method') || 'get').toLowerCase() !== 'get') continue;
    const box = [...f.querySelectorAll('input')].find(i =>
      ['search', 'text', ''].includes((i.getAttribute('type') || '').toLowerCase())
      && i.name && named.test(i.name));
    if (!box) continue;
    const hidden = [...f.querySelectorAll('input[type=hidden]')]
      .filter(h => h.name).map(h => [h.name, h.value]);
    return {action: f.getAttribute('action') || '', name: box.name, hidden};
  }
  return null;
}"""
#: A press that only closes what is on top (2026-11-27), and how many a run.
CLOSE_WORDS = re.compile(
    r"^\s*(close|close (this )?(dialog|popup|pop-up|window|ad|banner|notice)|dismiss|"
    r"no,? thanks|no thank you|not now|maybe later|skip|×|✕|✖|x)\s*[.!]?\s*$", re.IGNORECASE)
MOST_CLOSES = 2
#: A press that says yes for the person: cookies, notifications, a newsletter.
#: Theirs to choose, so asked (`voice.ASK_COOKIES` is the written plans' way).
CONSENT_WORDS = re.compile(
    r"\b(accept|allow|agree|consent|i understand|opt in|notify me|subscribe)\b", re.IGNORECASE)
#: A way of paying a page offers (2026-11-16). Not "pay now" or "place order":
#: those are the press that finishes, not a way to pay.
PAYMENT_METHOD = re.compile(
    r"(cash on delivery|cash on delievery|\bcod\b|pay (online|by card|with card|on delivery|"
    r"at the door|later)|credit card|debit card|card payment|bank transfer|easypaisa|"
    r"jazz ?cash|wallet|raast|safepay|^\s*cash\s*$|^\s*card\s*$)", re.IGNORECASE)
#: A press that shows a page's other ways to pay (2026-11-28, Readings' "Change").
CHANGE_WAY_WORDS = re.compile(
    r"^\s*(change|change (payment|method|payment method)|other (payment )?(ways|methods|"
    r"options)|more (payment )?options|select (a )?payment method|choose (a )?payment "
    r"method)\s*$", re.IGNORECASE)
#: The press that places an order (2026-11-28).
ORDER_PRESS = re.compile(r"\b(place|confirm|complete|submit)\s+(my\s+|your\s+|the\s+)?order\b"
                         r"|\border now\b", re.IGNORECASE)
#: Roles that are a choice among ways, not a button that finishes.
METHOD_ROLES = {"radio", "checkbox", "option", "tab", "menuitemradio"}


def is_payment_method(element: Element) -> bool:
    """Whether an element is one of the ways of paying a page offers."""
    return bool(PAYMENT_METHOD.search(element.label or "")) and (
        element.role in METHOD_ROLES or element.role in ("button", "link"))


def names_a_method(goal: str) -> bool:
    """Whether the goal already says how to pay: "cash on delivery", "by card"."""
    return bool(PAYMENT_METHOD.search(goal) or re.search(r"\b(cash|card|online)\b", goal, re.I))


#: A floating button for a help chat (2026-11-14). Perception marks one as an
#: overlay when it is all that is on top of a page still loading, and under
#: "dismiss the overlay first" the model's first move on Readings, in the real
#: window, was "Click Open help chat" (EVALUATION.md, 2026-11-14c). It is not
#: in the way of anything, and is never offered.
WIDGET_WORDS = re.compile(
    r"\b(chat|help ?desk|live help|whatsapp|messenger|feedback|support)\b", re.IGNORECASE)

#: Moves in a row that got nowhere before the run stops (Raham, 2026-11-14:
#: "no page change for 3 moves: stop and offer a helper").
STALL_LIMIT = 3
#: The same press, chosen again after it has twice been made: the third is not
#: made, unless each of the first two led somewhere new (a calendar's "Next").
REPEAT_LIMIT = 2
#: How many times one run goes back from a page where the model could name
#: nothing (2026-11-19, PakWheels' launch countdown).
MOST_BACKS = 2
#: The longest one choice may take, every provider and retry included.
DECIDE_BUDGET_S = 45.0
#: The longest the read-back's sentence is waited for.
READ_BACK_BUDGET_S = 10.0


def without_widgets(elements: list[Element]) -> list[Element]:
    """`elements` without help-chat buttons; and, when one of those was all
    that was "covering" the page, with nothing behind an overlay any more."""
    widgets = {id(e) for e in elements if e.overlay and WIDGET_WORDS.search(e.label or "")}
    if not widgets:
        return elements
    rest = [e for e in elements if id(e) not in widgets]
    if any(e.overlay for e in rest):
        return rest
    return [replace(e, occluded=False) if e.occluded else e for e in rest]


def page_signature(elements: list[Element]) -> frozenset:
    """What tells one state of a page from another, for noticing a move that
    led nowhere: every element's role, words and place in the page's layers.
    Not positions, which a sliding banner changes by itself, nor values."""
    return frozenset((e.role, e.label, e.qualifier, e.panel, e.overlay) for e in elements)


def page_values(elements: list[Element]) -> frozenset:
    """What the page's boxes hold, by box: kept apart from `page_signature`,
    since a value alone never makes a page another page (a search box keeps
    what was typed), but a value never held before is a move that got on."""
    return frozenset((e.role, e.label, e.value) for e in elements if e.value)


def _said_in(value: str, text: str) -> bool:
    plain = lambda words: " ".join(str(words).lower().split())  # noqa: E731
    return bool(plain(value)) and plain(value) in plain(text)


#: Between the values of an answer that has several (2026-11-21).
ANSWER_SEPARATOR = " | "


def answer_parts(said: str) -> list[str]:
    """The values of an answer: one, or several the page lists that all answer
    the goal (FCCU's three application rounds, 2026-11-21), each word for word."""
    return [part.strip() for part in (said or "").split(ANSWER_SEPARATOR.strip()) if part.strip()]


def answer_finding(label: str, said: str) -> Finding:
    parts = answer_parts(said)
    return Finding(label=label, value=voice.found(parts), values=parts)


# --- an answer under the page's own name for it (2026-11-22) ---------------------
#
# FCCU's timeline has, for each month, a deadline to apply, a test and a merit
# list: "Dec 10, 2026" alone does not say which. The model may give a value as
# "<the page's name for it>: <value>", and that name must be on the page right
# before the value, in its text, its table row, or as its label.

#: Between the page's name for a value and the value: a colon, a tab, a
#: count ("ACSB: 125 Rs.7600"), never another value with its own name.
LABEL_GAP = 16
#: Between a name and its value in an answer.
LABEL_MARK = ": "


def _beside(content: Content, label: str, value: str) -> bool:
    """Whether the page puts `label` right before `value`."""
    for pair in content.pairs:
        if label in pair.label and value in pair.value:
            return True
    for table in content.tables:
        headers = list(table.headers)
        for row in [headers, *[list(r.values) for r in table.rows]]:
            for i, cell in enumerate(row):
                if label in cell:
                    after = cell[cell.find(label) + len(label):]
                    # In the same cell, right after it; or in the next cell.
                    if (value in after and after.find(value) <= LABEL_GAP) or (
                            i + 1 < len(row) and value in row[i + 1]):
                        return True
                # Under it, as the column's heading.
                if value in cell and i < len(headers) and label in headers[i]:
                    return True
    text, name, said = _tight(content.text or ""), _tight(label), _tight(value)
    start = text.find(name)
    while start != -1:
        end = start + len(name)
        at = text.find(said, end)
        if at != -1 and at - end <= LABEL_GAP:
            return True
        start = text.find(name, start + 1)
    return False


def tie(content: Content | None, part: str) -> tuple[str | None, str] | None:
    """One part of an answer as (the page's name for it, the value), or (None,
    the value) when it gives no name; None when the page does not say it: the
    value is not there word for word, or the name given is not right before it."""
    part = " ".join((part or "").split())
    if content is None or not part:
        return None
    label, mark, value = part.rpartition(LABEL_MARK)
    if mark and label.strip() and value.strip():
        if content.shows(value) and _beside(content, label.strip(), value.strip()):
            return label.strip(), value.strip()
        # A value whose own words hold a colon, said whole by the page.
        if content.shows(part) and not content.shows(value):
            return None, part
        return None
    return (None, part) if content.shows(part) else None


def answer_values(said: str) -> list[str]:
    """The values of an answer without the page's names for them."""
    return [part.rpartition(LABEL_MARK)[2].strip() if LABEL_MARK in part else part
            for part in answer_parts(said)]


def name_of(content: Content | None, value: str) -> str | None:
    """The page's own name for a value the model gave bare (2026-11-22): the
    cell before it in the one table row whose cell is exactly the value (or,
    with none before it, its column's heading), or the label of the one pair
    whose value it is. None when it is in no such place, or in several: a
    name is never guessed, and a value in two rows could be either."""
    if content is None:
        return None
    said = _tight(value)
    names: list[str] = []
    for pair in content.pairs:
        if _tight(pair.value) == said and pair.label.strip():
            names.append(pair.label.strip())
    for table in content.tables:
        for row in table.rows:
            cells = list(row.values)
            for i, cell in enumerate(cells):
                if _tight(cell) != said:
                    continue
                before = [c.strip() for c in cells[:i] if c.strip()]
                heading = table.headers[i].strip() if i < len(table.headers) else ""
                if before:
                    names.append(before[-1])
                elif heading:
                    names.append(heading)
    return names[0] if len(names) == 1 else None


#: An amount of money in a sentence: "Rs.2295", "Rs 29,000", "PKR 1,450".
_AMOUNT_IN_SENTENCE = re.compile(r"(?:rs\.?|pkr|\$|usd)\s?\d[\d,]*(?:\.\d+)?", re.IGNORECASE)


def answer_sentence(value: str, sentence: str | None, goal: str,
                    page: str = "", evidence: str = "") -> str | None:
    """The model's one sentence giving the answer, if it can be trusted with
    it: it holds the value exactly as the page says it, is one short sentence,
    and has no number in it that is neither in the value, nor in the goal, nor
    on the page itself (`page`, 2026-11-25: OLX's "Lenovo ThinkPad Core i5 ...
    Rs 29,000" was dropped for its "5", and the answer said only "Rs 29,000",
    not what it was the price of) — so a figure the page does not show cannot
    ride in on it. None otherwise, and the answer is then shown by itself."""
    words = " ".join((sentence or "").split())
    # The values, without the page's names for them (2026-11-22): a sentence
    # says "Dec 10, 2026", not "Deadline for Dec applications: Dec 10, 2026".
    parts = answer_values(value) or [value]
    # A comparison names the choice and what it was compared with (2026-11-26,
    # live PakWheels: a right sentence of 250 characters was dropped).
    longest = 160 + 40 * (len(parts) - 1) + (140 if evidence else 0)
    if (not words or any(part not in words for part in parts) or len(words) > longest
            or "http" in words.lower()):
        return None
    # `evidence`: a comparison's options, each value checked on the page it was
    # read from (2026-11-26): their amounts may be named beside the answer.
    allowed = " ".join(answer_parts(value)) + " " + goal + " " + evidence
    # "Rs 65,000" is one amount, 65000, not 65 and 000 (2026-11-27: every
    # comparison sentence naming an amount with a comma beside the choice
    # was dropped).
    allowed = re.sub(r"(?<=\d),(?=\d)", "", allowed)
    shown = set(re.findall(r"\d[\d,.]*\d|\d", page or ""))
    # But never another amount of money (2026-11-25, live Readings: "Rs.2065,
    # down from Rs.2295" put the crossed-out price beside the price): an amount
    # rides in only when it is the value's or the goal's own.
    if any(re.sub(r"[^\d]", "", m.group(0)) not in re.sub(r"[^\d ]", " ", allowed).split()
           for m in _AMOUNT_IN_SENTENCE.finditer(words)
           if not any(m.group(0) in part or part in m.group(0) for part in parts)):
        return None
    rest = words
    for part in sorted(parts, key=len, reverse=True):
        rest = rest.replace(part, " ")
    # One sentence: no full stop but the last, the value's own aside.
    if any(mark in rest.rstrip(".!? ") for mark in (". ", "! ", "? ")):
        return None
    if any(number not in allowed and number.replace(",", "") not in allowed
           and number not in shown
           for number in re.findall(r"\d[\d,.]*\d|\d", rest)):
        return None
    return words if words[-1] in ".!?" else words + "."


READ_BACK_PROMPT = """A person typed a goal for a website. Say back, in ONE \
short plain sentence, what you will do for them there. Start with "I'll" and \
name the website by the name you are given. At most 20 words. No web address, \
no list of steps. If the goal orders, books, pays, registers or sends \
something, say so plainly.
Answer with action "answer", element_id 0, value that sentence, reasoning ""."""


async def restate(provider: Provider, goal: str, site: str) -> str | None:
    """The goal said back in one sentence — "I'll search Readings for Atomic
    Habits and tell you the price" — or None when no model gave a usable one
    in time: then the person's own words are read back (`voice.plain_read_back`)."""
    try:
        action = await asyncio.wait_for(provider.decide(
            READ_BACK_PROMPT, f"(No page is open yet. The website is called {site}.)",
            privacy.redact_goal(goal, privacy.kept_details())),
            READ_BACK_BUDGET_S)
    except (LLMError, asyncio.TimeoutError):
        return None
    words = " ".join((action.value or "").split())
    lowered = words.lower()
    if (action.action != "answer" or not words.startswith("I'll ") or len(words) > 170
            or "http" in lowered or "www." in lowered):
        return None
    return words


#: Words of a goal that say what to do or are filler, not what it is about.
GOAL_FILLER = {
    "order", "buy", "purchase", "book", "books", "reserve", "please", "get", "for", "the", "and",
    "with", "from", "ticket", "tickets", "online", "want", "need", "would", "like", "can", "you",
    "that", "this", "some", "any", "one", "cash", "delivery", "card", "pay", "payment", "register",
    "apply", "sign", "new", "find", "show", "give", "bus", "train", "flight", "seat", "seats",
    "shop", "store", "bookshop", "bookstore", "website", "site", "page", "them", "your", "into",
    "just", "tell", "make", "also", "have", "will", "when", "what", "which",
}


def goal_words(goal: str) -> list[str]:
    """What a goal is about: its longer words that are not filler."""
    return [w for w in re.findall(r"[a-z0-9]{4,}", (goal or "").lower()) if w not in GOAL_FILLER]


def goal_search(goal: str, site_words: "set[str] | frozenset[str]" = frozenset()) -> str:
    """What to search for, from the goal's own words (2026-11-25): the words it
    is about, in its own order and spelling, without filler, without what it
    asks ("price", "cheapest") and without the website's name. Empty when
    nothing is left."""
    keep = set(goal_words(goal)) - ASKING_WORDS - {w.lower() for w in site_words}
    return " ".join(w for w in re.findall(r"[A-Za-z0-9]{4,}", goal or "") if w.lower() in keep)


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


def goal_date(goal: str, shape: str = "", today=None) -> str | None:
    """The one exact date a goal names, written the way a box shows it (`shape`
    like "dd-MM-yyyy"), else as 2026-11-21. None when the goal names no date,
    or names one that has passed or is not in the calendar.

    One reader for every date (`details.find_day`): "21 November", "November
    21st 2027", "21 Nov", "tomorrow", "next Friday", "21/11", "2026-11-21".
    A year in the goal is kept (B1, 2026-11-18: "5 January 2028" was typed as
    2027); with no year it is the next time that day comes. Worked out from
    today's date before anything is typed, and never a day that has gone."""
    import datetime

    from backend.orchestrator.details import find_day

    today = today or datetime.date.today()
    when, _ = find_day(goal or "", today)
    if when is None or when < today:
        return None
    sep = next((c for c in shape if c in "-/."), "-")
    lowered = shape.lower()
    if lowered.startswith("dd"):
        return f"{when.day:02d}{sep}{when.month:02d}{sep}{when.year}"
    if lowered.startswith("mm"):
        return f"{when.month:02d}{sep}{when.day:02d}{sep}{when.year}"
    if lowered.startswith("yy"):
        return f"{when.year}{sep}{when.month:02d}{sep}{when.day:02d}"
    return when.isoformat()


def cards_about(cards: "list[cardlib.Card]", goal: str, site_words: set[str]
                ) -> "list[cardlib.Card]":
    """The cards that are about what the goal asks for, the ones that say the
    most of its words first. The website's own name is no topic (B5): "an
    alchemist book on Readings" is about "alchemist", and "(Readings Classics)"
    says nothing about it. No topic word in the goal means no card is about it."""
    # What is asked about it is not what it is: "price" matched every card
    # whose text says "Our Price" (Readings, 2026-11-20: "Watch Hollow" among
    # twelve cards for "The Alchemist").
    words = [w for w in goal_words(goal) if w not in site_words and w not in ASKING_WORDS]
    if not words:
        return []

    def score(card: "cardlib.Card") -> int:
        return sum(w in _plain(card.name) for w in words)

    about = [c for c in cards if score(c) > 0]
    if not about:
        return []
    # One shared word is not "about" it when another card says much more of the
    # goal (2026-11-18, live: "Gitanjali Song Offerings" also offered "The Song Of
    # Achilles"). And the same book shown twice by two strips of one page is one
    # card.
    best = max(score(c) for c in about)
    floor = 1 if best <= 1 else max(2, (best + 1) // 2)
    seen: set[tuple[str, str]] = set()
    kept: list[cardlib.Card] = []
    # Among equals, the one with least else in its name first: "The Alchemist"
    # before "The Alchemist (The 25th Anniversary Eddition)" (2026-11-20, live).
    def extra(card: "cardlib.Card") -> int:
        return sum(1 for w in _plain(card.name).split() if w not in words)

    for card in sorted(about, key=lambda c: (-score(c), extra(c))):
        key = (_plain(card.name), _plain(card.price or ""))
        if score(card) >= floor and key not in seen:
            seen.add(key)
            kept.append(card)
    return kept


#: Words of a goal that ask about a thing, not name it (2026-11-22).
ASKING_WORDS = frozenset({"price", "prices", "cost", "costs", "rate", "rates", "cheapest", "much", "fee", "fees", "buy", "order", "available", "stock"})


#: A goal that asks what something costs: only then is a price answer held to
#: standing next to what the goal names (2026-11-22).
PRICE_ASKED = re.compile(r"\b(price|prices|cost|costs|rate|rates|cheapest|fee|fees|how much)\b",
                         re.IGNORECASE)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w ]+", " ", (text or "").lower()).split())


def _near_the_goal(text: str, said: str, wanted: set[str], reach: int = 160) -> bool:
    """Whether every price in an answer stands within `reach` characters of a
    word the goal names its item by, on the page (2026-11-22). No such words in
    the goal: nothing to hold it to."""
    if not wanted:
        return True
    plain = text.lower()
    for match in _OPTION_PRICE.finditer(said):
        price = match.group(0).lower()
        spots = [i for i in range(len(plain)) if plain.startswith(price, i)][:20]
        if not spots:
            continue  # not on the page at all: the word-for-word check says so
        if not any(any(w in plain[max(0, i - reach):i + len(price) + reach] for w in wanted)
                   for i in spots):
            return False
    return True


#: A page that says it is not there (C2, 2026-11-22).
NOT_FOUND = re.compile(r"\b(page not found|404|not found|page (?:does not|doesn't) exist|"
                       r"no longer available)\b", re.IGNORECASE)


def _not_found(content: "Content") -> bool:
    """Whether the page is a "Page not found": by its title or its first
    heading, never by a sentence somewhere in its text."""
    heads = [getattr(content, "title", "") or ""] + [h.text for h in content.headings[:2]]
    return any(NOT_FOUND.search(h or "") for h in heads)


#: An address that is a picture (W3).
PICTURE_ADDRESS = re.compile(r"\.(jpe?g|png|gif|webp|bmp)(\?|#|$)", re.IGNORECASE)


async def _opens_a_picture(page, elements: list[Element], element: Element) -> bool:
    """Whether a link's address is a picture, or it opens one in a box."""
    try:
        href = await resolve(page, elements, element.id).evaluate(
            "e => { const a = e.closest('a') || e; return a.getAttribute('href') || ''; }",
            timeout=1500)
    except Exception:  # noqa: BLE001 - cannot tell: as before
        return False
    return bool(PICTURE_ADDRESS.search(href or ""))


#: Roles a choice the page offers may have when it is not radios or a list.
_NAMED_ROLES = {"button", "link", "tab", "menuitem", "menuitemradio", "radio", "option"}
#: Words of a press that moves on, not an option to choose between.
_NOT_AN_OPTION = re.compile(
    r"\b(add to (cart|bag|basket)|buy now|checkout|check out|place order|pay|continue|next|"
    r"proceed|confirm|submit|home|log ?in|sign (in|up)|register|search|back|close|cancel)\b",
    re.IGNORECASE)


def goal_item(goal: str) -> str | None:
    """What the goal orders, by its words (2026-11-28): "Order The Alchemist by
    Paulo Coelho from Readings" is "The Alchemist"."""
    text = re.sub(r"^\s*(please\s+)?(sign in,?\s+(and\s+)?then\s+)?(order|buy|get|purchase)"
                  r"\s+(me\s+)?(a\s+|an\s+|one\s+)?", "", goal or "", flags=re.IGNORECASE)
    text = re.split(r"\s+(by|from|on|at|for|with|and pay|pay)\s+", text, maxsplit=1,
                    flags=re.IGNORECASE)[0]
    text = " ".join(text.split()).strip(" .,")
    return text if 0 < len(text) <= 60 else None


def item_words(goal: str) -> set[str]:
    """The words a goal names its item by: not the asking words, not the
    author after "by", not how it is paid (2026-11-28)."""
    words = set(goal_words(goal)) - ASKING_WORDS
    author = compare._BY_AUTHOR.search(goal or "")
    if author:
        named = {w.lower().strip(".'") for w in author.group(1).split()}
        if not named & compare._NOT_AN_AUTHOR:
            words -= named
    return {w for w in words if not contract.payment_way(w) and w not in {
        "pay", "credit", "debit", "card", "cash", "delivery", "bank", "transfer"}}


def best_name(names: list[str], wanted: set[str]) -> str:
    """The name that shares the most of `wanted`: at least two words, or the
    only one when the item has one word ("The Alchemist")."""
    need = 2 if len(wanted) >= 2 else 1
    ranked = sorted(((len(set(goal_words(n)) & wanted), -i, n) for i, n in enumerate(names)
                     if n and n.strip()), reverse=True)
    return ranked[0][2] if ranked and ranked[0][0] >= need else ""


def _named_choices(question: str, elements: list[Element]) -> list[Element]:
    """The page's own buttons a question names, one per option, in the page's
    order (2026-11-28, live Readings: "Paperback at Rs.1046 and Hardback at
    Rs.184; which format?" were buttons, and the question was refused). A
    button counts when its words, before any price, stand in the question."""
    said = f" {_plain(question)} "
    found: list[Element] = []
    for element in elements:
        if element.role not in _NAMED_ROLES:
            continue
        label = _without_icons(element.label or "").strip()
        head = _plain(re.split(r"(?:rs\.?|pkr|\$|£|€)\s?\d|\d", label, maxsplit=1,
                             flags=re.IGNORECASE)[0])
        if len(head) < 3 or len(head.split()) > 6 or _NOT_AN_OPTION.search(label):
            continue
        # Who it is by is not an option (2026-11-29, T2: "The Alchemist by
        # Paulo Coelho" offered the author's link).
        if f" by {head} " in said:
            continue
        named = f" {head} " in said
        # "The Alchemist (Translation)" is named by "The Alchemist … a
        # translation": the words before the brackets, and those inside.
        bracket = re.match(r"^(.+?)\s*\((.+)\)\s*$", label)
        if not named and bracket:
            base, extra = _plain(bracket.group(1)), _plain(bracket.group(2))
            named = (len(base) >= 3 and f" {base} " in said
                     and all(f" {w} " in said for w in extra.split()))
        if named and head not in {_plain(e.label) for e in found}:
            found.append(element)
    # One kind only (2026-11-28, live Readings: "which edition … the payment list
    # only shows 'Cash On Delivery'" put the cash radio among the books): a way
    # to pay only when the question is about paying, and the largest group by
    # role, the first found's on a tie.
    if not re.search(r"\b(pay|paying|payment)\b.*\?|\bhow (do|would|should) (you|i) pay\b",
                     question or "", re.IGNORECASE):
        found = [e for e in found if not is_payment_method(e)]
    if found:
        roles = [e.role for e in found]
        kind = max(dict.fromkeys(roles), key=roles.count)
        found = [e for e in found if e.role == kind]
    return found[:MOST_OPTIONS] if len(found) >= 2 else []


def _radio_choices(choice: "_Choice", elements: list[Element]) -> list[Element]:
    """The radio buttons an ask is about, one per choice in the page's order,
    or none (2026-11-22).

    Only an open dialog's own when something is on top of the page (the day
    radios behind Pakistan Railways' class dialog are not the question). One
    group by the page's `name`: the one the model asked about when it named a
    radio, else the only group of two or more, else the group the question
    names most, when one does."""
    radios = [e for e in elements if e.role == "radio" and _without_icons(e.label).strip()]
    if any(e.overlay for e in elements):
        radios = [e for e in radios if e.overlay]
    groups: dict[str, list[Element]] = {}
    for radio in radios:
        group = groups.setdefault(radio.name or "", [])
        if _plain(radio.label) not in {_plain(e.label) for e in group}:
            group.append(radio)
    groups = {name: group for name, group in groups.items() if len(group) >= 2}
    if not groups:
        return []
    asked = choice.element
    if asked is not None and asked.role == "radio" and (asked.name or "") in groups:
        return groups[asked.name or ""][:MOST_OPTIONS]
    if len(groups) == 1:
        return next(iter(groups.values()))[:MOST_OPTIONS]
    said = set(_plain(choice.action.reasoning or "").split())

    def named(group: list[Element]) -> int:
        return sum(1 for e in group if set(_plain(e.label).split()) & said - {"the", "a", "or"})

    ranked = sorted(groups.values(), key=named, reverse=True)
    if named(ranked[0]) >= 2 and named(ranked[0]) > named(ranked[1]):
        return ranked[0][:MOST_OPTIONS]
    return []


#: An amount in an option's words: "Economy (Seat) Rs.5600.0".
_OPTION_PRICE = re.compile(r"(?:\bRs\.?|\bPKR)\s?\d[\d,]*(?:\.\d+)?", re.IGNORECASE)
#: What a question asks for: "Which class would you like?" asks for a class.
_ASKED_FOR = re.compile(r"\bwhich\s+(.+?)\s+(?:would|do|does|should|shall|will|can|is|"
                        r"are|to|for|on|in)\b", re.IGNORECASE)


def _radio_facts(question: str, chosen: str) -> list[Detail]:
    """What a radio choice tells the card (2026-11-22): the thing asked for,
    named as the question names it ("Class: Economy (Seat)"), and its price
    apart when the option states one ("Price: Rs.5600.0"). Before, the whole
    question was the name, "Which class would you like", and the ticket took
    the class for the train and kept the train's own fare as the total."""
    asked = _ASKED_FOR.search(question or "")
    label = (asked.group(1).strip().capitalize()
             if asked and len(asked.group(1).split()) <= 3 else
             voice.short_name((question or "").rstrip("? ")) or voice.FACT_CHOSEN)
    # A class chosen under a question that does not say "class" ("Economy is
    # sold out on this train; only AC Lower is open: that one?") is still the
    # class (2026-11-28 live): the final check takes the person's answer for
    # the goal's "economy" only under a class's name.
    if contract.names_class(chosen) and not contract.is_class_label(label):
        label = voice.FACT_CLASS
    price = _OPTION_PRICE.search(chosen)
    if price is None:
        return [Detail(label=label, value=chosen)]
    name = (chosen[:price.start()] + chosen[price.end():]).strip(" -·,:")
    return [Detail(label=label, value=name or chosen),
            Detail(label=voice.FACT_PRICE, value=price.group(0))]


def _question_alone(reasoning: str | None) -> str:
    """The model's question without the list of options after its colon,
    which the buttons already give: "Which class would you like: Economy
    Rs.5600, ..., or AC Business Rs.14600?" is "Which class would you like?"."""
    question = (reasoning or "").strip()
    if not question.endswith("?"):
        return voice.WHICH_ONE
    head = question.split(":", 1)[0].strip()
    return f"{head}?" if head and head != question else question


def _control_for(card: "cardlib.Card", elements: list[Element]) -> Element | None:
    """The element a card is pressed by: a link or button whose words are the
    card's control text, the nearest to where the page had it."""
    wanted = _plain(card.link_text or card.name)
    if not wanted:
        return None
    candidates = [e for e in elements if e.role in ("link", "button")
                  and _plain(_without_icons(e.label))
                  and (wanted in _plain(_without_icons(e.label))
                       or _plain(_without_icons(e.label)) in wanted)]
    if not candidates:
        return None
    if card.link_rect is None or len(candidates) == 1:
        return candidates[0]
    cx = card.link_rect[0] + card.link_rect[2] / 2
    cy = card.link_rect[1] + card.link_rect[3] / 2

    def distance(element: Element) -> float:
        if element.rect is None:
            return float("inf")
        x, y, w, h = element.rect
        return abs(x + w / 2 - cx) + abs(y + h / 2 - cy)

    return min(candidates, key=distance)


#: A press that sends a form on, by its words (B4, 2026-11-18).
SENDS_FORM = re.compile(
    r"\b(submit|register|sign ?up|create( an| my)? account|continue|next|place order|send|apply|"
    r"confirm|checkout|check out|proceed|save)\b", re.IGNORECASE)

#: The required boxes of a button's form that are still empty, by their labels.
_EMPTY_REQUIRED_JS = """e => {
  const form = e.closest('form');
  if (!form) return [];
  const seen = x => { const r = x.getBoundingClientRect(), s = getComputedStyle(x);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const name = x => ((x.labels && x.labels[0] ? x.labels[0].innerText : '')
    || x.getAttribute('aria-label') || x.placeholder || x.name || x.type || '')
    .replace(/\\s+/g, ' ').trim().slice(0, 40);
  const out = [];
  for (const x of form.querySelectorAll('input, select, textarea')) {
    if (['hidden', 'submit', 'button', 'image', 'reset'].includes(x.type) || x.disabled) continue;
    if (!(x.required || x.getAttribute('aria-required') === 'true') || !seen(x)) continue;
    let empty;
    if (x.type === 'checkbox') empty = !x.checked;
    else if (x.type === 'radio') empty = !form.querySelector('input[type=radio][name="' + CSS.escape(x.name) + '"]:checked');
    else empty = !(x.value || '').trim();
    if (empty) out.push(name(x));
  }
  return [...new Set(out)].slice(0, 8);
}"""


async def empty_required_boxes(locator) -> list[str]:
    """The required boxes still empty in the form this button belongs to, by
    their labels; empty when it is in no form, or all are filled (B4)."""
    try:
        return list(await locator.evaluate(_EMPTY_REQUIRED_JS, timeout=3000) or [])
    except Exception:  # noqa: BLE001 - a page that will not say: the page's own check decides
        return []


class OpenGoalPlanner(LLMPlanner):
    """The model on a goal with no plan: acts, or answers from the page.

    `answer` is the finding the run ends with; the loop shows it, rings it in
    the picture of the page, and checks the page still says it before closing
    (`loop.carry_out`). With `ask_answer` — the person asked to confirm every
    move — it is the answer only once they say it is what they wanted."""

    #: The model does not mark its own changes: a press whose words say it
    #: books, pays or submits is the loop's to stop (`loop.would_change`).
    marks_changes = False
    #: The run ends with an answer the page says, or not at all.
    must_answer = True
    #: A live page is read only once it has stopped arriving (`loop.settled`).
    waits_for_page = True
    #: What the loop says when two moves running did not work (2026-11-14), in
    #: place of the move's own words and the browser's: it stops and offers a
    #: helper, as when the planner notices it is going nowhere.
    no_progress = voice.AI_NO_PROGRESS

    def __init__(self, provider: Provider, task: Task, ask_answer: bool = True,
                 notes: str = "", recipes: "recipelib.RecipeStore | None" = None) -> None:
        super().__init__(provider, task)
        self._ask_answer = ask_answer
        #: What worked before on this goal and website (`recipes.py`, 2026-11-18):
        #: loaded when the page is attached, followed while the page matches.
        self._recipes = recipes
        self._recipe: list[recipelib.RecipeStep] = []
        self._recipe_at = 0
        self._recording: list[recipelib.RecipeStep] = []
        #: The item this run opened, named exactly as the goal names it, and
        #: whether it opened a variant of it instead (2026-11-24, R7): such a
        #: run keeps no recipe.
        self._recipe_entity: str | None = None
        self._recipe_unsafe = False
        self._start_url = ""
        #: Moves taken from the recipe in this run, with no model call.
        self.recipe_steps = 0
        #: How this website works, in a few plain lines (`data/catalogue.json`,
        #: 2026-11-18): written from live runs, given to the model with the goal.
        self.notes = notes
        self._content: Content | None = None
        self._proposed: str | None = None
        self._proposed_sentence: str | None = None
        self._proposed_named: list[tuple[str | None, str]] | None = None
        self._declined: str | None = None
        self.answer: Finding | None = None
        #: Each value of the answer under the page's own name for it, when the
        #: page named any (`_take_answer`, 2026-11-22): the closing screen's list.
        self.answer_findings: list[Finding] | None = None
        #: The answer in one sentence, when the model gave one that holds
        #: (`answer_sentence`): the closing screen's explanation.
        self.answer_sentence: str | None = None
        #: Which provider worked out the last move: shown to the person.
        self.worked_out_by: str | None = None
        #: A comparison's options, by name (2026-11-26), each with the facts a
        #: page showed for it; and every value kept, which the closing check
        #: accepts though the last page no longer shows it.
        self.options: dict[str, dict[str, str]] = {}
        self.remembered: set[str] = set()
        #: Every (name, price) a results page listed for it, uncapped, for the
        #: comparison settled by code; and the results pages already scrolled.
        self._listed: list[tuple[str, str]] = []
        self._scrolled: set[str] = set()
        #: Pop-ups closed by code this run (`_closer`).
        self._closed = 0
        #: The words last typed into a search box, and whether they were sent
        #: by the search form's own address (`_search_by_address`).
        self._last_search: str | None = None
        self._searched_by_address = False
        # Noticing a run that is going nowhere (2026-11-14).
        self._seen: set[frozenset] = set()
        # The page with what its boxes hold, for a choice from a list, which
        # changes a value and nothing a signature holds (2026-11-28).
        self._held_seen: set[tuple[frozenset, frozenset]] = set()
        self._held_before: frozenset = frozenset()
        self._before: frozenset | None = None
        self._made: tuple[str, str, str] | None = None
        #: The move before this turn's page, kept past `_weigh` (R16).
        self._last_made: tuple[str, str, str] | None = None
        self._typed: set[tuple[frozenset, tuple[str, str, str]]] = set()
        self._led: dict[tuple[str, str, str], list[bool]] = {}
        self._stalled = 0
        self._chosen: Counter = Counter()
        self._opened = False
        self._was_on_top = False
        # Which way to pay, when the page offers several (2026-11-16): asked once.
        self._method_asked = False
        self._method_options: dict[str, Element] = {}
        self._method_chosen: Element | None = None
        #: Pakistan Railways' ways to pay (2026-11-28, `rail_checkout`): asked
        #: once, by their buttons' ids; the one chosen, to press; and whether
        #: it was pressed and taken.
        self._rail_ways: dict[str, rail_checkout.Way] = {}
        self._rail_asked = False
        self._rail_way: rail_checkout.Way | None = None
        self._rail_way_taken = False
        # The class dialog by code (2026-11-29, `rail_checkout.class_dialog`).
        self._rail_classes: dict[str, rail_checkout.SeatClass] = {}
        self._rail_class: rail_checkout.SeatClass | None = None
        self._rail_class_asked = False
        self._rail_class_done: str | None = None
        self._rail_confirms = 0
        #: A booking asks the website first whether the person is signed in
        #: (2026-11-30, Raham: sign in first, then the search, once).
        self._rail_sign_in_asked = False
        # An unpaid order in the way (2026-11-29): None, "open" (its list is
        # being opened), "asked", "cancel" (the person said to); at most once.
        self._rail_unpaid: str | None = None
        self._rail_resume: str | None = None
        self._rail_orders: dict[str, rail_checkout.UnpaidOrder] = {}
        self._rail_to_cancel: rail_checkout.UnpaidOrder | None = None
        self._rail_cancelled = 0
        #: The way to pay the person chose when the goal's could not be found
        #: (2026-11-28); and whether the page's "Change" was pressed to look.
        self._way_by_person: str | None = None
        self._way_looked = False
        #: What the final check gave back to put right (2026-11-28): the way
        #: to pay the goal names, and a cart holding more than was asked.
        self._way_due: str | None = None
        self._cart_fix_due = False
        # "Which one?" (2026-11-17), the one-item rule and the cart check.
        self.page = None
        self._asked_which = False
        #: The address whose page was scrolled to load all of it (B4).
        self._scrolled_page = ""
        #: Times a form was held back for an empty required box (B4).
        self._form_checks = 0
        #: The address a search box was typed into, until something is pressed
        #: or the page moves on (2026-11-22, BUGS.md O4): an answer read then is
        #: read off suggestions, not results.
        self._unsent_search: str | None = None
        #: The words last searched for, to tell its results from a page that
        #: is not them (2026-11-25).
        self._query: str | None = None
        #: The address the search was typed on and what it listed then
        #: (2026-11-25, the second review): a listing from before the search
        #: is not its results.
        self._query_typed_on: str | None = None
        self._query_links: list[str] = []
        #: A price list's edition opened on its own page, once (2026-11-22).
        self._own_page_opened = False
        #: What is being ordered, as its own page named it (2026-11-22).
        self.item_name: str | None = None
        #: Links that led to "Page not found", by their words (C2).
        self._broken: set[str] = set()
        #: Times an ask with nothing to choose between was sent back (2026-11-18).
        self._ask_retries = 0
        #: Times the model was told the person's choice is already ticked
        #: (2026-11-25): its own count, so other refused asks earlier in the
        #: run do not spend it (live Railways: the class was asked twice).
        self._reask_refused = 0
        #: Pages gone back from, and whether the last choice found nothing on
        #: the page to name (2026-11-19).
        self._backs = 0
        #: Addresses from the site notes opened this run (2026-11-21).
        self._opened_addresses: set[str] = set()
        self._nowhere = False
        self._card_options: dict[str, cardlib.Card] = {}
        self._card_chosen: cardlib.Card | None = None
        #: The name of the card the person chose ("Which one?"), kept to the
        #: end: the answer is about it (2026-11-20: a price was shown under
        #: "What I found", with nothing to say what it was the price of).
        self._chose_name: str | None = None
        #: What the person chose so far, said to the model (2026-11-28).
        self._person_chose: list[str] = []
        self._added = 0
        self._pending_add = False
        self._cart_asked = False
        self._cart_ok = False
        #: The one thing the person wants left in the cart, after "Keep only"
        #: (2026-11-28); told to the model next turn; times told.
        self._cart_only: str | None = None
        self._cart_only_fresh = False
        self._cart_only_told = 0
        self._new_facts: list[Detail] = []
        # A choice the site offers, asked of the person (2026-11-17).
        self._site_options: dict[str, str] = {}
        self._site_question: str = ""
        self._site_element: Element | None = None
        self._site_chosen: tuple[Element, str] | None = None
        #: The page's own buttons a question named, by option id, and the one
        #: the person chose, pressed next (2026-11-28).
        self._named_options: dict[str, Element] = {}
        self._named_chosen: Element | None = None
        #: What the person chose among a set of radio buttons, by the set's
        #: words: the same set is not asked twice (Pakistan Railways, 2026-11-22).
        self._radios_chosen: dict[frozenset[str], str] = {}
        # A site's own list the person answered, by its options (R21, 2026-11-25:
        # after the sign-in Pakistan Railways started over and the stations
        # were asked again): the same list again is answered with their choice.
        self._lists_chosen: dict[frozenset[str], str] = {}
        # Which of the person's kept addresses, phones…, or a new one (2026-11-18).
        self._detail_element: tuple[str, str] | None = None
        self._detail_options: dict[str, str] = {}
        self._detail_pick: str | None = None
        #: The person chose "A new address": this order's name, phone and
        #: address are typed for it alone.
        self._new_recipient = False

    @property
    def replayed_steps(self) -> int:
        """What `task.completed.replayed` reads off any planner."""
        return self.recipe_steps

    def attach(self, page) -> None:
        """The page, for what only the page can say: the cards of a list and
        what a cart holds (`cards.py`). Called by the loop."""
        self.page = page
        self._start_url = page.url if page is not None else ""
        if self._recipes is not None and not self._recipe:
            self._recipe = self._recipes.find(self._task.goal, self._start_url)
            if self._recipe:
                log.info("recipe: %d moves kept from a run that worked", len(self._recipe))

    # --- what the task is, as the model read it (2026-11-26) ----------------

    def _doing(self) -> bool:
        """Whether this task changes something the person asked for: the
        goal's reading when there is one (`task_spec.py`), its words if not."""
        return task_spec.doing(self._task.spec, self._task.goal)

    def _compares(self) -> bool:
        spec = self._task.spec
        return spec is not None and spec.compares and not spec.doing

    def _system(self) -> str:
        """The planner's instructions, with the task as it was read."""
        rules = OPEN_GOAL_RULES
        spec = self._task.spec
        if self._compares():
            for sentence in _ONE_ANSWER_RULES:
                rules = rules.replace(sentence, "")
            rules += COMPARE_RULES
        task = ("\n\nThe task, as the person agreed it:\n" + spec.for_planner()) if spec else ""
        return OPEN_GOAL_SYSTEM + rules + self._site_notes() + task

    def _keep(self, item: str, facts: list[tuple[str, str]]) -> None:
        """One option, kept with the facts the page showed for it."""
        name = " ".join((item or "").split())
        if not name:
            return
        key = _plain(name)
        if key not in self.options and len(self.options) >= MOST_OPTIONS_KEPT:
            return
        kept = self.options.setdefault(key, {"Option": name})
        for fact, value in facts:
            fact = " ".join((fact or "").split()).capitalize()[:40]
            value = " ".join((value or "").split())
            if fact and value and fact != "Option":
                kept.setdefault(fact, value)
                self.remembered.add(value)
        self.remembered.add(name)

    def _keep_notes(self, notes) -> None:
        """The model's notes on this page, each value only if the page shows
        it word for word: a note is evidence, never a guess."""
        if not notes or self._content is None:
            return
        dropped = 0
        for note in notes:
            if not self._content.shows(note.item):
                dropped += 1
                continue
            facts = [(f.name, f.value) for f in note.facts if self._content.shows(f.value)]
            dropped += len(note.facts) - len(facts)
            self._keep(note.item, facts)
        if dropped:
            log.info("comparison: %d noted value(s) not on the page, not kept", dropped)

    async def _harvest(self) -> None:
        """The results this page lists as cards, kept without a model call:
        their names and prices are read off the page itself (`cards.py`)."""
        if self.page is None or not self._compares():
            return
        if self._results_page() and self.page.url not in self._scrolled:
            # Lazy tiles and their prices exist only once scrolled to (Daraz,
            # BUGS.md D1): the whole results page, once, before it is read.
            self._scrolled.add(self.page.url)
            await cardlib.read_whole_page(self.page)
        try:
            found = await cardlib.find_cards(self.page)
        except Exception:  # noqa: BLE001 - no list here
            return
        spec = self._task.spec
        # On what is looked for alone (2026-11-26, live Readings): the goal's
        # "paperback" matched every paperback on the page.
        about = cards_about(found, spec.item or self._task.goal, await self._site_words())
        by_year = compare.wanted_order(self._task.goal, spec.compare_by if spec else None) in (
            "newest", "oldest") or "year" in f"{self._task.goal} {spec.compare_by or ''}".lower()
        for card in about:
            facts = [("Price", card.price)] if card.price else []
            year = compare.year_of(card.name)
            if by_year and year is not None:
                facts.append(("Year", str(year)))
            self._keep(card.name, facts)
        # Every card with a price, for the comparison settled by code, which
        # judges what is the thing asked for itself (`compare.relevant`).
        if self._results_page():
            for card in found:
                if card.price and (card.name, card.price) not in self._listed:
                    self._listed.append((card.name, card.price))

    def _results_page(self) -> bool:
        """The page lists results for what is looked for: its address holds a
        search, or a word of the thing (PakWheels' /md_alto/, Daraz's ?q=casio)."""
        if self.page is None:
            return False
        url = self.page.url.lower()
        if re.search(r"[?&](q|query|search|keyword|keywords|k|s|term)=", url):
            return True
        item = self._task.spec.item if self._task.spec else ""
        return any(len(w) > 2 and w in url for w in goal_words(item or ""))

    def _decided_by_code(self) -> _Choice | None:
        """A comparison the goal asks to settle by price or year, settled by
        arithmetic on the results page's own listings (2026-11-27), with no
        model call: the model chose a battery as the cheapest laptop (O8)."""
        if not self._compares() or not self._results_page() or len(self._listed) < 2:
            return None
        spec = self._task.spec
        choice = compare.choose(self._listed, self._task.goal,
                                (spec.item if spec else "") or self._task.goal,
                                spec.compare_by if spec else None)
        if choice is None:
            return None
        # The closing table: the options compared, the chosen first, in order.
        kept = dict(self.options)
        self.options = {}
        for option in choice.options[:MOST_OPTIONS_KEPT]:
            facts = kept.get(_plain(option.name), {})
            self._keep(option.name, [(k, v) for k, v in facts.items() if k != "Option"]
                       or [("Price", option.price)])
        log.info("comparison settled by code: %s of %d (%s), %d left out",
                 choice.order, len(choice.options), choice.chosen.price, choice.left_out)
        action = Action(action="answer", element_id=0,
                        value=f"{choice.chosen.name}{ANSWER_SEPARATOR}{choice.chosen.price}",
                        reasoning=compare.sentence(choice), notes=None)
        return _Choice(action=action, element=None)  # type: ignore[arg-type]

    def _from_evidence(self, part: str) -> tuple[str | None, str] | None:
        """A part of a comparison's answer that was read on an earlier page:
        the value after any name given it, as it was kept (live PakWheels,
        2026-11-26: "Price: PKR 8.75" was refused though "PKR 8.75" was kept)."""
        if not self._compares():
            return None
        whole = " ".join((part or "").split())
        label, mark, value = whole.rpartition(LABEL_MARK)
        if whole in self.remembered:
            return None, whole
        if mark and value.strip() in self.remembered:
            return (label.strip() or None), value.strip()
        return None

    def _collected(self) -> str:
        """What is kept so far, for the prompt."""
        if not self.options:
            return ""
        lines = []
        for number, kept in enumerate(self.options.values(), 1):
            facts = "; ".join(f"{k}: {v}" for k, v in kept.items() if k != "Option")
            lines.append(f"{number}. {kept['Option']}" + (f" — {facts}" if facts else ""))
        return "\n\nCollected so far (checked on the website's pages):\n" + "\n".join(lines)

    def _comparison(self, chosen: str = "") -> list[Finding] | None:
        """The options kept, as rows for the closing screen: one column per
        fact, in the order first seen, "" where a page did not show it; the
        option the answer chose first, the rest in the order they were read."""
        if len(self.options) < 2:
            return None
        kept_all = list(self.options.values())
        first = [k for k in kept_all if _plain(k["Option"]) == _plain(chosen)]
        kept_all = first + [k for k in kept_all if k not in first]
        columns: list[str] = []
        for kept in kept_all:
            columns.extend(k for k in kept if k not in columns)
        rows = [[kept.get(c, "") for c in columns] for kept in kept_all]
        findings = []
        for index, column in enumerate(columns):
            values = [row[index] for row in rows if row[index]]
            findings.append(Finding(label=column, value=voice.found(values) if values else "",
                                    values=values, rows=rows if index == 0 else []))
        return findings

    async def _from_its_own_page(self, choice: "_Choice", elements: list[Element],
                                 on_top: bool) -> Move | None:
        """A price read off a list that holds several editions at different
        prices is not taken from the list (2026-11-22): the one result named
        exactly as the goal names it is opened and read on its own page; with
        no such one, the person is asked "Which one?". Readings, 2026-11-21:
        "The Alchemist" was priced as "The Alchemist (Translation)"."""
        if (self.page is None or self._chose_name or self._own_page_opened
                or self._doing() or self._compares()
                or not _OPTION_PRICE.search(choice.action.value or "")):
            return None
        try:
            found = await cardlib.find_cards(self.page)
        except Exception:  # noqa: BLE001 - no list here: the answer stands
            return None
        about = cards_about(found, self._task.goal, await self._site_words())
        now = usable(elements, self._failed)
        # One match, and the answer's price is not the one its card shows
        # (2026-11-29, live Readings on Haiku: "You Save: Rs.549" of the book
        # above was read as the translation's price, Rs.1384): read it on its
        # own page rather than trust the list.
        if (len(about) == 1 and about[0].price
                and _plain(about[0].price) not in _plain(choice.action.value or "")):
            exact = about
        elif len(about) < 2 or len({_plain(c.price) for c in about if c.price}) < 2:
            return None
        else:
            goal = f" {_plain(self._task.goal)} "
            exact = [c for c in about if _plain(c.name) and f" {_plain(c.name)} " in goal]
        control = _control_for(exact[0], now) if len(exact) == 1 else None
        if control is None and len(about) == 1:
            return None
        if control is not None:
            self._own_page_opened = True
            self._chose_name = exact[0].name
            log.info("AI planner: a price off a list of editions; opening %r's own page",
                     exact[0].name)
            self._made = ("click", control.role, control.label)
            return await self._shape(_Choice(
                action=Action(action="click", element_id=control.id,
                              reasoning="Its own page, to read its price there."),
                element=control))
        self._own_page_opened = True
        return await self._which_one(elements, on_top, force=True)

    async def _not_the_one(self, choice: "_Choice", elements: list[Element]) -> bool:
        """Whether a look-up's press opens one of several matching results that
        is not the only one named exactly as the goal names it (2026-11-21)."""
        if (self.page is None or self._asked_which or choice.element is None
                or choice.action.action != "click" or self._doing() or self._compares()):
            return False
        try:
            found = await cardlib.find_cards(self.page)
        except Exception:  # noqa: BLE001 - no list to read: the model's press stands
            return False
        about = cards_about(found, self._task.goal, await self._site_words())
        if len(about) < 2:
            return False
        now = usable(elements, self._failed)
        picked = next((c for c in about
                       if (control := _control_for(c, now)) is not None
                       and control.id == choice.element.id), None)
        if picked is None:
            return False  # not one of the results: a link, a menu, a search
        goal = f" {_plain(self._task.goal)} "
        exact = [c for c in about if _plain(c.name) and f" {_plain(c.name)} " in goal]
        return not (len(exact) == 1 and exact[0] is picked)

    def _may_open(self, address: str) -> bool:
        """An address the planner may open (2026-11-21): written in this site's
        notes, exactly; a path or this website's own; once a run."""
        if not address or address in self._opened_addresses or self.page is None:
            return False
        # Whole, as written: "/bs-programs" is not "/bs-programs/".
        if not re.search(r"(?<![\w/.~-])" + re.escape(address) + r"(?![\w/.~-])",
                         self.notes or ""):
            return False
        here = urlsplit(self.page.url).netloc
        there = urlsplit(urljoin(self.page.url, address)).netloc
        return bool(here) and there == here

    def _can_go_back(self) -> bool:
        """Whether a dead end may be left by going back: the run has left the
        page it started on, and has gone back fewer than `MOST_BACKS` times."""
        if self.page is None or self._backs >= MOST_BACKS:
            return False
        here = urlsplit(self.page.url)._replace(fragment="").geturl()
        start = urlsplit(self._start_url or "")._replace(fragment="").geturl()
        return bool(start) and here != start

    # --- recipes: what worked before (2026-11-18) ------------------------------------

    async def _from_recipe(self, elements: list[Element],
                           setback: str | None) -> "_Choice | None":
        """The next move of the recipe, when the page has it: the same kind of
        element with the same words. Anything else — a setback, a page that
        moved on, the answer — and the model takes over for the rest."""
        if self._recipe_at >= len(self._recipe):
            return None
        if setback:
            log.info("recipe: left after %d moves (a move did not work)", self._recipe_at)
            self._recipe_at = len(self._recipe)
            # A recipe that fails is not kept for the next run: it would fail
            # the same way at the start of every run (2026-11-20, Readings). A
            # run that then ends with its answer keeps a new one.
            if self._recipes is not None and self._recipes.forget(self._task.goal, self._start_url):
                log.info("recipe: forgotten")
            return None
        step = self._recipe[self._recipe_at]
        found = next((e for e in usable(elements, self._failed)
                      if e.role == step.role and e.label == step.label), None)
        if found is None:
            log.info("recipe: left after %d moves (the page is not the same)", self._recipe_at)
            self._recipe_at = len(self._recipe)
            return None
        if step.kind == "click" and recipelib.entity_mismatch(found.label, self._task.goal):
            # R7 (2026-11-24): never a variant of the goal's item from a
            # recipe. The model decides, and its pick is checked as its own.
            log.info("recipe: left after %d moves (a variant of the goal's item)",
                     self._recipe_at)
            self._recipe_at = len(self._recipe)
            if self._recipes is not None:
                self._recipes.forget(self._task.goal, self._start_url)
            return None
        if (step.kind == "click" and self.page is not None
                and SENDS_FORM.search(_without_icons(found.label) or "")):
            # As for the model's own choice: never a form sent with a required
            # box empty. The model takes over to fill it.
            try:
                empty = await empty_required_boxes(resolve(self.page, elements, found.id))
            except Exception:  # noqa: BLE001 - cannot tell: the model decides
                empty = ["?"]
            if empty:
                log.info("recipe: left after %d moves (a required box is empty)",
                         self._recipe_at)
                self._recipe_at = len(self._recipe)
                return None
        self._recipe_at += 1
        self.recipe_steps += 1
        return _Choice(action=Action(action=step.kind, element_id=found.id, value=step.value,
                                     reasoning=voice.FROM_RECIPE_WHY), element=found)

    def _record(self, choice: "_Choice") -> None:
        """A move the model (or the recipe) chose, kept for the next recipe.
        A typed value only when it is the goal's words or a search's."""
        action, element = choice.action, choice.element
        if element is None or action.action not in recipelib.KINDS:
            return
        value = action.value if action.action in ("type", "select") else None
        if value is not None:
            words = " ".join(filter(None, [element.label, element.name]))
            personal = bool(PERSONAL.search(words)) and not _is_search(element)
            goal_or_search = (_said_in(value, self._task.goal) or _is_search(element)
                              or action.action == "select")
            if element.is_password or personal or not goal_or_search:
                value = None
        if action.action == "click" and element.label:
            if recipelib.entity_mismatch(element.label, self._task.goal):
                self._recipe_unsafe = True
            elif recipelib._item_words(element.label) & recipelib._item_words(self._task.goal):
                self._recipe_entity = element.label
        self._recording.append(recipelib.RecipeStep(kind=action.action, role=element.role,
                                                    label=element.label, value=value))

    def finished(self, completed: list[Move]) -> None:  # noqa: ARG002 - the moves are ours
        """Called by the loop when the run has ended with its answer: what was
        chosen is kept as this goal's recipe on this website."""
        if self._recipes is None or self.answer is None or not self._recording:
            return
        if self._recipe_unsafe:
            # R7 (2026-11-24): a run that opened a variant of the goal's item
            # is not one to learn from, and replaces nothing with itself.
            self._recipes.forget(self._task.goal, self._start_url)
            log.info("recipe: not kept (a variant of the goal's item was opened)")
            return
        if self._recipes.save(self._task.goal, self._start_url, self._recording,
                              entity=self._recipe_entity):
            log.info("recipe: kept, %d moves", len(self._recording))

    def _take_answer(self, named: list[tuple[str | None, str]], sentence: str | None) -> None:
        """The answer the run ends with. `answer` holds the values alone (the
        loop checks the page still says each, and rings each in the picture);
        `answer_findings`, when the page named any of them, is each value under
        the page's own name for it, for the closing screen (2026-11-22). One
        value of a thing the person chose keeps the thing's name."""
        values = [value for _, value in named]
        self.answer = Finding(label=self._answer_label(), value=voice.found(values),
                              values=values)
        self.answer_sentence = sentence
        self.answer_findings = None
        table = self._comparison(values[0] if values else "") if self._compares() else None
        if table is not None:
            # The options side by side, under the sentence that compares them
            # (2026-11-26). Every value was on a page of the website when kept.
            self.answer_findings = table
            log.info("comparison: %d options, %d facts each at most", len(self.options),
                     len(table) - 1)
            return
        laid_out = table_answer.from_table(self._content, values, self._task.goal)
        if laid_out is not None:
            # The page's own rows, not the values in a line (2026-11-27): the
            # passport office's four urgent fees, each beside its pages and period.
            self.answer = Finding(label=self._answer_label(), value=voice.found(laid_out.values),
                                  values=laid_out.values)
            self.answer_sentence = sentence or laid_out.sentence
            self.answer_findings = laid_out.findings
            log.info("answer: %d rows of the page's table", len(laid_out.findings[0].rows))
            return
        if any(name for name, _ in named) and not (len(named) == 1 and self._chose_name):
            self.answer_findings = [Finding(label=name or self._answer_label(), value=value,
                                            values=[value]) for name, value in named]

    def _answer_label(self) -> str:
        """What the answer is about: the thing the person chose, in a few
        words, or "What I found" when nothing was chosen."""
        name = " ".join((self._chose_name or "").split())
        if not name:
            return voice.WHAT_I_FOUND
        return name if len(name) <= 60 else name[:57].rstrip() + "..."

    def take_facts(self) -> list[Detail]:
        """What the person chose since last asked, for the final screen."""
        facts, self._new_facts = self._new_facts, []
        self._remember_chosen(facts)
        return facts

    def _remember_chosen(self, facts: list[Detail]) -> None:
        """What the person chose, kept for every later prompt (2026-11-28, live
        Readings: the person chose "The Alchemist Rs.1721" from the results,
        the model was never told, asked the edition again on the book's page,
        and the run stopped)."""
        for fact in facts:
            # The person's own details are never said to a model (CLAUDE.md).
            if " ".join(str(fact.value or "").split()) in self._private:
                continue
            line = f"{fact.label}: {fact.value}"
            if fact.value and line not in self._person_chose and len(self._person_chose) < 12:
                self._person_chose.append(line)

    def _chosen_note(self) -> str:
        """The person's choices, for the prompt. Settled: never asked again."""
        self._remember_chosen(self._new_facts)
        if not self._person_chose:
            return ""
        return ("\n\nThe person has already chosen these (settled: go on with them, never ask "
                "about them again):\n" + "\n".join(f"- {line}" for line in self._person_chose))

    def look(self, content: Content) -> None:
        """What the page says now. The loop calls this before each move."""
        self._content = content

    async def _the_goals_way(self, elements: list[Element], wanted: str) -> Move:
        """The way to pay the goal names, wherever the page puts it: a radio,
        a row with an arrow, a tile, a link. Not on the page: the page's own
        "Change", once. Still not: the person chooses among the ways the page
        does show, or stops; SIMBA never pays another way for them."""
        here = usable(elements, self._failed)
        ways = [e for e in here if is_payment_method(e)]
        match = next((e for e in ways if contract.payment_way(e.label or "") == wanted), None)
        shown = contract.PAY_SHOWN.get(wanted, wanted)
        if match is not None:
            log.info("AI planner: pressing the way to pay the goal names (%s)", wanted)
            self._made = ("click", match.role, match.label)
            return await self._shape(_Choice(
                action=Action(action="click", element_id=match.id,
                              reasoning=f"You asked to pay by {shown}."),
                element=match))
        change = next((e for e in here if e.role in ("button", "link")
                       and CHANGE_WAY_WORDS.search(_without_icons(e.label or ""))), None)
        if change is not None and not self._way_looked:
            self._way_looked = True
            log.info("AI planner: the goal's way to pay (%s) is not shown; opening %r",
                     wanted, change.label)
            self._made = ("click", change.role, change.label)
            return await self._shape(_Choice(
                action=Action(action="click", element_id=change.id,
                              reasoning=f"You asked to pay by {shown}; this shows the other "
                                        f"ways to pay."),
                element=change))
        log.info("AI planner: the goal's way to pay (%s) is not on the page; asked", wanted)
        options: dict[str, Element] = {}
        for element in ways:
            if element.label not in {e.label for e in options.values()}:
                options[voice.PAY_ID_PREFIX + str(element.id)] = element
        self._method_options = options
        self._method_asked = True
        actions = [StepAction(id=key, label=voice.short_name(_without_icons(e.label)) or e.label,
                              kind="primary") for key, e in options.items()]
        actions.append(voice.stop_choice())
        return Move(instruction=voice.pay_way_missing(shown), detail=voice.PAY_WAY_MISSING_DETAIL,
                    operations=[], expect=Expectation(), fields=[], actions=actions,
                    question=True, kind="choose")

    def _shows_ways_to_pay(self, elements: list[Element]) -> bool:
        """Whether the page offers ways to pay, or a Change for them."""
        here = usable(elements, self._failed)
        return any(is_payment_method(e) for e in here) or any(
            e.role in ("button", "link") and CHANGE_WAY_WORDS.search(_without_icons(e.label or ""))
            for e in here)

    def put_right(self, keys: set[str]) -> bool:
        """The final check found the page is not what the goal asks
        (2026-11-28): whether this planner will put it right first. Another
        way to pay than the goal's: its way is chosen, wherever the page has
        it, else the person says. More in the cart than asked: the person is
        asked, with "Keep only"."""
        taken = False
        if "payment" in keys:
            wanted = self._way_by_person or contract.payment_way(self._task.goal or "")
            if wanted:
                self._way_due, self._way_looked, taken = wanted, False, True
        # Only with the one chosen known: "Keep only" is then the answer, and
        # carrying on with all would meet the same check again.
        if ("quantity" in keys and self.item_name
                and not cardlib.goal_wants_many(self._task.goal)):
            self._cart_fix_due, self._cart_asked, self._cart_ok, taken = True, True, False, True
        return taken

    def _cart_question(self, things: int | None, carry_on: bool = True) -> Move:
        """The cart holds more than the goal asked for: carry on (unless the
        final check found it), keep only the one chosen, or stop."""
        actions = voice.actions(voice.CART_GO_ON)
        actions[0] = StepAction(id=CART_GO_ID, label=voice.CART_GO_ON, kind="primary")
        if not carry_on:
            actions = actions[1:]
        if not self.item_name:
            # Added through a choice of the page's buttons, or in an earlier
            # run (2026-11-28, live Readings: only "Carry on with all of them"
            # was offered): named from the goal.
            self.item_name = self._chose_name or goal_item(self._task.goal)
        if self.item_name:
            actions.insert(0, StepAction(id=CART_ONLY_ID, kind="primary",
                                         label=voice.cart_keep_only(self.item_name)))
        return Move(instruction=voice.cart_has(things) if things else voice.CART_MORE,
                    detail="", operations=[], expect=Expectation(), fields=[], actions=actions,
                    question=True, kind="confirm")

    def answered(self, action_id: str, values: dict) -> None:  # noqa: ARG002
        """The person's answer to "Is this what you wanted?", or to "How do you
        want to pay?"."""
        if action_id in self._rail_orders:
            self._rail_to_cancel = self._rail_orders[action_id]
            self._rail_orders = {}
            self._rail_unpaid = "cancel"
            return
        if action_id in self._rail_classes:
            self._rail_class = self._rail_classes[action_id]
            self._rail_classes = {}
            self._new_facts.append(Detail(label=voice.FACT_CLASS, value=self._rail_class.name))
            return
        if action_id in self._rail_ways:
            self._rail_way = self._rail_ways[action_id]
            self._rail_ways = {}
            self._new_facts.append(Detail(label=voice.FACT_PAYING, value=self._rail_way.name))
            return
        if action_id in self._method_options:
            self._method_chosen = self._method_options[action_id]
            self._method_options = {}
            self._way_by_person = contract.payment_way(self._method_chosen.label or "")
            self._new_facts.append(Detail(
                label=voice.FACT_PAYING,
                value=voice.short_name(_without_icons(self._method_chosen.label))
                or self._method_chosen.label))
            return
        if action_id in self._card_options:
            # A result opened from "Which one?" is not the results page: its own
            # page need not name the search (2026-11-25, packaged app, Readings:
            # the book's page was refused as "not the search's results").
            self._query = None
            self._card_chosen = self._card_options[action_id]
            self._chose_name = self._card_chosen.name or None
            self._card_options = {}
            # The name and its price apart (R10, 2026-11-22): a ticket's Train
            # row said "6DN ... - Rs.11650", one class's fare, after Economy
            # was chosen at Rs.5600.
            self._new_facts.append(Detail(label=voice.FACT_CHOSEN,
                                          value=self._card_chosen.name or self._card_chosen.price))
            if self._card_chosen.name and self._card_chosen.price:
                self._new_facts.append(Detail(label=voice.FACT_PRICE,
                                              value=self._card_chosen.price))
            return
        if action_id in self._named_options:
            chosen = self._named_options[action_id]
            self._named_options = {}
            label = _without_icons(chosen.label).strip()
            if getattr(self, "_named_about_cart", False):
                # Which of the cart's things to keep (2026-11-28, live Readings:
                # the answer pressed that book's link, which opened its page,
                # and the same question came back): keep only that one, and
                # the rest are removed, each behind its final screen.
                self._cart_only, self._cart_only_fresh = label, True
                self._cart_only_told = 0
                self.item_name = label
                self._new_facts.append(Detail(label=voice.FACT_CHOSEN, value=label))
                return
            self._named_chosen = chosen
            named = voice.short_name(self._site_question.rstrip("? ")) or voice.FACT_CHOSEN
            # A class chosen from the page's buttons (2026-11-29, live Railways:
            # "Economy is sold out; AC Lower, or cancel?" answered AC Lower, and
            # the final screen still held the goal's economy): the person's class.
            if contract.names_class(label) and not contract.is_class_label(named):
                named = voice.FACT_CLASS
            self._new_facts.append(Detail(label=named, value=label))
            return
        if action_id in self._site_options:
            chosen = self._site_options[action_id]
            if self._site_element is not None:
                self._site_chosen = (self._site_element, chosen)
                if self._site_element.role == "radio":
                    self._radios_chosen[frozenset(
                        _plain(v) for v in self._site_options.values())] = chosen
                    self._new_facts.extend(_radio_facts(self._site_question, chosen))
                else:
                    named = (voice.short_name(self._site_question.rstrip("? "))
                             or voice.FACT_CHOSEN)
                    if contract.names_class(chosen) and not contract.is_class_label(named):
                        named = voice.FACT_CLASS  # as `_radio_facts`
                    self._new_facts.append(Detail(label=named, value=chosen))
                    if self._site_element.role == "option":
                        self._lists_chosen[frozenset(
                            _plain(v) for v in self._site_options.values())] = chosen
            self._site_options = {}
            return
        if action_id in self._detail_options or (action_id == NEW_DETAIL_ID
                                                  and self._detail_element is not None):
            self._detail_pick = self._detail_options.get(action_id, NEW_DETAIL_ID)
            if action_id == NEW_DETAIL_ID:
                self._new_recipient = True
            self._detail_options = {}
            return
        if action_id == CART_GO_ID:
            self._cart_ok = True
            return
        if action_id == CART_ONLY_ID:
            self._cart_only = self.item_name or voice.THE_ONE_YOU_CHOSE
            self._cart_only_fresh = True
            return
        if self._proposed is None:
            return
        if action_id == voice.CONFIRM_ID:
            self._take_answer(self._proposed_named or [(None, p) for p in answer_parts(
                self._proposed)], self._proposed_sentence)
        else:
            self._declined = self._proposed
        self._proposed = None

    # --- going nowhere -------------------------------------------------------

    def _weigh(self, now: frozenset, setback: str | None,
               held: frozenset = frozenset()) -> None:
        """Whether the last move got anywhere, from the page as it is now;
        `held` is what its boxes hold (`page_values`)."""
        made, before = self._made, self._before
        self._last_made = made
        self._made = None
        text = self._content.text if self._content is not None else ""
        text_before, self._text_before = getattr(self, "_text_before", None), text
        if made is not None:
            if setback:
                got_on = False
            elif safety.edits_cart(_without_icons(str(made[2] or ""))):
                # A cart edit changes a number, not the page's buttons (2026-11-28,
                # live Readings: "-" from 4 copies to 1, three presses of one
                # button): it got on if what the page says changed.
                got_on = text != text_before
            elif made[0] in ("type", "select") or made[1] == "radio":
                # A box filled is progress once: the same box, on the same
                # page, with the page no different, is not. So is a radio
                # button pressed, which changes nothing a page's signature
                # holds (the class on Pakistan Railways, 2026-11-22).
                got_on = (before, made) not in self._typed or now not in self._seen
                self._typed.add((before, made))
            else:
                # A press that closed a list after choosing from it brings the
                # page back as it was, but with the box filled (Pakistan
                # Railways' stations, 2026-11-28 live: From, its station, To,
                # its station, stopped as three moves that went nowhere). It
                # got on if a box holds something new, never seen before.
                got_on = now not in self._seen or (
                    held != self._held_before and (now, held) not in self._held_seen)
            self._led.setdefault(made, []).append(got_on)
            self._stalled = 0 if got_on else self._stalled + 1
        self._seen.add(now)
        self._held_seen.add((now, held))
        self._held_before = held
        self._before = now

    def _repeats(self, key: tuple[str, str, str]) -> bool:
        led = self._led.get(key, [])
        return len(led) >= REPEAT_LIMIT and not all(led)

    async def next_move(self, elements: list[Element], history: list[str],
                        setback: str | None) -> Move | None:
        if self.answer is not None:
            return None  # done: the loop closes with the answer
        first = await self._rail_sign_in_first()
        if first is not None:
            return first
        elements = without_widgets(elements)
        self._note(setback)
        # Whether the last press put something on top of the page that was
        # not there before it: a dialog this run opened itself.
        on_top = any(e.overlay for e in elements)
        self._opened = bool(self._made and self._made[0] == "click" and on_top
                            and not self._was_on_top and not setback)
        self._was_on_top = on_top
        self._weigh(page_signature(elements), setback, page_values(elements))
        if (self._content is not None and SITE_DOWN.search(self._content.text or "")
                and len(usable(elements)) <= SITE_DOWN_MOST):
            # The website says it is down: its reason, said plainly, and no
            # model calls spent going round it (2026-11-25, gutenberg.org).
            log.info("the website says it is down or under maintenance")
            self.stuck_reason = voice.SITE_DOWN
            return None
        if self._stalled >= STALL_LIMIT:
            self.stuck_reason = voice.AI_NO_PROGRESS
            return None
        # Not again straight after the model pressed Log in or Re-login: the
        # banner can stay while the form opens (2026-11-25, BUGS.md R16).
        last = self._last_made
        just_pressed_login = bool(last and last[0] == "click"
                                  and SIGN_IN_PRESS.search(str(last[-1] or "")))
        if (self._content is not None and LOGIN_NEEDED.search(self._content.text or "")
                and not setback and not just_pressed_login):
            # The page itself says so (Pakistan Railways, 2026-11-17: "Your session has
            # expired. Please log in again!" over a booking that could not go on).
            setback = ("The website says you must log in. Use its Log in or Re-login "
                       "button now, before anything else.")
        # What the site flashed since the last move, or says now (2026-11-28,
        # live Readings: "Change" answered "Please first add an address" in a
        # corner for a few seconds, and the model pressed it again).
        said: list[str] = []
        if self.page is not None and self._stalled:
            said = list(dict.fromkeys([*await flashed_messages(self.page),
                                       *await site_messages(self.page)]))[:3]
        if self.page is not None and rail_checkout.on_railways(self.page.url):
            rail_checkout.watch_buy_check(self.page)
            rail_checkout.watch_site_errors(self.page)
            if rail_checkout.has_unpaid_order(self.page):
                # One unpaid order at a time (2026-11-29, live: "E0109"): the
                # class dialog's Confirm does nothing, silently, until it is
                # paid or cancelled. Pressing again does not change it. Once a
                # run, the person may have it cancelled (`_rail_unpaid_step`).
                log.info("AI planner: Railways refuses a booking while an order is unpaid")
                if self._rail_cancelled == 0 and self._doing():
                    self._rail_resume = self.page.url
                    self._rail_unpaid = "open"
                    return Move(instruction=voice.RAIL_CANCEL_OPENING, detail="",
                                operations=[Operation("open", Target("page", voice.RAIL_CANCEL_OPENING),
                                                      value=rail_checkout.UNDONE_URL)],
                                expect=Expectation(), fields=[],
                                actions=voice.actions(voice.GO_AHEAD), safe=True,
                                doing=voice.RAIL_CANCEL_OPENING, kind="read")
                self.stuck_reason = voice.rail_unpaid_order(
                    *await rail_checkout.order_rules(self.page))
                return None
            if rail_checkout.signed_out(self.page) and self._doing():
                # Not signed in (2026-11-30, live: "authentication failed"). The
                # class was taken; the website needs the person signed in first.
                # Pressing Confirm again does not change it: the sign-in does.
                # Its sign-in page is opened by SIMBA with the way back to this
                # page: the site's own Re-login goes to its home page, and the
                # search had to be made again (2026-11-30, live).
                log.info("AI planner: Railways refuses a booking: not signed in")
                self._rail_confirms = 0
                return Move(instruction=voice.RAIL_SIGN_IN_AGAIN, detail="",
                            operations=[Operation("open", Target("page", voice.RAIL_SIGN_IN_AGAIN),
                                                  value=rail_checkout.login_url(self.page.url))],
                            expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                            safe=True, doing=voice.RAIL_SIGN_IN_AGAIN, kind="read")
            unpaid = await self._rail_unpaid_step()
            if unpaid is not None or self.stuck_reason is not None:
                return unpaid
        if self.page is not None and rail_checkout.on_railways(self.page.url):
            stop = await self._rail_date()
            if stop is not None:
                self.stuck_reason = stop
                return None
        if (self.page is not None and rail_checkout.on_railways(self.page.url)
                and any(rail_checkout.NO_TRAINS_WORDS.search(text) for text in said)):
            # The website's own "No Train Information" after a search: the
            # stations and day have no train, and pressing Search again does
            # not change it (2026-11-28, live: Lahore Cantt to Karachi City).
            log.info("AI planner: Railways says no train for these stations and day")
            self.stuck_reason = voice.RAIL_NO_TRAINS
            return None
        if self._cart_only_fresh and self._cart_only:
            self._cart_only_fresh = False
            setback = voice.keep_only_told(self._cart_only)
        if self._declined is not None:
            setback = (f'The person said "{self._declined}" is not what they wanted. '
                       "Keep looking, or do what the goal needs to find it.")
            self._declined = None
        elif self._stalled and not setback and said:
            log.info("AI planner: the website said %d thing(s) after the last move", len(said))
            words = " ".join(f'"{text}"' for text in said)
            setback = (f"Your last action changed nothing you can see, but the website said: "
                       f"{words}. Do what it asks first (for example fill in or add what it "
                       "says is missing), then try again.")
        elif self._stalled and not setback:
            setback = ("Your last action changed nothing, or brought you back to a page "
                       "you had already seen. Choose something different.")
        if self.page is not None:
            await watch_messages(self.page)
        if self._cart_fix_due:
            self._cart_fix_due = False
            return self._cart_question(None, carry_on=False)
        rail = await self._railways(elements)
        # Any stop the Railways step said (a way or a class not taken, every
        # class sold out): said, not handed on to the model (2026-11-29).
        if rail is not None or self.stuck_reason is not None:
            return rail
        if self._way_due and self._shows_ways_to_pay(elements):
            # Only where the page offers ways to pay, or its Change for them
            # (2026-11-28, live Readings run 7: asked on the cart page, which
            # has none, "I can't find a way to pay by card here"). Elsewhere it
            # waits, and the model goes on to the checkout.
            wanted, self._way_due = self._way_due, None
            return await self._the_goals_way(elements, wanted)
        if self._method_chosen is not None:
            # The person chose how to pay: press that, on the page as it is now.
            wanted, self._method_chosen = self._method_chosen, None
            now = next((e for e in usable(elements, self._failed)
                        if e.label == wanted.label and e.role == wanted.role), None)
            if now is not None:
                self._made = ("click", now.role, now.label)
                return await self._shape(_Choice(
                    action=Action(action="click", element_id=now.id,
                                  reasoning="This is the way you chose to pay."),
                    element=now))
        if self._pending_add:
            self._pending_add = False
            if not setback:
                self._added += 1
        if self._named_chosen is not None:
            # The person chose one of the page's own buttons a question named.
            wanted, self._named_chosen = self._named_chosen, None
            now = next((e for e in usable(elements, self._failed)
                        if (e.role, e.label) == (wanted.role, wanted.label)), None)
            if now is not None:
                self._made = ("click", now.role, now.label)
                return await self._shape(_Choice(
                    action=Action(action="click", element_id=now.id,
                                  reasoning="This is the one you chose."), element=now))
        if self._site_chosen is not None:
            # The person chose among the site's own options: do that.
            wanted, text = self._site_chosen
            self._site_chosen = None
            if wanted.role == "option":
                option = next((e for e in usable(elements, self._failed)
                               if e.role == "option"
                               and _plain(_without_icons(e.label)) == _plain(text)), None)
                if option is not None:
                    self._made = ("click", option.role, option.label)
                    return await self._shape(_Choice(
                        action=Action(action="click", element_id=option.id,
                                      reasoning="This is the one you chose."), element=option))
            now = next((e for e in usable(elements, self._failed)
                        if (e.role, e.label) == (wanted.role, wanted.label)), None)
            if now is not None:
                if now.role == "radio":
                    option = next((e for e in usable(elements, self._failed)
                                   if e.role == "radio" and _plain(e.label) == _plain(text)), None)
                    action = Action(action="click", element_id=(option or now).id,
                                    reasoning="This is the one you chose.")
                    self._made = ("click", (option or now).role, (option or now).label)
                    return await self._shape(_Choice(action=action, element=option or now))
                self._made = ("select", now.role, now.label)
                return await self._shape(_Choice(
                    action=Action(action="select", element_id=now.id, value=text,
                                  reasoning="This is the one you chose."), element=now))
        if self._detail_pick is not None and self._detail_element is not None:
            # The person chose which of their details, or a new one: that box,
            # on the page as it is now.
            pick, wanted = self._detail_pick, self._detail_element
            self._detail_pick = self._detail_element = None
            now = next((e for e in usable(elements, self._failed)
                        if (e.role, e.label) == wanted), None)
            if now is not None:
                self._made = ("type", now.role, now.label)
                return await self._shape(_Choice(
                    action=Action(action="type", element_id=now.id, value=None,
                                  reasoning="The detail you chose."), element=now), pick=pick)
        if self._card_chosen is not None:
            # The person chose one of the cards: press that one, and only it.
            wanted, self._card_chosen = self._card_chosen, None
            now = _control_for(wanted, usable(elements, self._failed))
            if now is not None:
                self._made = ("click", now.role, now.label)
                return await self._shape(_Choice(
                    action=Action(action="click", element_id=now.id,
                                  reasoning="This is the one you chose."),
                    element=now))
        which = await self._which_one(elements, on_top)
        if which is not None:
            return which
        if (self._content is not None and self._last is not None and self._can_go_back()
                and _not_found(self._content)):
            # The website's own link leads nowhere (FCCU, 2026-11-19: its
            # "Bachelor's Programs" link gives "Page not found", and the model
            # went round the site until it stopped). Back, and that link is not
            # pressed again; the model is told to find another official way.
            broken = self._last[1]
            self._broken.add(_plain(broken))
            self._failed.add(self._last)
            self._backs += 1
            self._last = None
            self._made = None
            self._broken_note = (
                f'The link "{_label(broken)}" leads to "Page not found": it is broken. Never '
                "press it again. Find the same page another way: the website's menu, its "
                "search, or an address written in what is known about this website.")
            log.info("AI planner: a link led to a page not found, going back")
            return Move(instruction=voice.GOING_BACK, detail="",
                        operations=[Operation("back", Target("page", voice.GOING_BACK))],
                        expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                        safe=True, doing=voice.GOING_BACK, kind="read")
        if getattr(self, "_broken_note", None) and not setback:
            setback, self._broken_note = self._broken_note, None
        choice = await self._from_recipe(elements, setback)
        if choice is not None:
            self.worked_out_by = voice.FROM_RECIPE
        else:
            choice = await self._choose(elements, history, setback)
            self.worked_out_by = getattr(self._provider, "label", None)
        if choice is None and self._nowhere and self._can_go_back():
            # A dead end (2026-11-19): the model could name nothing on a page it
            # was taken to. Back to the page before, as a checklist line.
            self._backs += 1
            self.stuck_reason = None
            self._made = None
            log.info("AI planner: nothing to do on this page, going back (%d)", self._backs)
            return Move(instruction=voice.GOING_BACK, detail="",
                        operations=[Operation("back", Target("page", voice.GOING_BACK))],
                        expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                        safe=True, doing=voice.GOING_BACK, kind="read")
        self._chose(choice)
        if choice is None:
            return None
        # A search opened by its address is still said as the search
        # (2026-11-29): "Searching for Atomic Habits", not "Opening the page".
        searched: str | None = None
        if (choice.action.action == "type" and choice.element is not None
                and _is_search(choice.element)):
            # The thing, not the limits (2026-11-27, live PriceOye: "Samsung
            # phones under 50000" was searched; a shop's search matches words
            # and cannot read a price). The limit and the order are applied
            # to the results, by `compare`.
            typed = (choice.action.value or "").strip()
            # A book by its title (2026-11-28, live Readings: "The Alchemist
            # Paulo Coelho" found nothing, and the run wandered for 2½ minutes).
            words = compare.without_author(compare.search_words(typed), self._task.goal or "")
            if words and words != typed:
                log.info("search words kept to the thing; the limits are read off the results")
                choice = _Choice(action=choice.action.model_copy(update={"value": words}),
                                 element=choice.element)
            self._last_search = words or None
            # The website's own search address first (2026-11-27): typing into
            # a box a script draws failed twice on PriceOye and Wikipedia (21s)
            # before the address, which worked at once, was tried. A form that
            # sends its words in the address is the same search, opened.
            if not self._doing():
                direct = await self._search_by_address()
                if direct is not None:
                    choice = direct
                    searched = words or typed or None
        if choice.action.action == "open":
            address = (choice.action.value or "").strip()
            self._opened_addresses.add(address)
            self._made = None
            log.info("AI planner: opening %s from the site's notes", address)
            said, doing = voice.OPENING_PAGE, voice.OPENING_PAGE
            if searched:
                said, doing = voice.plain_move("fill", "searchbox", "", searched, search=True)
            return Move(instruction=said, detail="",
                        operations=[Operation("open", Target("page", said),
                                              value=address)],
                        expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                        safe=True, doing=doing, kind="read")
        # A look-up opening one of several matches (Readings, 2026-11-21: "The
        # Alchemist (Translation)" was opened and priced when "The Alchemist"
        # itself was listed): only the one result that is exactly what was
        # asked for; otherwise the person chooses.
        if await self._not_the_one(choice, elements):
            listed = await self._which_one(elements, on_top, force=True)
            if listed is not None:
                log.info("AI planner: a look-up's pick among several matches, asked instead")
                return listed
            log.info("AI planner: a look-up's pick among several matches, but no cards to "
                     "show on %s; the press stands", urlsplit(self.page.url).path if self.page else "")
        self._record(choice)
        if choice.action.action != "ask":
            # A move that does something ends a run of refused asks (R22,
            # 2026-11-25: one refused before a sign-in and two after it, on a
            # search the site had started over, stopped the booking).
            self._ask_retries = 0
        dated = self._date_box(choice, elements)
        if dated is not None:
            return await dated
        selecting = await self._select_box(choice, elements)
        if selecting is not None:
            return selecting
        if choice.action.action == "ask":
            asking = await self._ask_site(choice, elements)
            if asking is not None:
                return asking
            # An open list of suggestions or matches (Wikipedia's "The Alchemist" has a
            # novel, a play and a film): its own options, asked as buttons, and the
            # one chosen is pressed (2026-11-18).
            open_list = [e for e in usable(elements, self._failed)
                         if e.role == "option" and _without_icons(e.label).strip()]
            labels = list(dict.fromkeys(_without_icons(e.label).strip() for e in open_list))
            if len(labels) >= 2:
                labels = labels[:MOST_OPTIONS]
                earlier = self._lists_chosen.get(frozenset(_plain(text) for text in labels))
                again = next((e for e in open_list
                              if _plain(_without_icons(e.label)) == _plain(earlier or "")), None)
                if again is not None:
                    # Answered already, from this same list: not asked twice.
                    if self._recording and self._recording[-1].kind == "ask":
                        self._recording.pop()
                    log.info("AI planner: a list the person answered before, answered again "
                             "with their choice")
                    self._made = ("click", again.role, again.label)
                    return await self._shape(_Choice(
                        action=Action(action="click", element_id=again.id,
                                      reasoning="This is the one you chose."), element=again))
                question = (choice.action.reasoning or "").strip()
                if not question.endswith("?"):
                    question = voice.WHICH_ONE
                self._site_question = question
                self._site_element = open_list[0]
                self._site_options = {f"{OPTION_ID_PREFIX}{i}": text for i, text in enumerate(labels)}
                actions = [StepAction(id=key, label=text, kind="primary")
                           for key, text in self._site_options.items()]
                actions.append(voice.stop_choice())
                return Move(instruction=question, detail=voice.WHICH_ONE_SITE, operations=[],
                            expect=Expectation(), fields=[], actions=actions, question=True,
                            kind="choose")
            # Ways to pay the model names (2026-11-28): asked as ways to pay, the
            # rows and buttons among them too (Readings' card is a row, not a
            # radio, and the radios alone would leave it out).
            ways = self._offered(choice, elements)
            if ways and all(is_payment_method(e) for e in ways):
                wanted = self._way_by_person or contract.payment_way(self._task.goal or "")
                if wanted:
                    return await self._the_goals_way(elements, wanted)
                return self._pay_question(ways)
            # Radio buttons the question is about (Pakistan Railways, 2026-11-22:
            # the class dialog after "Booking", Economy to AC Business, was
            # refused as "nothing to choose between" and the booking stopped):
            # one button each, and the one chosen is pressed.
            radios = _radio_choices(choice, usable(elements, self._failed))
            made = self._radios_chosen.get(frozenset(_plain(e.label) for e in radios))
            mine = next((e for e in radios if _plain(e.label) == _plain(made or "")), None)
            # Ticked as the page holds it, not only as perception read it: on
            # Pakistan Railways the tick was not in the reading (2026-11-22).
            ticked = mine if mine is not None and (mine.value == "checked" or (
                self.page is not None
                and await already_chosen(self.page, elements, mine.id))) else None
            if ticked is not None and self._reask_refused < 3:
                # Asked already, and the one chosen is ticked on the page: the
                # model is told so rather than the person asked again, and told
                # which buttons go on (2026-11-25: live, it pressed the ticked
                # radio again and asked again instead of the dialog's Confirm).
                self._reask_refused += 1
                if self._recording and self._recording[-1].kind == "ask":
                    self._recording.pop()
                onward = [e for e in usable(elements, self._failed)
                          if e.role == "button" and ONWARD_WORDS.search(e.label or "")]
                named = ", ".join(f'"{_without_icons(e.label).strip()}" (id {e.id})'
                                  for e in onward[:3])
                log.info("AI choice refused: asking again a choice the person made")
                return await self.next_move(
                    elements, history,
                    f'The person already chose "{made}", and it is ticked on the page. Do '
                    "not ask again and do not press it again: go on to the next step"
                    + (f", the button that confirms or continues: {named}." if named else
                       ", such as the button that confirms or continues."))
            offered = [] if radios else self._offered(choice, elements)
            named = [] if radios else (offered or _named_choices(
                choice.action.reasoning or "", usable(elements, self._failed)))
            if named:
                self._named_about_cart = bool(CART_QUESTION.search(choice.action.reasoning or ""))
                self._site_question = _question_alone(choice.action.reasoning)
                self._named_options = {f"{OPTION_ID_PREFIX}{i}": e for i, e in enumerate(named)}
                actions = [StepAction(id=key, label=_without_icons(e.label).strip(),
                                      kind="primary") for key, e in self._named_options.items()]
                actions.append(voice.stop_choice())
                log.info("AI planner: the person asked to choose among %d of the page's buttons",
                         len(named))
                return Move(instruction=self._site_question, detail=voice.WHICH_ONE_SITE,
                            operations=[], expect=Expectation(), fields=[], actions=actions,
                            question=True, kind="choose")
            if radios:
                self._site_question = _question_alone(choice.action.reasoning)
                self._site_element = radios[0]
                self._site_options = {f"{OPTION_ID_PREFIX}{i}": _without_icons(e.label).strip()
                                      for i, e in enumerate(radios)}
                actions = [StepAction(id=key, label=text, kind="primary")
                           for key, text in self._site_options.items()]
                actions.append(voice.stop_choice())
                log.info("AI planner: the person asked to choose among %d radio buttons",
                         len(radios))
                return Move(instruction=self._site_question, detail=voice.WHICH_ONE_SITE,
                            operations=[], expect=Expectation(), fields=[], actions=actions,
                            question=True, kind="choose")
            # Several results the model cannot choose among (a list of ads, not a
            # drop-down): shown as "Which one?" cards, for a look-up too (PakWheels,
            # 2026-11-18: "Find a used Suzuki Alto" stopped with "I couldn't work out").
            listed = await self._which_one(elements, any(e.overlay for e in elements), force=True)
            if listed is not None:
                return listed
            # Nothing on this page to choose between yet (Readings, 2026-11-18: it
            # asked "which edition?" on the front page, before any search): the
            # model is sent back to find it, twice at most, before giving up.
            if self._ask_retries < 2:
                self._ask_retries += 1
                self._last = None   # the box it asked about is not "failed": it may be typed in next
                # Nor is it kept for a recipe: a refused ask was the first move
                # of Readings' recipe, and every replay began with it (2026-11-20).
                if self._recording and self._recording[-1].kind == "ask":
                    self._recording.pop()
                log.info("AI choice refused: an ask with nothing to choose between")
                return await self.next_move(
                    elements, history,
                    "I could not show that question as buttons. If the person must choose "
                    "between things this page offers, ask again naming each option exactly as "
                    "the page's own buttons or links say it. Never choose it for them. If "
                    "there is nothing here to choose between yet, search for what the goal "
                    "names, or open the page that lists it, first.")
            self.stuck_reason = voice.AI_COULD_NOT
            return None
        checking = await self._cart_check(choice, elements, history)
        if checking is not None:
            return checking
        if (choice.action.action == "click" and choice.element is not None and self._doing()
                and not self._method_asked and not self._way_by_person
                and not names_a_method(self._task.goal)
                and ORDER_PRESS.search(_without_icons(choice.element.label or ""))
                and self._shows_ways_to_pay(elements)):
            # The order pressed with the way to pay the page ticked (2026-11-28,
            # live Readings: Place Order with Cash On Delivery ticked, never
            # asked): the person says how to pay first.
            ways = [e for e in usable(elements, self._failed) if is_payment_method(e)]
            if len({e.label for e in ways}) >= 2:
                return self._pay_question(ways)
            change = self._change_way(elements)
            if change is not None:
                self._way_looked = True
                log.info("AI planner: the order pressed before the way to pay; opening %r",
                         change.label)
                self._made = ("click", change.role, change.label)
                return await self._shape(_Choice(
                    action=Action(action="click", element_id=change.id,
                                  reasoning="First, the ways to pay."), element=change))
            self._method_asked = True
        if choice.element is not None and is_payment_method(choice.element):
            # The goal names how to pay (2026-11-28, live Readings: "pay by
            # credit card" went on with the ticked cash on delivery): another
            # way is never pressed for it.
            wanted = self._way_by_person or contract.payment_way(self._task.goal or "")
            got = contract.payment_way(choice.element.label or "")
            if wanted and got and got != wanted:
                return await self._the_goals_way(elements, wanted)
        if (choice.element is not None and not self._method_asked
                and is_payment_method(choice.element) and not names_a_method(self._task.goal)):
            ways = [e for e in usable(elements, self._failed) if is_payment_method(e)]
            if len({e.label for e in ways}) >= 2:
                return self._pay_question(ways)
            change = self._change_way(elements)
            if change is not None:
                # Only one way in sight (2026-11-28, live Readings: the ticked
                # Cash On Delivery, the rest behind "Change"): look first.
                self._way_looked = True
                log.info("AI planner: one way to pay in sight; opening %r", change.label)
                self._made = ("click", change.role, change.label)
                return await self._shape(_Choice(
                    action=Action(action="click", element_id=change.id,
                                  reasoning="This shows the ways to pay."), element=change))
            self._method_asked = True
        if (choice.action.action == "answer" and not self._doing() and not self._compares()
                and PRICE_ASKED.search(self._task.goal or "")
                and not getattr(self, "_far_told", False) and self._content is not None
                and _OPTION_PRICE.search(choice.action.value or "")
                and not _near_the_goal(self._content.text or "", choice.action.value or "",
                                       set(goal_words(self._task.goal)) - ASKING_WORDS
                                       - await self._site_words())):
            # A price is the price of what the goal names only when the page
            # puts it next to that (2026-11-22). Written after OLX's "Rs 5.70
            # Lac" was taken for a featured car; it was a Lenovo Legion laptop,
            # and this check lets it through. It stops a price read off
            # anything else on the page. Once a run.
            self._far_told = True
            log.info("AI choice refused: a price not next to what the goal names")
            return await self.next_move(
                elements, history,
                "That price is not next to what the goal names on this page. Search for it "
                "first, then answer with the price of a result that is one.")
        if (choice.action.action == "answer" and self._query and self.page is not None
                and not getattr(self, "_query_told", False)):
            # Results tied to the search that was sent (2026-11-25), and shown
            # by results, not by the words left in the search box (the second
            # independent review, 3): sent, results that name it, nothing
            # found, or the site failing are told apart. Once a run.
            state = search_state(
                self._query, self.page.url, [e.value for e in elements if e.value],
                [h.text for h in (self._content.headings if self._content else [])]
                + [await self.page.title()],
                links=result_labels(elements),
                text=self._content.text if self._content else "",
                typed_on=self._query_typed_on, links_before=self._query_links)
            if state != "results":
                self._query_told = True
                log.info("AI choice refused: the search for it is %s", state)
                return await self.next_move(elements, history, _SEARCH_TOLD[state].format(
                    query=self._query))
        if (choice.action.action == "answer" and self._unsent_search is not None
                and self.page is not None and self.page.url == self._unsent_search
                and not getattr(self, "_search_told", False)):
            # OLX, 2026-11-19, 2 runs of 2: "used laptop" typed, and a price
            # read from behind the open suggestions before Search was pressed;
            # the list closed and the price was gone (BUGS.md O4). Once a run.
            self._search_told = True
            log.info("AI choice refused: an answer before the search was sent")
            return await self.next_move(
                elements, history,
                "You typed in the search box but have not searched yet: what shows now is "
                "suggestions, not results. Press the search button (or the box's Search), "
                "then answer from the results page.")
        if choice.action.action == "answer":
            edition = await self._from_its_own_page(choice, elements, on_top)
            if edition is not None:
                return edition
        if choice.action.action == "answer":
            said = (choice.action.value or "").strip()
            sentence = answer_sentence(said, choice.action.reasoning, self._task.goal,
                                       self._content.text if self._content else "")
            named = [tie(self._content, part) or (None, part) for part in answer_parts(said)]
            # A value given bare takes the page's own name for it, when one
            # table row or label on the page holds exactly it (2026-11-22).
            named = [(name or name_of(self._content, value), value) for name, value in named]
            if self._compares():
                # A comparison's sentence may name options read on earlier
                # pages: their values are evidence too (2026-11-26).
                sentence = answer_sentence(
                    said, choice.action.reasoning, self._task.goal,
                    self._content.text if self._content else "", evidence=self._collected())
            if not self._ask_answer:
                # The page says it, word for word (`_choose`): the run ends
                # with it, as a built-in task ends with what it read.
                self._take_answer(named, sentence)
                return None
            self._proposed, self._proposed_sentence = said, sentence
            self._proposed_named = named
            return Move(instruction=voice.found_this(voice.found([
                            f"{name}{LABEL_MARK}{value}" if name else value
                            for name, value in named])), detail="", operations=[],
                        expect=Expectation(), fields=[], actions=voice.is_this_it(),
                        question=True, kind="read")
        key = (choice.action.action, choice.element.role, choice.element.label)
        if self._repeats(key):
            self.stuck_reason = voice.AI_NO_PROGRESS
            return None
        self._made = key
        if (choice.action.action == "click"
                and cardlib.ADD_WORDS.search(_without_icons(choice.element.label))):
            self._pending_add = True
            # What is being ordered, as its own page names it (2026-11-22): a
            # checkout often lists it without its name beside a price, and the
            # final review is where the person must see what they are buying.
            # By the words of its title, not its author's or how it is paid
            # (2026-11-28, live Readings: "About Paulo Coelho" was taken for
            # The Alchemist, sharing two words of the goal to the title's one).
            wanted = item_words(self._task.goal)
            try:
                title = (await self.page.title()) if self.page is not None else ""
            except Exception:  # noqa: BLE001 - no title: the headings alone
                title = ""
            # Readings' book page names the book in its title, not a heading.
            names = [h.text for h in (self._content.headings if self._content else [])]
            names.append(re.split(r"\s+[|–-]\s+", title or "")[0])
            heading = best_name(names, wanted)
            item = self._chose_name or heading or getattr(self, "_opened_item", None)
            if item:
                self.item_name = item
            log.info("AI planner: adding to the cart; the item is %r", self.item_name)
        return await self._shape(choice)

    # --- "Which one?", one item, and the cart (2026-11-17) --------------------------

    async def _site_words(self) -> set[str]:
        """The words that name this website (its address and the start of its
        title): they say where, never what, so they never pick a card."""
        host = urlsplit(self.page.url).netloc.lower() if self.page is not None else ""
        words = set(re.findall(r"[a-z0-9]{4,}", host))
        try:
            title = (await self.page.title()).lower().split(" - ")[0].split(" | ")[0]
        except Exception:  # noqa: BLE001 - a page with no title: the address is enough
            title = ""
        return words | set(re.findall(r"[a-z0-9]{4,}", title))

    async def _which_one(self, elements: list[Element], on_top: bool,
                         force: bool = False) -> Move | None:
        """Several matches on the page, and the goal does something with one of
        them: the person chooses, as cards. Once per run, on a list page only,
        and never after something is in the cart."""
        if (self.page is None or self._asked_which or self._added or on_top
                or self._compares() or not (force or self._doing())
                or NOT_A_LIST.search(urlsplit(self.page.url).path or "")):
            return None
        # The whole page is read first (lazy tiles load as it scrolls), and every
        # tile is looked at before the goal's words choose among them (B4).
        if self._scrolled_page != self.page.url:
            self._scrolled_page = self.page.url
            await cardlib.read_whole_page(self.page)
        found = await cardlib.find_cards(self.page)
        if len(found) < 2:
            return None
        usable_now = usable(elements, self._failed)
        # Only the ones about what was asked for: a shop's front page lists
        # its own picks, which are not matches (Readings, 2026-11-17). The
        # website's own name is not a topic: "alchemist book on Readings" must
        # not match "(Readings Classics)" (B5, 2026-11-18).
        about = cards_about(found, self._task.goal, await self._site_words())
        reachable = [c for c in about if _control_for(c, usable_now) is not None]
        if len(reachable) < 2:
            return None
        reachable = reachable[:cardlib.SHOW_CARDS]
        self._asked_which = True
        pictures = await cardlib.pictures(self.page, reachable)
        options: dict[str, cardlib.Card] = {}
        actions: list[StepAction] = []
        for card, picture in zip(reachable, pictures):
            key = f"{CARD_ID_PREFIX}{card.index}"
            options[key] = card
            actions.append(StepAction(id=key, label=card.name, kind="primary",
                                      sub=card.price or None, picture=picture))
        self._card_options = options
        actions.append(voice.stop_choice())
        return Move(instruction=voice.WHICH_ONE, detail=voice.WHICH_ONE_DETAIL, operations=[],
                    expect=Expectation(), fields=[], actions=actions, question=True,
                    kind="choose")

    def _date_box(self, choice: "_Choice", elements: list[Element]):
        """A box for a date (2026-11-17), however the model tried to use it. A
        date picker's box is read-only, so pressing it shows a calendar nobody
        can use well: the person types the date, in the shape the box shows
        ("25-03-1998"), and SIMBA sets it. Returns the move to await, or None."""
        el = choice.element
        if el is None or el.role != "textbox" or choice.action.action not in (
                "click", "type", "select"):
            return None
        index = next((i for i, e in enumerate(elements) if e.id == el.id), 0)
        before = elements[index - 1] if index else None
        name = (_without_icons(before.label) if before is not None and before.tag == "label"
                else "")
        said = f"{el.label} {name} {el.name or ''}"
        birth = profilelib.kind_of(name or el.label, el.name) == "dob"
        # A press on a date box, or any move on a date of birth, is the person's to
        # type; a date the goal gave, typed by the model, is left alone. And a
        # date box the model "typed" in with nothing to type (2026-11-25, live
        # Railways: "Please type the Departure Date ... since I can't tell
        # today's date") is the same as a press on it: the goal's date if it
        # names one, else the person's.
        empty_type = (choice.action.action == "type"
                      and not (choice.action.value or "").strip())
        if not (birth or (DATE_BOX.search(said)
                          and (choice.action.action == "click" or empty_type))):
            return None
        shape = el.label if DATE_SHAPE.search(el.label or "") else ""
        label = f"{name or voice.DATE_WORD} ({shape})" if shape else (name or voice.DATE_WORD)
        asked = replace(el, label=label)
        self._made = ("fill", el.role, el.label)
        # A date the goal itself names is typed, in the box's own shape; a date
        # of birth, or none named, is the person's.
        named = None if birth else goal_date(self._task.goal, shape)
        return self._shape(_Choice(
            action=Action(action="type", element_id=el.id, value=named,
                          reasoning=voice.TYPE_DATE), element=asked))

    async def _select_box(self, choice: "_Choice", elements: list[Element]) -> Move | None:
        """A drop-down list (2026-11-17), however the model tried to use it —
        pressed, typed in, or chosen from. Pressing one does nothing the page
        shows ("Choose Please Select City did not work"), so it is always a
        choice among the list's own options: made by itself when the goal or
        a kept detail names one of them; else asked, as buttons when there are
        a few, or as a box that accepts only the list's own words when there
        are many (a city among 128)."""
        el = choice.element
        if (self.page is None or el is None or el.tag != "select"
                or choice.action.action not in ("click", "select", "type", "ask")):
            return None
        try:
            found = await resolve(self.page, elements, el.id).evaluate(_OPTIONS_JS, timeout=3000)
        except Exception:  # noqa: BLE001 - not a list we can read: left to the model
            return None
        options = [o for o in dict.fromkeys(found or []) if o]
        if len(options) < 2:
            return None
        index = next((i for i, e in enumerate(elements) if e.id == el.id), 0)
        before = elements[index - 1] if index else None
        name = _without_icons(el.label) or (_without_icons(before.label) if before is not None
                                            and before.tag == "label" else "") or el.name or "one"
        plain_options = {_plain(o): o for o in options}

        def option_for(text: str | None) -> str | None:
            return plain_options.get(_plain(text or "")) if text else None

        chosen = option_for(choice.action.value) if choice.action.action in ("select", "type") \
            else None
        if chosen is not None and not _said_in(chosen, self._task.goal):
            # The model's own pick, not the goal's: only for a list that is not
            # about the person (a size, a class) is that its call; a city or
            # anything of theirs is asked.
            if profilelib.kind_of(name, el.name) is not None:
                chosen = None
        detail = profilelib.kind_of(name, el.name)
        if chosen is None and detail is not None:
            saved = option_for(profilelib.ProfileVault().get(detail))
            if saved is not None:
                chosen = saved
                self.keep_private([saved])
        if chosen is not None:
            self._new_facts.append(Detail(label=voice.short_name(name) or name, value=chosen))
            self._made = ("select", el.role, el.label)
            return await self._shape(_Choice(
                action=Action(action="select", element_id=el.id, value=chosen,
                              reasoning="This is the one that fits."), element=el))
        question = voice.which_named(voice.short_name(name) or name)
        if len(options) <= MOST_OPTIONS:
            self._site_question = question
            self._site_element = el
            self._site_options = {f"{OPTION_ID_PREFIX}{i}": text for i, text in enumerate(options)}
            actions = [StepAction(id=key, label=text, kind="primary")
                       for key, text in self._site_options.items()]
            actions.append(voice.stop_choice())
            return Move(instruction=question, detail=voice.WHICH_ONE_SITE, operations=[],
                        expect=Expectation(), fields=[], actions=actions, question=True,
                        kind="choose")
        # Many options: a box that takes only the list's own words.
        field_id = el.name or str(el.id)
        actions = voice.actions(voice.GO_AHEAD)
        kinds: tuple = ()
        if detail is not None:
            kinds = ((field_id, detail),)
            if profilelib.ProfileVault().available:
                actions = [actions[0], StepAction(id=voice.REMEMBER_ID,
                                                  label=voice.REMEMBER_DETAIL, kind="primary"),
                           *actions[1:]]
        self._made = ("select", el.role, el.label)
        return Move(
            instruction=question, detail=voice.TYPE_AND_PICK, kind="choose",
            operations=[Operation(kind="select", target=Target(role=el.role, label=el.label),
                                  element_id=el.id, value=None, value_key=field_id,
                                  node=el.backend_node_id)],
            expect=Expectation(),
            fields=[StepField(id=field_id, label=voice.short_name(name) or name, type="text",
                              value="", options=options)],
            actions=actions, kinds=kinds)

    async def _ask_site(self, choice: "_Choice", elements: list[Element]) -> Move | None:
        """The model says a choice is the person's: read the site's own
        options for it and ask, as buttons."""
        if self.page is None or choice.element is None:
            return None
        try:
            found = await resolve(self.page, elements, choice.element.id).evaluate(
                _OPTIONS_JS, timeout=3000)
        except Exception:  # noqa: BLE001 - nothing to ask about
            return None
        options = [o for o in dict.fromkeys(found or []) if o][:MOST_OPTIONS]
        if len(options) < 2:
            return None
        question = (choice.action.reasoning or "").strip()
        if not question.endswith("?"):
            question = voice.WHICH_ONE
        self._site_question = question
        self._site_element = choice.element
        self._site_options = {f"{OPTION_ID_PREFIX}{i}": text for i, text in enumerate(options)}
        actions = [StepAction(id=key, label=text, kind="primary")
                   for key, text in self._site_options.items()]
        actions.append(voice.stop_choice())
        return Move(instruction=question, detail=voice.WHICH_ONE_SITE, operations=[],
                    expect=Expectation(), fields=[], actions=actions, question=True,
                    kind="choose")

    async def _cart_check(self, choice: "_Choice", elements: list[Element] | None = None,
                          history: list[str] | None = None) -> Move | None:
        """About to start checking out with more in the cart than the goal
        asked for: say so first, once. After "Keep only" (2026-11-28), checking
        out waits until the cart holds only that one: the model is told to
        remove the rest, a few times, then the person is asked again."""
        if (self._cart_only and self.page is not None and choice.element is not None
                and choice.action.action == "click"
                and cardlib.CHECKOUT_WORDS.search(_without_icons(choice.element.label))):
            cart = await cardlib.read_cart(self.page)
            if cart is None or cart.things <= 1:
                log.info("AI planner: the cart holds only what the person kept")
                self._cart_only = None
                return None
            if self._cart_only_told < MOST_CART_TOLD and elements is not None:
                self._cart_only_told += 1
                log.info("AI choice refused: checking out with %d things in the cart",
                         cart.things)
                moved = await self.next_move(elements, history or [],
                                             voice.keep_only_told(self._cart_only))
                # Nothing it could do is no go-ahead: the person is asked again.
                if moved is not None and not (
                        moved.operations and moved.operations[0].element_id == choice.element.id):
                    return moved
            self._cart_only = None
            self._cart_asked = False
            self.stuck_reason = None
        if (self.page is None or self._cart_asked or self._cart_ok or choice.element is None
                or choice.action.action != "click"
                or cardlib.goal_wants_many(self._task.goal)
                or not cardlib.CHECKOUT_WORDS.search(_without_icons(choice.element.label))):
            return None
        cart = await cardlib.read_cart(self.page)
        if cart is None or cart.things <= 1:
            return None
        self._cart_asked = True
        self._new_facts.append(Detail(label=voice.FACT_IN_CART, value=str(cart.things)))
        actions = voice.actions(voice.CART_GO_ON)
        actions[0] = StepAction(id=CART_GO_ID, label=voice.CART_GO_ON, kind="primary")
        if not self.item_name:
            # Added through a choice of the page's buttons, or in an earlier
            # run (2026-11-28, live Readings: only "Carry on with all of them"
            # was offered): named from the goal.
            self.item_name = self._chose_name or goal_item(self._task.goal)
        if self.item_name:
            actions.insert(0, StepAction(id=CART_ONLY_ID, kind="primary",
                                         label=voice.cart_keep_only(self.item_name)))
        return Move(instruction=voice.cart_has(cart.things), detail="; ".join(cart.names[:3]),
                    operations=[], expect=Expectation(), fields=[], actions=actions,
                    question=True, kind="confirm")

    # --- a move, in plain words, and whether it runs by itself --------------------

    def _which_detail(self, choice: "_Choice", detail: str,
                      options: list[tuple[str, str]]) -> Move:
        """Several kept values of one detail, or an address: asked as
        buttons, the kept ones and a new one (2026-11-18). Their words are the
        person's own, shown to them only; the model never sees them."""
        self._detail_element = (choice.element.role, choice.element.label)
        self._detail_options = {f"{DETAIL_ID_PREFIX}{i}": value
                                for i, (_, value) in enumerate(options)}
        self.keep_private(self._detail_options.values())
        said = profilelib.WORDS.get(detail, "this")
        actions = [StepAction(id=key, label=name, kind="primary")
                   for key, (name, _) in zip(self._detail_options, options)]
        actions.append(StepAction(id=NEW_DETAIL_ID, label=voice.new_detail(detail),
                                  kind="primary"))
        actions.append(voice.stop_choice())
        return Move(instruction=voice.which_detail(said), detail=voice.WHICH_DETAIL_DETAIL,
                    operations=[], expect=Expectation(), fields=[], actions=actions,
                    question=True, kind="choose")

    async def _shape(self, choice: "_Choice", pick: str | None = None) -> Move:
        action, element = choice.action, choice.element
        kind = "fill" if action.action == "type" else action.action
        label = _without_icons(element.label)
        # A search box is for the goal's words, whatever else its label says: OLX's own is
        # "Find Cars, Mobile Phones and more", which is no request for a phone number.
        personal = (bool(PERSONAL.search(" ".join(filter(None, [label, element.name]))))
                    and not _is_search(element))
        value = self._unmask(action.value) if kind in ("fill", "select") else None
        # The person's own details are theirs to give: a value the model made
        # up for one is dropped, and one the goal gave is shown in the box for
        # them to agree. A password is never the model's.
        given = bool(value) and _said_in(value, self._task.goal)
        if kind == "fill" and (element.is_password or (personal and not given)):
            value = None
        search = kind == "fill" and not personal and _is_search(element)
        if search and not (value or "").strip():
            # A search box chosen with nothing to type in it (2026-11-25, live
            # Readings: "I'll search the site for Gitanjali Song Offerings" and
            # no value): what the goal is about, not a question to the person.
            value = goal_search(self._task.goal, await self._site_words()) or None
        if search and value:
            self._query = value
        asks = kind == "fill" and (value is None or personal)
        field_id = element.name or str(element.id)
        # The person's own details (2026-11-17): a box for a name, a CNIC, a
        # phone, an email, an address or a city is filled from what they chose
        # to keep on this computer, by SIMBA, and never by the model. Not kept
        # yet: asked in its own screen, with a way to keep it.
        detail = (profilelib.kind_of(label, element.name, element.input_type)
                  if kind == "fill" and not element.is_password and not given
                  and not _is_search(element) else None)
        remembered = None
        # Several kept values, or an address (2026-11-18, Raham): the person's
        # to choose, with "A new address" for an order going somewhere else.
        # A new address means this order's name, phone and address are typed
        # for it alone: none of the kept ones is used without being chosen.
        recipient = self._new_recipient and detail in profilelib.RECIPIENT_KINDS
        if detail is not None and asks and pick is None and not recipient:
            kept = profilelib.ProfileVault()
            options = kept.options(detail)
            if len(options) >= 2 or (detail == "address" and options):
                return self._which_detail(choice, detail, options)
            remembered = kept.get(detail)
        elif pick is not None and pick != NEW_DETAIL_ID:
            remembered = pick
        part_said = None
        if remembered and detail == "name":
            remembered, part_said = profilelib.name_part(label, element.name, remembered)
        if remembered:
            value, asks, search = remembered, False, False
            self.keep_private([remembered])
            self._new_facts.append(Detail(label=voice.short_name(label) or label, value=remembered))
        operation = Operation(kind=kind, target=Target(role=element.role, label=element.label),
                              element_id=element.id, value=value,
                              value_key=field_id if kind == "fill" else None,
                              node=element.backend_node_id)
        operations = [operation]
        if search:
            # Typing into a search box sends the search too (2026-11-14).
            operations.append(Operation(kind="press", target=operation.target,
                                        element_id=element.id, value="Enter",
                                        node=element.backend_node_id))
        fields = [StepField(
            id=field_id, label=voice.short_name(label) or element.label,
            type="password" if element.is_password else (element.input_type or "text"),
            value="" if element.is_password else (value or ""))] if asks else []
        instruction, doing = voice.plain_move(
            kind, element.role, label, None if asks else value, search=search,
            overlay=element.overlay, password=element.is_password)
        actions = voice.actions(voice.GO_AHEAD)
        kinds: tuple = ()
        if remembered:
            said = part_said or profilelib.WORDS.get(detail, "this")
            instruction, doing = voice.typing_detail(said), voice.typing_detail_doing(said)
        elif asks and detail is not None:
            kinds = ((field_id, detail),)
            said = profilelib.WORDS.get(detail, "this")
            instruction = voice.ask_detail(said)
            # For a new address, only the address is offered to be kept, as one
            # of the person's own; the name and phone are for this order only.
            if (profilelib.ProfileVault().available
                    and (not (self._new_recipient or pick == NEW_DETAIL_ID)
                         or detail == "address")):
                actions = [actions[0], StepAction(id=voice.REMEMBER_ID,
                                                  label=voice.REMEMBER_DETAIL, kind="primary"),
                           *actions[1:]]
        if kind == "click":
            # A press that only moves a purchase on is a checklist line; the
            # loop still checks the page before believing it (`only_moves_on`).
            safe = not ((CHANGE_WORDS.search(label) and not is_stepping(label))
                        or CONSENT_WORDS.search(label))
        elif remembered:
            safe = True
        else:
            safe = bool(value) and not asks and not personal
        return Move(
            instruction=instruction,
            detail=action.reasoning,
            operations=operations,
            # The model declares no expectation, so the bar is the general one:
            # the page must actually have changed. A typed value is checked by
            # reading the field back, in loop.attempt_move.
            expect=Expectation(),
            fields=fields,
            actions=actions,
            safe=safe,
            doing=doing,
            kinds=kinds,
        )

    # --- asking the model ------------------------------------------------------

    async def _decide(self, system: str, page: str, feedback: str | None,
                      history: list[str] | None) -> Action:
        """One choice, in bounded time: a service that is slow tonight is an
        error to move on from, not a wait (`DECIDE_BUDGET_S`)."""
        try:
            return await asyncio.wait_for(super()._decide(system, page, feedback, history),
                                          DECIDE_BUDGET_S)
        except asyncio.TimeoutError as error:
            raise LLMError("no AI service answered in time") from error

    def _site_notes(self) -> str:
        """The catalogue's notes on this website, as the end of the prompt. The
        page itself always wins over them: a website changes."""
        if not self.notes:
            return ""
        return ("\n\nWhat is known about this website, from earlier tries (the page in front of "
                "you wins if it differs):\n" + self.notes)

    async def _search_by_address(self) -> _Choice | None:
        """A search the box would not take, sent by the search form's own
        address (2026-11-27, live Wikipedia and PriceOye: typing into the box
        failed twice and the run stopped). A search form that sends its words
        in the address (method GET) is read off the page, its address built
        with the words the model typed, and opened: what pressing Search would
        have done. Read-only, on this website only, once a run, never on a
        task that does something."""
        if (self._last_search is None or self._searched_by_address or self._doing()
                or self.page is None):
            return None
        self._searched_by_address = True
        try:
            form = await self.page.evaluate(SEARCH_FORM_JS)
        except Exception:  # noqa: BLE001 - no form to read: the model goes on
            return None
        if not form:
            return None
        action = urljoin(self.page.url, form["action"] or self.page.url)
        if urlsplit(action).netloc != urlsplit(self.page.url).netloc:
            return None  # a search on another website is not this one's
        pairs = [(name, value) for name, value in form["hidden"]] + [
            (form["name"], self._last_search)]
        address = action.split("?")[0] + "?" + urlencode(pairs)
        log.info("search sent by the form's own address: %s", address)
        action_ = Action(action="open", element_id=0, value=address, notes=None,
                         reasoning="The search box would not take the words, so I'm "
                                   "opening the website's search for them directly.")
        return _Choice(action=action_, element=None)  # type: ignore[arg-type]

    def _closer(self, elements: list[Element]) -> _Choice | None:
        """A pop-up in the way of a task that only looks, closed by its own
        Close, with no model call (2026-11-27: the passport run's first paid
        move closed a pop-up). Only a press that closes: never one that
        accepts or allows (consent is the person's), never on a task that
        does something (the pop-up may be the sign-in it needs), and at most
        twice a run, so a pop-up that comes back goes to the model."""
        if self._doing() or self._closed >= MOST_CLOSES:
            return None
        on_top = [e for e in usable(elements, self._failed) if e.overlay]
        if not on_top:
            return None
        close = next((e for e in on_top if e.role in ("button", "link")
                      and CLOSE_WORDS.match(_without_icons(e.label or "") or e.label or "")
                      and not CONSENT_WORDS.search(e.label or "")), None)
        if close is None:
            return None
        self._closed += 1
        log.info("pop-up closed by code: %s %r", close.role, close.label)
        action = Action(action="click", element_id=close.id, value=None,
                        reasoning="Something is covering the page, so I'm closing it first.",
                        notes=None)
        return _Choice(action=action, element=close)

    def _as_shown(self, parts: list[str], ties: list) -> str | None:
        """The answer with each part the page does not show word for word put
        in the page's own words (2026-11-27), or None when one is not on the
        page at all. A part with a name keeps the name only if the page puts it
        right before the value; otherwise the value alone."""
        if self._content is None:
            return None
        fixed: list[str] = []
        for part, tied in zip(parts, ties):
            if tied is not None:
                fixed.append(part)
                continue
            whole = self._content.as_shown(part)
            if whole is not None:
                fixed.append(whole)
                continue
            label, mark, value = part.rpartition(LABEL_MARK)
            shown = self._content.as_shown(value) if mark else None
            if shown is None:
                return None
            named = f"{label.strip()}{LABEL_MARK}{shown}"
            if tie(self._content, named) is None:
                # The value is there under another name: never kept bare, or a
                # test date given as the deadline would pass (test_labelled_answer).
                return None
            fixed.append(named)
        return ANSWER_SEPARATOR.join(fixed) if fixed else None

    async def _picture(self, elements: list[Element]) -> bytes | None:
        """The page as it looks, each listed element numbered on it, nothing
        private in it (`browser.picture_for_model`, 2026-11-28)."""
        if self.page is None or not picture_wanted():
            return None
        marks = [[e.id, *e.rect] for e in usable(elements, self._failed)
                 if e.rect and e.rect[2] > 0 and e.rect[3] > 0]
        if self._kept is None:
            self._kept = privacy.kept_details()
        if self._name_words is None:
            self._name_words = privacy.kept_name_words()
        secrets = sorted({*self._private, *self._kept, *(self._name_words or ())}, key=len,
                         reverse=True)
        shot = await picture_for_model(self.page, marks, [s for s in secrets if len(s) >= 3])
        log.info("AI planner: %s", f"picture of the page, {len(shot) // 1024} KB" if shot
                 else "no picture (a card box, or none could be had)")
        return shot

    def _offered(self, choice: "_Choice", elements: list[Element]) -> list[Element]:
        """The choices the model's question names by id (2026-11-28): each a
        listed element that can be pressed, once each, at most MOST_OPTIONS.
        Fewer than two is no choice."""
        here = {e.id: e for e in usable(elements, self._failed)}
        picked: list[Element] = []
        for key in choice.action.options or []:
            element = here.get(key)
            words = _without_icons(element.label or "") if element is not None else ""
            if (element is None or element.role in ("textbox", "searchbox", "combobox")
                    or not words.strip()
                    # Presses that do something are never options (2026-11-28,
                    # live Readings: "cart Buy Now" was offered as a format).
                    or cardlib.ADD_WORDS.search(words) or cardlib.CHECKOUT_WORDS.search(words)
                    or safety.COMMITTING_WORDS.search(words)
                    or any(_plain(e.label) == _plain(element.label) for e in picked)):
                continue
            picked.append(element)
        return picked[:MOST_OPTIONS] if len(picked) >= 2 else []

    async def _railways(self, elements: list[Element]) -> Move | None:
        """Pakistan Railways past the passenger page, by code (2026-11-28,
        `rail_checkout`, read from the website's own code): on the seat page
        once every passenger has a seat (the loop takes them), its "Submit
        orders", which holds them and keeps its final screen; on the pay page,
        "How do you want to pay?" with every way the page offers and its total,
        then that way pressed on the page and its "Pay", which keeps its final
        screen. None anywhere else, or when the page is not as read, and the
        model goes on as before."""
        if self.page is None or not self._doing() or not rail_checkout.on_railways(self.page.url):
            return None
        classes = await rail_checkout.class_dialog(self.page)
        if classes is not None and not rail_checkout.MILITARY_GOAL.search(self._task.goal or ""):
            return await self._rail_class_step(elements, classes)
        where = rail_checkout.stage(self.page.url)
        if where == "seat":
            state = await rail_checkout.seats(self.page)
            if state is None or state.unseated or not state.submit:
                return None
            return await self._press_rail(elements, rail_checkout.SUBMIT_WORDS,
                                          "Your seat is chosen. This holds it for you as an "
                                          "order; nothing is paid yet.")
        if where != "pay":
            return None
        shown = await rail_checkout.ways_shown(self.page)
        if shown is None or not shown.ways or shown.paying:
            return None
        if self._rail_way is not None:
            way, self._rail_way = self._rail_way, None
            if not await rail_checkout.choose_way(self.page, way):
                self.stuck_reason = voice.RAIL_WAY_NOT_TAKEN
                return None
            self._rail_way_taken = True
        if self._rail_way_taken:
            return await self._press_rail(elements, rail_checkout.PAY_BUTTON_WORDS,
                                          "This is the way you chose to pay.")
        if self._rail_asked:
            return None
        self._rail_asked = True
        self._rail_ways = {way.key: way for way in shown.ways}
        actions = [StepAction(id=way.key, label=way.button, kind="primary")
                   for way in shown.ways]
        actions.append(voice.stop_choice())
        log.info("AI planner: Railways' ways to pay asked, %d ways", len(shown.ways))
        return Move(instruction=voice.PAY_HOW, detail=voice.rail_pay_detail(shown.time),
                    operations=[], expect=Expectation(), fields=[], actions=actions,
                    question=True, kind="choose")

    async def _rail_date(self) -> str | None:
        """The goal's day of travel in Pakistan Railways' date picker, set by
        code on every page that shows it and holds another day (2026-11-30,
        live: the model pressed "29" for 8 December in a calendar of bare
        numbers). Before the model's move, so a wrong press is put right before
        a search. The stop to say when the website does not sell that day."""
        wanted = contract.intent_of(self._task.goal or "", kind="travel").wanted.get("date")
        if not wanted or self.page is None:
            return None
        done = await rail_checkout.set_date(self.page, wanted)
        if not done.found:
            return None
        day = datetime.date.fromisoformat(wanted)
        said = f"{day.day} {day.strftime('%B %Y')}"
        if not done.open:
            log.info("AI planner: Railways does not sell tickets for the goal's day")
            return voice.rail_date_not_open(said)
        if done.changed:
            log.info("AI planner: Railways' date set by code (shown %s)", done.shown or "-")
        return None

    async def _rail_sign_in_first(self) -> Move | None:
        """A Pakistan Railways booking starts with the person signed in
        (2026-11-30, Raham, after a live run chose the train, met the sign-in
        at the class's Confirm, and after it had to choose the stations again).
        Asked of the website once, before the first move: not signed in, its
        own sign-in page opens, which the loop hands to the person, and which
        brings them back to the ticket page. A look-up never asks."""
        if (self._rail_sign_in_asked or self.page is None or not self._doing()
                or not rail_checkout.on_railways(self.page.url)):
            return None
        self._rail_sign_in_asked = True
        if await rail_checkout.signed_in(self.page) is not False:
            return None  # signed in, or the website will not say: go on
        log.info("AI planner: a Railways booking, not signed in: its sign-in first")
        return Move(instruction=voice.RAIL_SIGN_IN_OPENING, detail="",
                    operations=[Operation("open", Target("page", voice.RAIL_SIGN_IN_OPENING),
                                          value=rail_checkout.login_url(self.page.url))],
                    expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                    safe=True, doing=voice.RAIL_SIGN_IN_OPENING, kind="read")

    async def _rail_unpaid_step(self) -> Move | None:
        """The unpaid order in the way of a booking (2026-11-29): its list
        read, the person asked whether to cancel it, with the website's own
        limit said first; on their word, its own Cancel and "Yes" pressed, and
        the booking page opened again. None when there is nothing to do."""
        page = self.page
        if page is None or self._rail_unpaid is None:
            return None
        if self._rail_unpaid == "open" and rail_checkout.on_undone(page.url):
            orders = await rail_checkout.unpaid_orders(page)
            minutes, cancels = await rail_checkout.order_rules(page)
            if not orders:
                self._rail_unpaid = None
                self.stuck_reason = voice.rail_unpaid_order(minutes, cancels)
                return None
            order = orders[0]
            self._rail_orders = {order.key: order}
            self._rail_unpaid = "asked"
            log.info("AI planner: the person asked whether to cancel an unpaid order")
            return Move(instruction=voice.RAIL_CANCEL_ASK,
                        detail=voice.rail_cancel_detail(order.summary or order.order_no,
                                                        minutes, cancels),
                        operations=[], expect=Expectation(), fields=[],
                        actions=[StepAction(id=order.key, label=voice.RAIL_CANCEL_BUTTON,
                                            kind="primary"), voice.stop_choice()],
                        question=True, kind="confirm")
        if self._rail_unpaid == "cancel" and self._rail_to_cancel is not None:
            order, self._rail_to_cancel = self._rail_to_cancel, None
            self._rail_unpaid = None
            self._rail_cancelled += 1
            if not await rail_checkout.cancel_unpaid(page, order):
                self.stuck_reason = voice.RAIL_CANCEL_NOT_TAKEN
                return None
            self._rail_confirms = 0
            back = self._rail_resume or rail_checkout.RAILWAYS_BUY_URL
            return Move(instruction=voice.RAIL_BACK_TO_BOOKING, detail="",
                        operations=[Operation("open", Target("page", voice.RAIL_BACK_TO_BOOKING),
                                              value=back)],
                        expect=Expectation(), fields=[], actions=voice.actions(voice.GO_AHEAD),
                        safe=True, doing=voice.RAIL_BACK_TO_BOOKING, kind="read")
        if self._rail_unpaid == "asked":
            # Asked, and answered with anything but its Cancel: the loop stops on
            # Stop; anything else is not a yes.
            self._rail_unpaid = None
            self.stuck_reason = voice.rail_unpaid_order(*await rail_checkout.order_rules(page))
        return None

    async def _rail_class_step(self, elements: list[Element],
                               classes: list[rail_checkout.SeatClass]) -> Move | None:
        """Pakistan Railways' "Select Seat Type", by code (2026-11-29, live: the
        model opened the military Rank twice, guessed the class under "Economy
        sold out", and never learned why Confirm did nothing). The class the
        goal names, when it is open; otherwise the person chooses among the
        open ones, with their fares; none open, and the run says so. Then the
        dialog's own Confirm, which the loop presses and checks (a refusal, such
        as an order not yet paid, is read in `next_move`). Rank is never
        touched: it is for the forces only (`MILITARY_GOAL`)."""
        open_ = [c for c in classes if not c.sold_out]
        if not open_:
            log.info("AI planner: every class on this train is sold out")
            self.stuck_reason = voice.RAIL_ALL_SOLD_OUT
            return None
        wanted = contract.class_in(self._task.goal or "")
        pick: rail_checkout.SeatClass | None = None
        if self._rail_class is not None:
            chosen, self._rail_class = self._rail_class, None
            pick = next((c for c in open_ if c.name == chosen.name), None)
            if pick is None:
                self.stuck_reason = voice.RAIL_CLASS_NOT_TAKEN
                return None
        elif self._rail_class_done is not None:
            pick = next((c for c in open_ if c.name == self._rail_class_done), None)
        elif wanted is not None:
            pick = next((c for c in open_ if contract.class_in(c.name) == wanted), None)
        if pick is None:
            if self._rail_class_asked:
                return None
            self._rail_class_asked = True
            self._rail_classes = {c.key: c for c in open_}
            actions = [StepAction(id=c.key, label=c.button, kind="primary") for c in open_]
            actions.append(voice.stop_choice())
            log.info("AI planner: Railways' classes asked, %d open of %d", len(open_), len(classes))
            return Move(instruction=voice.RAIL_CLASS_ASK,
                        detail=voice.rail_class_detail([c.name for c in classes if c.sold_out],
                                                       wanted),
                        operations=[], expect=Expectation(), fields=[], actions=actions,
                        question=True, kind="choose")
        if not await rail_checkout.pick_class(self.page, pick):
            self.stuck_reason = voice.RAIL_CLASS_NOT_TAKEN
            return None
        if self._rail_class_done is None:
            if wanted is not None and contract.class_in(pick.name) == wanted:
                self._new_facts.append(Detail(label=voice.FACT_CLASS, value=pick.name))
            if pick.fare:
                self._new_facts.append(Detail(label=voice.FACT_PRICE, value=pick.fare))
        self._rail_class_done = pick.name
        # Confirm pressed twice and the dialog still open, with no refusal read:
        # said, not pressed a third time.
        self._rail_confirms += 1
        if self._rail_confirms > 2:
            self.stuck_reason = voice.RAIL_CLASS_NOT_TAKEN
            return None
        return await self._press_rail(elements, rail_checkout.CONFIRM_WORDS,
                                      f"{pick.name} is chosen; Confirm opens the passenger page.")

    async def _press_rail(self, elements: list[Element], words: re.Pattern,
                          reasoning: str) -> Move | None:
        """The page's own button with these words, as a move the loop gates."""
        button = next((e for e in usable(elements, self._failed)
                       if e.role in ("button", "link")
                       and words.match(_without_icons(e.label or "") or e.label or "")), None)
        if button is None:
            return None
        self._made = ("click", button.role, button.label)
        return await self._shape(_Choice(
            action=Action(action="click", element_id=button.id, reasoning=reasoning),
            element=button))

    def _pay_question(self, ways: list[Element]) -> Move:
        """"How would you like to pay?" with the ways the page shows."""
        self._method_asked = True
        self._method_options = {}
        for element in ways:
            if element.label not in {w.label for w in self._method_options.values()}:
                self._method_options[voice.PAY_ID_PREFIX + str(element.id)] = element
        actions = [StepAction(id=key, label=voice.short_name(_without_icons(e.label))
                              or e.label, kind="primary")
                   for key, e in self._method_options.items()]
        actions.append(voice.stop_choice())
        log.info("AI planner: the person asked how to pay, %d ways", len(self._method_options))
        return Move(instruction=voice.PAY_HOW, detail=voice.PAY_HOW_DETAIL, operations=[],
                    expect=Expectation(), fields=[], actions=actions, question=True,
                    kind="choose")

    def _change_way(self, elements: list[Element]) -> Element | None:
        """The page's own "Change" for the way to pay, if not pressed yet."""
        if self._way_looked:
            return None
        return next((e for e in usable(elements, self._failed) if e.role in ("button", "link")
                     and CHANGE_WAY_WORDS.search(_without_icons(e.label or ""))), None)

    async def _choose(self, elements: list[Element], history: list[str],
                      setback: str | None) -> _Choice | None:
        """One action, retried once with the error fed back; an answer only
        if the page says it, word for word; an element only if it was listed."""
        feedback = setback
        valid = {element.id: element for element in usable(elements, self._failed)}
        closer = self._closer(elements)
        if closer is not None:
            return closer
        if setback:
            by_address = await self._search_by_address()
            if by_address is not None:
                return by_address
        if self._compares():
            await self._harvest()
            settled = self._decided_by_code()
            if settled is not None:
                return settled
        page = (render_page(elements, self._failed, on_top=ON_TOP_BANNER)
                + "\n\nWhat the page says:\n" + render_content(self._content, goal=self._task.goal)
                + self._collected() + self._chosen_note())
        self._shot = await self._picture(elements)
        unanswered = 0
        refused = False
        no_model = False
        named_nothing = 0
        self._nowhere = False
        for _ in range(2):
            self.calls_made += 1
            try:
                action = await self._decide(self._system(), page, feedback, history)
            except LLMError as error:
                unanswered += 1
                feedback = str(error)
                refused = refused or bool(KEY_REFUSED.search(feedback))
                no_model = no_model or bool(MODEL_REFUSED.search(feedback))
                log.info("AI choice refused: no usable reply (%.60s)", feedback)
                continue
            if self._compares():
                self._keep_notes(action.notes)
            if action.action == "answer":
                said = (action.value or "").strip()
                parts = answer_parts(said)
                ties = [tie(self._content, part) or self._from_evidence(part)
                        for part in parts]
                if parts and all(t is not None for t in ties):
                    return _Choice(action=action, element=None)  # type: ignore[arg-type]
                repaired = self._as_shown(parts, ties)
                if repaired is not None:
                    # Retyped loosely, kept in the page's own words: no second call.
                    log.info("AI answer kept in the page's own words")
                    action = action.model_copy(update={"value": repaired})
                    return _Choice(action=action, element=None)  # type: ignore[arg-type]
                bad = next((p for p, t in zip(parts, ties) if t is None), said)
                label, mark, value = " ".join(bad.split()).rpartition(LABEL_MARK)
                if (mark and label and self._content is not None
                        and self._content.shows(value.strip())):
                    # The value is there, under another name (2026-11-22: the
                    # December test's date given as the deadline to apply).
                    log.info("AI choice refused: a value under a name the page does not give it")
                    feedback = (f'"{value.strip()}" is on the page, but "{label.strip()}" is not '
                                'the name right before it. Give each value under the name the '
                                'page puts right before it, or find the value that name has.')
                    continue
                log.info("AI choice refused: its answer is not on the page word for word")
                feedback = (f'"{said}" is not on the page word for word. Copy the answer '
                            'exactly from "What the page says", or act to find it.')
                continue
            if action.action == "open":
                address = (action.value or "").strip()
                if not self._may_open(address):
                    log.info("AI choice refused: an address the notes do not give")
                    feedback = ("Open only an address written in what is known about this "
                                "website, exactly as written, and only once. Otherwise use "
                                "the page's own links.")
                    continue
                return _Choice(action=action, element=None)  # type: ignore[arg-type]
            if action.element_id not in valid:
                log.info("AI choice refused: %s element %s is not in the list", action.action, action.element_id)
                named_nothing += 1
                feedback = (f"element_id {action.element_id} is not in the list. Choose an "
                            "id from the list of elements, exactly as it is numbered there.")
                # A page with no form yet (Daewoo's search needs a sign-in): name
                # the way in, from what is listed (2026-11-17).
                ways = [f"{e.id}. {e.role} {_label(e.label)!r}" for e in usable(elements, self._failed)
                        if e.role in ("link", "button") and WAY_IN.search(e.label or "")][:3]
                if ways:
                    feedback += (" The page shows no form for the goal yet. It may need a sign-in "
                                 "or a booking page first: " + "; ".join(ways) + ".")
                continue
            chosen = valid[action.element_id]
            if (action.action == "click" and _plain(chosen.label or "") in self._broken):
                feedback = ("That link leads to \"Page not found\". Find the page another way.")
                continue
            if (action.action == "click" and chosen.role == "link" and self.page is not None
                    and await _opens_a_picture(self.page, elements, chosen)):
                # The passports home page's "Fee" opens a picture of the fee
                # table in a box that will not close (BUGS.md W3, 2026-11-18/19):
                # a picture's words cannot be read or checked.
                log.info("AI choice refused: a link that opens a picture")
                feedback = (f'"{_label(chosen.label)}" opens a picture, not text: its words '
                            "cannot be read or checked. Find the page that states it in text, "
                            "or the address written in what is known about this website.")
                continue
            if (action.action == "type" and not (action.value or "").strip()
                    and not self._doing() and not chosen.is_password
                    and profilelib.kind_of(_without_icons(chosen.label), chosen.name,
                                           chosen.input_type) is None):
                # Live OLX, 2026-11-26: a reading task "typed" nothing into a
                # price box, and the run waited for the person to type it.
                log.info("AI choice refused: an empty value on a task that only reads")
                feedback = ("This task only reads: type a value the task gives, or choose "
                            "another action. Never leave a box for the person to fill.")
                continue
            if (action.action == "type" and not self._doing()
                    and not _is_search(chosen) and not chosen.is_password
                    and profilelib.kind_of(_without_icons(chosen.label), chosen.name,
                                           chosen.input_type) is not None):
                # A look-up needs none of the person's details (Chughtai Lab,
                # 2026-11-18: their email was typed into the page's newsletter box).
                log.info("AI choice refused: a look-up typing the person's details")
                feedback = ("The goal only looks something up. Never type the person's name, "
                            "email, phone or address into a box (a newsletter box, a contact "
                            "form). Use the website's search box or its links to find it.")
                continue
            if (self._added and action.action == "click"
                    and cardlib.ADD_WORDS.search(_without_icons(chosen.label))
                    and not cardlib.goal_wants_many(self._task.goal)):
                # One item, unless the goal asked for more (2026-11-17): on
                # Readings two matching books went into the cart.
                log.info("AI choice refused: a second add to the cart")
                feedback = ("One item is already in the cart and the goal asks for one. "
                            "Never add another. Go on to the cart and check out.")
                continue
            if (self._opened and action.action == "click" and chosen.overlay
                    and voice.CLOSE_WORDS.match(_without_icons(chosen.label) or "")):
                # Its own last press opened this; closing it undoes that press.
                # Flash-Lite did exactly this on Readings' sign-up form, in the
                # real window (EVALUATION.md, 2026-11-15a).
                feedback = ("Your own last action opened this dialog. Closing it would undo "
                            "that. Use what is in it: fill in its boxes or press its buttons.")
                continue
            if (action.action == "click" and self.page is not None and self._form_checks < 3
                    and SENDS_FORM.search(_without_icons(chosen.label) or "")):
                # Every required box is filled before a form is sent on (B4,
                # 2026-11-18); a box left empty is the model's to fill, not the page's
                # message to scold. Three checks a run, then the page decides.
                empty = await empty_required_boxes(resolve(self.page, elements, chosen.id))
                if empty:
                    self._form_checks += 1
                    log.info("AI choice refused: %d required boxes empty", len(empty))
                    feedback = ("This form still has required boxes that are empty: "
                                + ", ".join(empty) + ". Fill them in or choose them first, "
                                "then press this.")
                    continue
            # A question whose answers are the classes is about the class, even
            # tied to the Rank box beside them (2026-11-28 live: "Economy is sold
            # out, AC Lower is left: that one, or stop?" was refused with the
            # Rank, and the class check then stopped the run unasked).
            about_class = action.action == "ask" and any(
                valid[o].role == "radio" for o in (action.options or []) if o in valid)
            if (self.page is not None and rail_checkout.on_railways(self.page.url)
                    and not about_class
                    and not rail_checkout.MILITARY_GOAL.search(self._task.goal or "")
                    and await rail_checkout.military_box(resolve(self.page, elements, chosen.id))):
                # Raham, 2026-11-28 live: the class dialog's Rank list was opened
                # and asked about ("Which rank number?"); 02 chosen, the passenger
                # page then wanted a Military Coupon and the run could not go on.
                # A rank is for the forces only; a civilian goes on without one.
                log.info("AI choice refused: Railways' Rank, for military passengers only")
                feedback = (f'"{_label(chosen.label)}" is the Rank (or its Count or Military '
                            "Coupon), only for military passengers. This person is not one: "
                            "leave it empty and never ask about it. Choose the class and "
                            "press Confirm, or press Next.")
                continue
            return _Choice(action=action, element=chosen)
        self.stuck_reason = (voice.AI_MODEL_REFUSED if no_model else voice.AI_REFUSED
                             if refused else voice.AI_TOO_SLOW)            if unanswered == 2 else voice.AI_COULD_NOT
        self._nowhere = named_nothing == 2
        return None


class OpenGoalBrief:
    """What a goal with no plan asks before anything is touched (2026-11-14):
    one read-back, one yes. `loop.run_brief` asks it with the site already
    open, and then runs the planner this settles on.

    `reader` says the goal back in one sentence (`restate`); a quick model is
    enough for it. With none, or no usable sentence in time, the person's own
    words are read back."""

    gave_up: str | None = None

    def __init__(self, provider: Provider, goal: str, site_name: str, *,
                 steps: int, auto: bool = True, reader: Provider | None = None,
                 notes: str = "", recipes: "recipelib.RecipeStore | None" = None,
                 spec: "task_spec.TaskSpec | None" = None) -> None:
        self.goal = goal
        #: The goal as the model read it (2026-11-26): its `outcome` is the
        #: read-back, so no second call says the goal back.
        self.spec = spec
        self._notes = notes
        self._recipes = recipes
        self.estimated_steps = steps
        self._provider = provider
        self._reader = reader
        self._site = site_name
        self._auto = auto
        self._sentence: str | None = None
        self._agreed = False
        self.planner: OpenGoalPlanner | None = None

    async def prepare(self, page) -> None:  # noqa: ARG002 - nothing on the page is read
        if self.spec is not None:
            self._sentence = voice.spec_read_back(self.spec.outcome, self._site)
        elif self._reader is not None:
            self._sentence = await restate(self._reader, self.goal, self._site)

    def question(self) -> Move | None:
        if self._agreed:
            return None
        words = (voice.open_read_back(self._sentence) if self._sentence
                 else voice.plain_read_back(self.goal, self._site))
        return Move(instruction=words, detail=voice.READ_BACK_DETAIL, operations=[],
                    expect=Expectation(), fields=[], actions=voice.read_back_actions(),
                    question=True, kind="confirm")

    def answered(self, action_id: str, input_values: dict[str, str]) -> None:  # noqa: ARG002
        self._agreed = action_id == voice.CONFIRM_ID

    def settle(self) -> tuple[OpenGoalPlanner, Task]:
        task = Task(goal=self.goal, estimated_steps=self.estimated_steps, success=None,
                    about=About(), spec=self.spec)
        # Asked to confirm every move: the answer is asked about too, as it
        # was until 2026-11-14.
        self.planner = OpenGoalPlanner(self._provider, task, ask_answer=not self._auto,
                                       notes=self._notes, recipes=self._recipes)
        return self.planner, task
