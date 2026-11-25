"""Live checks in the real SIMBA window, repeatable (2026-11-18).

Until now the live runs were a script in `.scratch/` (ignored by git), with
pass checks written by hand per batch; one of them called a right Dawn answer
a failure. This is the committed version: the tasks are data
(`tools/evaluation/live_tasks.json`), each is run N times, and every run is
judged the same way and written as one JSON line.

    .\\run.ps1                      # the stack, as usual, with its debug port
    python -m tools.evaluation.live_check --runs 10 --model "claude-haiku-5.5"
    python -m tools.evaluation.live_check --only readings-order --runs 3

What it does, and does not:

  * attaches to the SIMBA window over CDP (the overlay page only; never the
    desktop, CLAUDE.md), goes home, types the goal and presses Start;
  * presses only "Yes, go ahead", "Yes, do that", "Carry on", "No" to cookies,
    the task's own answers in order, and "@first-card" for "Which one?";
  * **never presses a final screen's buttons, Pay, or anything else**: a run
    of an order ends at its final screen, and Don't-do-it is pressed to leave
    it, so nothing is ever ordered by this script;
  * records pass or fail, how the run ended, seconds, the model named on the
    command line, SIMBA's own words when it stopped, and on a look-up the
    answer it showed (public figures such as a price or a deadline, so a
    wrong one can be read later). Never a final screen's details, never the
    person's details;
  * judges a look-up on its answer alone (the closing screen's heading,
    sentence and findings), never the whole screen, which holds the goal the
    checker typed (2026-11-22: "Find a used Suzuki Alto" passed "alto" by
    itself). A task's `expect` may be several patterns, all needed, and its
    `reject` a pattern that makes an answer wrong however right it looks
    (another edition). `checks` says whether the right answer is known
    ("answer", read off the page by a person on `checked`) or only its shape
    ("shape": a story, a listing that changes by the hour);
  * results go to `logs/live_checks/<date>.jsonl` (not committed) and a table
    is printed for EVALUATION.md.

A long-running window degraded Pakistan Railways on 18 November (BUGS.md W1):
restart the stack before a batch, and say whether it was restarted.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

REPO = Path(__file__).resolve().parents[2]
TASKS = Path(__file__).with_name("live_tasks.json")
OUT = REPO / "logs" / "live_checks"
CDP = "http://127.0.0.1:9222"

#: Pressed by itself when shown: moves SIMBA asks to carry on with.
CARRY_ON = ("Yes, go ahead", "Yes, do that", "Carry on", "Yes")
#: Never pressed by this script, whatever a task says.
NEVER = re.compile(r"^(do it|pay now|pay|book it|place order|yes, order|yes, book)$", re.I)
#: SIMBA's cookie question (`voice.ASK_COOKIES`), answered No.
COOKIE_QUESTION = "asks about cookies"
#: SIMBA handing a sign-in to the person (`voice.HELP_SIGN_IN`): as far as a
#: run goes without them (2026-11-25, Railways). Nothing is typed into it.
HANDOFF_MARK = "Please sign in to the website here"
#: SIMBA's own final-screen words (`voice.FINAL_WAITS`).
FINAL_MARK = "Nothing happens until you choose"
#: A closing screen: the task has ended, one way or another.
CLOSED = re.compile(r"Back to start|Start again|Try another", re.I)
#: SIMBA stopping, in its own words (`voice`): a failure, unless the task expects it.
STOPPED = re.compile(r"I couldn't|didn't take it|has not confirmed|I didn't do it|"
                     r"Nothing was changed|I ran out of steps|I stopped|"
                     # A website whose robots.txt says no (2026-11-25, sbp.org.pk): SIMBA
                     # refuses before opening it; recorded as a stop, not an empty answer.
                     r"asks programs like me not to use", re.I)
#: The overlay's notice for one step that failed and was carried on from
#: (`copy.ts`, `skipped`): not a stop (2026-11-19).
CARRIED_ON = re.compile(r"I couldn't do that\. I'm carrying on\.", re.I)


def _stopped(screen: str) -> "re.Match[str] | None":
    return STOPPED.search(CARRIED_ON.sub("", screen))


#: The closing screen's answer (`App.tsx` Completed), and the final screen
#: (`FinalCheck.tsx`): the parts a run is judged on.
ANSWER_JS = """() => [...document.querySelectorAll(
    '[data-testid=heading], [data-testid=explanation], [data-testid=findings]')]
  .map(e => e.innerText.trim()).filter(Boolean).join('\\n')"""
#: The final screen's sentence and details only, not its top line (which can
#: name the task). In the task frame the details are kept for screen readers
#: (`sr-only`), so they are read by their text, each "label: value".
FINAL_JS = """() => { const e = document.querySelector('[data-testid=final-check]');
  if (!e) return '';
  const said = [...e.querySelectorAll('h1, [data-testid=final-waits]')].map(x => x.innerText.trim());
  const details = [...e.querySelectorAll('[data-testid=final-details] > div')]
    .map(d => [...d.children].map(c => c.textContent.trim()).join(': '));
  return [...said, ...details].filter(Boolean).join('\\n'); }"""
#: How much of an answer a result keeps.
ANSWER_CHARS = 300
#: A final screen's lines a result may keep: the sentence, and what is being
#: done, to what, for how much (2026-11-25). Everything else is left out.
FINAL_KEEP = re.compile(r"^(I'll|I will|I'm about|Press|Item|Book|What I press|Price|Total|"
                        r"Quantity|Qty|Seat|Class|Train|Date|Fare|Paying with|Delivery|Shipping|"
                        r"In the cart|You chose|Website|Changed since)", re.IGNORECASE)
#: Never kept, whatever its label: the person's own details.
FINAL_NEVER = re.compile(r"(name|phone|mobile|email|address|cnic|city|street|house|passenger)",
                         re.IGNORECASE)


@dataclass
class Task:
    name: str
    goal: str
    passes_when: str
    #: One pattern, or several that must all be in what is judged.
    expect: str | list[str]
    answers: list[str] = field(default_factory=list)
    kind: str = "look-up"
    #: When or how a task is meant to be run, for the person reading the file.
    note: str = ""
    #: A pattern that makes what is judged wrong, whatever else it holds.
    reject: str = ""
    #: "answer": `expect` is the right answer, read off the page on `checked`.
    #: "shape": the right answer cannot be known ahead; only its form is.
    checks: str = "answer"
    checked: str = ""


@dataclass
class Result:
    task: str
    run: int
    passed: bool
    ended: str          # "final", "answer", "stopped", "timeout", "error"
    seconds: float
    model: str
    restarted: bool
    said: str = ""      # SIMBA's own sentence when it stopped
    when: str = ""
    checks: str = "answer"
    #: Why a run that ended the right way still failed: what was missing or rejected.
    why: str = ""
    #: A look-up's answer as judged, cut to ANSWER_CHARS. Never a final
    #: screen's: its details can be the person's own.
    answer: str = ""


def load(path: Path = TASKS) -> list[Task]:
    rows = json.loads(path.read_text(encoding="utf-8"))["tasks"]
    return [Task(**row) for row in rows]


def _patterns(expect: str | list[str]) -> list[str]:
    return [expect] if isinstance(expect, str) else list(expect)


def judge(task: Task, screen: str, final: bool, closed: bool,
          answer: str | None = None, handoff: bool = False) -> tuple[bool, str, str]:
    """How a run ended, whether that is a pass, and why not. Pure: tested on
    its own. `answer` is the part of the screen judged (the answer, or the
    final screen); without it, the whole screen."""
    if final:
        ended = "final"
    elif handoff:
        ended = "handoff"
    elif closed and _stopped(screen):
        ended = "stopped"
    elif closed:
        ended = "answer"
    else:
        return False, "timeout", ""
    if ended != task.passes_when:
        return False, ended, f"ended {ended}, expected {task.passes_when}"
    judged = screen if answer is None else answer
    if task.reject and (wrong := re.search(task.reject, judged)):
        return False, ended, f"rejected: {wrong.group(0)!r}"
    missing = [p for p in _patterns(task.expect) if not re.search(p, judged)]
    if missing:
        return False, ended, "missing: " + ", ".join(missing)
    return True, ended, ""


def stop_sentence(screen: str) -> str:
    """SIMBA's own stopping sentence from the screen, short; nothing else."""
    screen = CARRIED_ON.sub("", screen)
    match = STOPPED.search(screen)
    if not match:
        return ""
    start = screen.rfind("\n", 0, match.start()) + 1
    end = screen.find("\n", match.end())
    return screen[start:end if end != -1 else None].strip()[:240]


