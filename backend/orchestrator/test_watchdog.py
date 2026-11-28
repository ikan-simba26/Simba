"""A frozen event loop gets its stack written to the log (2026-11-27)."""

import asyncio
import logging
import time

from backend.orchestrator import watchdog


def test_a_loop_held_too_long_is_reported_with_where_it_is(monkeypatch, caplog) -> None:
    monkeypatch.setattr(watchdog, "TICK_S", 0.05)
    monkeypatch.setattr(watchdog, "FROZEN_S", 0.3)

    def held_here() -> None:
        time.sleep(1.0)  # what a freeze looks like to the loop

    async def go() -> None:
        watchdog.watch(asyncio.get_running_loop())
        await asyncio.sleep(0.1)
        held_here()
        await asyncio.sleep(0.2)

    with caplog.at_level(logging.WARNING, logger="simba.watchdog"):
        asyncio.run(go())
    said = " ".join(r.getMessage() for r in caplog.records)
    assert "backend frozen" in said and "held_here" in said
