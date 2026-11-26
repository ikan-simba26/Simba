"""An AI key that is refused says so (2026-11-25, evening, live).

The OpenRouter key reached its spending limit ($1.00 of $1.00, "does not
reset") during the live Railways booking: every call came back HTTP 403 in
under a second, and SIMBA said "The AI service is taking too long to answer
just now", which sent the person to wait rather than to the key's settings.
"""

from backend.orchestrator import voice
from backend.orchestrator.llm import LLMError
from backend.orchestrator.test_calm_planner import go, shop  # noqa: F401


class Refused:
    label = "OpenRouter"

    def __init__(self, said: str) -> None:
        self.said = said

    async def decide(self, *args, **kwargs):
        raise LLMError(self.said)


LIMIT = ("OpenAI-compatible call failed: Error code: 403 - {'error': {'message': 'Key limit "
         "exceeded (total limit).', 'code': 403}}")


def test_a_key_over_its_limit_is_said_as_such_not_as_slow(shop):  # noqa: F811
    person = go(shop, Refused(LIMIT))
    said = str(person.sent[-1])
    assert voice.AI_REFUSED in said and voice.AI_TOO_SLOW not in said


def test_a_key_not_accepted_is_said_the_same_way(shop):  # noqa: F811
    person = go(shop, Refused("OpenAI-compatible call failed: Error code: 401 - "
                              "{'error': {'message': 'No auth credentials found'}}"))
    assert voice.AI_REFUSED in str(person.sent[-1])


def test_a_timeout_is_still_slow(shop):  # noqa: F811
    person = go(shop, Refused("OpenAI-compatible call failed: timed out"))
    assert voice.AI_TOO_SLOW in str(person.sent[-1])
