"""A frozen backend says where it froze (2026-11-27).

On live NADRA a run went silent after a press: no log line, no time limit
firing, the overlay's spinner turning until the checker gave up. A time limit
(`asyncio.wait_for`) can only fire while the event loop runs, so silence means
the loop itself was held by something that never gave it back. This thread
asks the loop for a turn every few seconds; when none comes for `FROZEN_S`, it
writes every thread's stack to the backend log, once per freeze, so the line
that holds it is named instead of guessed. It reads stacks only: it changes
nothing, stops nothing, and costs one wake-up every `TICK_S`.
"""

from __future__ import annotations

import asyncio
import faulthandler
import logging
import threading
import time
from pathlib import Path

log = logging.getLogger("simba.watchdog")

TICK_S = 2.0
FROZEN_S = 15.0
#: Where the stacks are written first (faulthandler needs a real file), in the
#: project's ignored logs, never the system's temp folder (CLAUDE.md).
STACKS = Path(__file__).resolve().parents[2] / "logs" / "watchdog-stacks.txt"


def watch(loop: asyncio.AbstractEventLoop) -> threading.Thread:
    """Start watching `loop` from a daemon thread; returns the thread."""
    last = [time.monotonic()]

    def beat() -> None:
        last[0] = time.monotonic()

    def run() -> None:
        told = False
        while not loop.is_closed():
            try:
                loop.call_soon_threadsafe(beat)
            except RuntimeError:
                return  # the loop has closed
            time.sleep(TICK_S)
            held = time.monotonic() - last[0]
            if held > FROZEN_S and not told:
                told = True
                STACKS.parent.mkdir(parents=True, exist_ok=True)
                with STACKS.open("w+", encoding="utf-8") as stacks:
                    faulthandler.dump_traceback(file=stacks, all_threads=True)
                    stacks.seek(0)
                    log.warning("backend frozen for %.0fs; where it is:\n%s", held,
                                stacks.read()[-6000:])
            elif held <= FROZEN_S:
                told = False

    thread = threading.Thread(target=run, name="simba-watchdog", daemon=True)
    thread.start()
    return thread
