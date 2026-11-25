"""Stop while a step is on screen (2026-11-24, the reliability sprint,
Mission 3; BUGS.md B3's note).

`task.cancel` was ignored while the loop waited for the answer to a step, a
question or a final screen: `Connection.receive` skipped any message that was
not the answer, so the overlay's Stop did nothing until the person also
pressed a button on the step. Now a cancel that arrives while an answer is
awaited is that answer: Stop (`voice.CANCEL_ID`), which every caller already
treats as the person stopping, and on a final screen as not "Do it".
"""

import asyncio
import json

from backend.orchestrator import voice
from backend.orchestrator.loop import Connection


class Socket:
    def __init__(self, messages: list[dict]) -> None:
        self.messages = [json.dumps(m) for m in messages]

    async def receive_text(self) -> str:
        return self.messages.pop(0)

    async def send_text(self, text: str) -> None:  # noqa: ARG002
        return None


def answer(messages: list[dict], step_index: int = 3) -> dict:
    connection = Connection(Socket(messages), task_id="t")
    return asyncio.run(connection.receive("step.response", step_index=step_index))


def test_a_cancel_while_a_step_waits_is_its_stop() -> None:
    got = answer([{"type": "task.cancel", "payload": {}}])
    assert got["type"] == "step.response"
    assert got["payload"]["action_id"] == voice.CANCEL_ID
    assert got["payload"]["step_index"] == 3


def test_the_answer_itself_still_comes_through() -> None:
    got = answer([{"type": "telemetry", "payload": {}},
                  {"type": "step.response", "payload": {"step_index": 3, "action_id": "confirm"}}])
    assert got["payload"]["action_id"] == "confirm"


def test_a_cancel_is_not_turned_into_anything_when_it_is_what_is_awaited() -> None:
    connection = Connection(Socket([{"type": "task.cancel", "payload": {}}]), task_id="t")
    got = asyncio.run(connection.receive(("handover.done", "task.cancel")))
    assert got["type"] == "task.cancel"