def _visible_buttons(page) -> list[str]:
    return page.evaluate(
        "() => [...document.querySelectorAll('button,[role=button]')]"
        ".filter(e => e.offsetParent !== null && !e.disabled)"
        ".map(e => (e.innerText || e.getAttribute('aria-label') || '').trim()"
        ".replace(/\\s+/g, ' ')).filter(Boolean)")


def _plain(words: str) -> str:
    """Words without case, full stops or extra spaces."""
    return " ".join(re.sub(r"[.]", "", words or "").lower().split())


def _first_shown(buttons):
    """The first of these buttons that is visible and enabled (2026-11-25):
    `.first` can be a hidden copy (the task frame keeps one for screen
    readers), and a press on it never lands; Railways' "Yes, do that" sat
    unpressed for 80 s in a live run."""
    for index in range(buttons.count()):
        button = buttons.nth(index)
        try:
            if button.is_visible() and button.is_enabled():
                return button
        except PlaywrightError:
            continue
    return None


def _landed(page) -> bool:
    """Whether the last press counted (2026-11-25): the overlay ignores a press
    on a button that has only just appeared or moved (`pressGuard.ts`) and asks
    for it again; live, "KARACHI CANTT" 407 ms after it arrived was ignored and
    the checker, taking it as given, waited 80 s for nothing."""
    page.wait_for_timeout(300)
    last = page.evaluate("() => (window.__simbaPresses || []).slice(-1)[0] || {}")
    return not last.get("ignored", False)


