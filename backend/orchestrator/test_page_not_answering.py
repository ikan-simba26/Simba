"""A page that never lets itself be read stops the run, never spins forever
(2026-11-27, live NADRA: the spinner turned until the checker gave up)."""

import asyncio

import pytest

from backend.orchestrator import loop, voice


class Hanging:
    url = "https://example.test/feeStructure"

    async def title(self) -> str:
        return "Fees"

    async def evaluate(self, *args, **kwargs):
        await asyncio.sleep(3600)


def test_a_read_that_never_comes_back_is_tried_twice_then_stops(monkeypatch) -> None:
    reads = []

    async def never(page, *args, **kwargs):
        reads.append(page)
        await asyncio.sleep(3600)

    monkeypatch.setattr(loop, "read_async", never)
    monkeypatch.setattr(loop, "READ_LIMIT_S", 0.2)
    monkeypatch.setattr(loop, "SETTLE_LIMIT_S", 0.3)
    monkeypatch.setattr(loop, "SETTLE_LOOK_S", 0.05)

    class Planner:
        waits_for_page = True

    async def go():
        await loop.read_page(Hanging(), Planner())

    with pytest.raises(loop.PageNotAnswering):
        asyncio.run(asyncio.wait_for(go(), 5))
    assert len(reads) == 2


def test_the_stop_is_said_plainly() -> None:
    assert voice.PAGE_NOT_ANSWERING == (
        "The website stopped answering, so I've stopped here. Nothing was changed.")
