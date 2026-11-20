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
    command line, and SIMBA's own words when it stopped. Never what is on the
    website, never the person's details;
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
#: SIMBA's own final-screen words (`voice.FINAL_WAITS`).
FINAL_MARK = "Nothing happens until you choose"
#: A closing screen: the task has ended, one way or another.
CLOSED = re.compile(r"Back to start|Start again|Try another", re.I)
#: SIMBA stopping, in its own words (`voice`): a failure, unless the task expects it.
STOPPED = re.compile(r"I couldn't|didn't take it|has not confirmed|I didn't do it|"
                     r"Nothing was changed|I ran out of steps|I stopped", re.I)
#: The overlay's notice for one step that failed and was carried on from
#: (`copy.ts`, `skipped`): not a stop (2026-11-19).
CARRIED_ON = re.compile(r"I couldn't do that\. I'm carrying on\.", re.I)


def _stopped(screen: str) -> "re.Match[str] | None":
    return STOPPED.search(CARRIED_ON.sub("", screen))


@dataclass
class Task:
    name: str
    goal: str
    passes_when: str
    expect: str
    answers: list[str] = field(default_factory=list)
    kind: str = "look-up"
    #: When or how a task is meant to be run, for the person reading the file.
    note: str = ""


@dataclass
class Result:
    task: str
    run: int
    passed: bool
    ended: str          # "final", "answer", "stopped", "timeout", "error"
    seconds: float
    model: str
    restarted: bool
    said: str = ""      # SIMBA's own sentence when it stopped; never the website's text
    when: str = ""


def load(path: Path = TASKS) -> list[Task]:
    rows = json.loads(path.read_text(encoding="utf-8"))["tasks"]
    return [Task(**row) for row in rows]


def judge(task: Task, screen: str, final: bool, closed: bool) -> tuple[bool, str]:
    """How a run ended, and whether that is a pass. Pure: tested on its own."""
    if final:
        ended = "final"
    elif closed and _stopped(screen):
        ended = "stopped"
    elif closed:
        ended = "answer"
    else:
        return False, "timeout"
    passed = ended == task.passes_when and bool(re.search(task.expect, screen))
    return passed, ended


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


def _press(page, words: str) -> bool:
    if NEVER.match(words.strip()):
        return False
    button = page.get_by_role("button", name=words, exact=False)
    if button.count() and button.first.is_visible():
        button.first.click()
        return True
    return False


def _press_exact(page, words: str) -> bool:
    button = page.get_by_role("button", name=words, exact=True)
    if button.count() and button.first.is_visible():
        button.first.click()
        return True
    return False


def _home(page) -> bool:
    for _ in range(4):
        for words in ("Don't do it", "Back to start", "Stop this", "Stop"):
            button = page.get_by_role("button", name=words, exact=True)
            if button.count() and button.first.is_visible():
                button.first.click()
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
    final = closed = False
    while time.monotonic() - started < limit_s and time.monotonic() - changed < quiet_s:
        page.wait_for_timeout(1500)
        screen = page.evaluate("() => document.body.innerText")
        if screen != last:
            last, changed = screen, time.monotonic()
        final = FINAL_MARK in screen
        buttons = _visible_buttons(page)
        closed = any(CLOSED.search(b) for b in buttons)
        if final or closed:
            break
        if answers and answers[0] == "@first-card":
            card = page.locator("[data-testid=card]")
            if card.count():
                # A press right after the cards appear can be ignored by the
                # overlay's press guard (STATUS.md, Aly): wait, press, and count
                # it only once the screen has moved on (2026-11-18, live).
                page.wait_for_timeout(1500)
                try:
                    card.first.click(timeout=5000)
                except PlaywrightError:
                    # Still arriving (disabled, moving) or gone: look again
                    # (2026-11-20: an uncaught timeout here ended the batch).
                    continue
                page.wait_for_timeout(2500)
                if not page.locator("[data-testid=card]").count():
                    answers.pop(0)
                changed = time.monotonic()
                continue
        if answers and any(b.lower().startswith(answers[0].lower()) for b in buttons):
            if _press(page, answers[0]):
                answers.pop(0)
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
    passed, ended = judge(task, last, final, closed)
    said = stop_sentence(last) if ended in ("stopped", "timeout") else ""
    if final:
        _press_decline(page)
    return Result(task.name, number, passed, ended, seconds, model, restarted, said,
                  dt.datetime.now().isoformat(timespec="seconds"))


def _press_decline(page) -> None:
    """Leave a final screen the only safe way: Don't do it."""
    button = page.get_by_role("button", name="Don't do it", exact=True)
    if button.count():
        button.first.click()
        page.wait_for_timeout(1500)


def table(results: list[Result]) -> str:
    """One line per task: passes of runs, median seconds, how the others ended."""
    lines = ["| Task | Passed | Median s | Other endings |", "|---|---|---|---|"]
    for name in dict.fromkeys(r.task for r in results):
        mine = [r for r in results if r.task == name]
        times = sorted(r.seconds for r in mine)
        median = times[len(times) // 2] if times else 0
        others = ", ".join(f"{r.ended}" for r in mine if not r.passed) or "-"
        lines.append(f"| {name} | {sum(r.passed for r in mine)} of {len(mine)} | "
                     f"{median:.0f} | {others} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--only", nargs="*", help="task names to run")
    parser.add_argument("--model", required=True, help="the model the stack is using")
    parser.add_argument("--restarted", action="store_true",
                        help="say the stack was restarted before this batch")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    tasks = [t for t in load() if not args.only or t.name in args.only]
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / f"{dt.date.today().isoformat()}.jsonl"
    results: list[Result] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(CDP)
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
                      f"({result.ended}, {result.seconds}s) {result.said}", flush=True)
    print()
    print(table(results))
    print(f"\nWritten to {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