def _press(page, words: str) -> bool:
    if NEVER.match(words.strip()):
        return False
    button = _first_shown(page.get_by_role("button", name=words, exact=False))
    if button is not None:
        button.click()
        return _landed(page)
    return False


def _press_exact(page, words: str) -> bool:
    button = _first_shown(page.get_by_role("button", name=words, exact=True))
    if button is not None:
        button.click()
        return _landed(page)
    return False


def _home(page) -> bool:
    for _ in range(4):
        for words in ("Don't do it", "Back to start", "Stop this", "Stop"):
            button = _first_shown(page.get_by_role("button", name=words, exact=True))
            if button is not None:
                button.click()
                page.wait_for_timeout(2000)
        if page.locator("input").count():
            return True
    return bool(page.locator("input").count())


def run_once(page, task: Task, number: int, model: str, restarted: bool,
             limit_s: float = 300, quiet_s: float = 80) -> Result:
    started = time.monotonic()
    if not _home(page):
        return Result(task.name, number, False, "error", 0.0, model, restarted,
                      "could not reach the home screen", dt.datetime.now().isoformat())
    box = page.locator("input").first
    box.fill(task.goal)
    box.press("Enter")
    answers = list(task.answers)
    last, changed = "", time.monotonic()
    final = closed = handoff = False
    ticket = ""
    before_handoff = ""
    while time.monotonic() - started < limit_s and time.monotonic() - changed < quiet_s:
        page.wait_for_timeout(1500)
        screen = page.evaluate("() => document.body.innerText")
        if screen != last:
            if HANDOFF_MARK not in screen:
                before_handoff = screen
            last, changed = screen, time.monotonic()
        # The ticket as it stood last: a sign-in handed over shows only the
        # site's page, not the ticket (2026-11-25).
        ticket = page.evaluate("() => (document.querySelector('[data-testid=the-card]') "
                               "|| {}).innerText || ''") or ticket
        final = FINAL_MARK in screen
        handoff = HANDOFF_MARK in screen
        buttons = _visible_buttons(page)
        closed = any(CLOSED.search(b) for b in buttons)
        if final or closed or handoff:
            break
        # Any answer still to give that is on screen now, its words matched
        # without case or full stops (2026-11-25): the AI's station question
        # says "KARACHI CITY", the written plan's "Karachi City."; and SIMBA
        # may settle an earlier one itself, which must not block the rest.
        # Named answers come before "@first-card" (2026-11-25, final sprint:
        # the AI drew the station question as cards, and the first-card branch
        # kept clicking a hidden copy of one, never reaching "Karachi Cantt").
        pending = next((i for i, want in enumerate(answers) if want != "@first-card"
                        and any(_plain(b).startswith(_plain(want)) for b in buttons)), None)
        if pending is not None:
            want = next(b for b in buttons if _plain(b).startswith(_plain(answers[pending])))
            if _press(page, want):
                answers.pop(pending)
                changed = time.monotonic()
                continue
        if "@first-card" in answers:
            card = _first_shown(page.locator("[data-testid=card]"))
            if card is not None:
                # A press right after the cards appear can be ignored by the
                # overlay's press guard (STATUS.md, Aly): wait, press, and count
                # it only once the screen has moved on (2026-11-18, live).
                page.wait_for_timeout(1500)
                try:
                    card.click(timeout=5000)
                except PlaywrightError:
                    # Still arriving (disabled, moving) or gone: look again
                    # (2026-11-20: an uncaught timeout here ended the batch).
                    continue
                page.wait_for_timeout(2500)
                if not page.locator("[data-testid=card]").count():
                    answers.remove("@first-card")
                changed = time.monotonic()
                continue
        # The cookie question is answered No (2026-11-19): the most private
        # answer, and a check that "No" leaves the task going on.
        if COOKIE_QUESTION in screen and _press_exact(page, "No"):
            changed = time.monotonic()
            continue
        if "Which one" not in screen:
            for words in CARRY_ON:
                if words in buttons and _press(page, words):
                    changed = time.monotonic()
                    break
    seconds = round(time.monotonic() - started, 1)
    judged = page.evaluate(FINAL_JS if final else ANSWER_JS) if (final or closed) else ""
    if handoff and not final:
        # What SIMBA had done before the sign-in, in its own "So far" lines
        # ("Choosing Economy (Seat) Rs.4900.0") and its ticket: what is judged.
        # The goal is on that screen too; a task's patterns must not be in it.
        judged = "\n".join(line for line in (before_handoff + "\n" + ticket).splitlines()
                           if task.goal not in line)
    passed, ended, why = judge(task, last, final, closed, answer=judged, handoff=handoff)
    said = stop_sentence(last) if ended in ("stopped", "timeout") else ""
    if final:
        _press_decline(page)
    # Only a look-up's answer is kept: a final screen's details can be the
    # person's own (a passenger's name), and those are never written down.
    # From a final screen, only its sentence and the lines about the thing
    # itself (2026-11-25: what is ordered, how many, the price, the total,
    # how it is paid), so a run's final screen can be read later; never a
    # name, a phone, an address or any other line.
    if ended in ("final", "handoff"):
        lines = [line for line in judged.splitlines()
                 if FINAL_KEEP.match(line) and not FINAL_NEVER.search(line)]
        kept = " | ".join(" ".join(line.split()) for line in lines)[:ANSWER_CHARS]
    else:
        kept = " ".join(judged.split())[:ANSWER_CHARS] if ended == "answer" else ""
    return Result(task.name, number, passed, ended, seconds, model, restarted, said,
                  dt.datetime.now().isoformat(timespec="seconds"), task.checks, why, kept)


def _press_decline(page) -> None:
    """Leave a final screen the only safe way: Don't do it."""
    button = page.get_by_role("button", name="Don't do it", exact=True)
    if button.count():
        button.first.click()
        page.wait_for_timeout(1500)


def table(results: list[Result]) -> str:
    """One line per task: passes of runs, median seconds, how the others ended."""
    lines = ["| Task | Passed | Checked | Median s | Other endings |",
             "|---|---|---|---|---|"]
    for name in dict.fromkeys(r.task for r in results):
        mine = [r for r in results if r.task == name]
        times = sorted(r.seconds for r in mine)
        median = times[len(times) // 2] if times else 0
        others = ", ".join(f"{r.ended}" + (f" ({r.why})" if r.why else "")
                           for r in mine if not r.passed) or "-"
        checked = "shape only" if mine[0].checks == "shape" else "answer"
        lines.append(f"| {name} | {sum(r.passed for r in mine)} of {len(mine)} | "
                     f"{checked} | {median:.0f} | {others} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--cdp", default=None,
                        help="the window's debugging address, when not 9222 (the packaged app "
                             "picks a port each launch)")
    parser.add_argument("--only", nargs="*", help="task names to run")
    parser.add_argument("--tasks", type=Path, default=TASKS,
                        help="a tasks file other than live_tasks.json (2026-11-25: the "
                             "unfamiliar websites, fixed before their first run)")
    parser.add_argument("--model", required=True, help="the model the stack is using")
    parser.add_argument("--restarted", action="store_true",
                        help="say the stack was restarted before this batch")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    tasks = [t for t in load(args.tasks) if not args.only or t.name in args.only]
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / f"{dt.date.today().isoformat()}.jsonl"
    results: list[Result] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(args.cdp or CDP)
        page = next(p for c in browser.contexts for p in c.pages
                    if p.url.startswith("file:") or ":5173" in p.url)
        for number in range(1, args.runs + 1):
            for task in tasks:
                try:
                    result = run_once(page, task, number, args.model, args.restarted)
                except PlaywrightError as error:
                    # One run's trouble with the window is that run's error, not
                    # the batch's end (2026-11-20).
                    result = Result(task.name, number, False, "error", 0.0, args.model,
                                    args.restarted, str(error).splitlines()[0][:200],
                                    dt.datetime.now().isoformat(timespec="seconds"))
                results.append(result)
                with log.open("a", encoding="utf-8") as out:
                    out.write(json.dumps(asdict(result)) + "\n")
                print(f"{task.name} run {number}: {'PASS' if result.passed else 'FAIL'} "
                      f"({result.ended}, {result.seconds}s) {result.said} {result.why}".rstrip(),
                      flush=True)
    print()
    print(table(results))
    print(f"\nWritten to {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
