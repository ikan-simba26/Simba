"""The planning LLM, behind one thin interface.

One method, `decide`, takes a system prompt, a serialized page, and the goal,
and returns a structured action. Two providers implement it — Anthropic and
any OpenAI-compatible endpoint — chosen by `SIMBA_LLM_PROVIDER`.

Two rules from CLAUDE.md shape this module:

- **The model never emits a selector.** It returns an integer `element_id`
  taken from the serialized page; the orchestrator resolves it to a handle.
- **The model never sees a credential.** The serialized page carries element
  labels, never values, and the vault's values are injected by the
  orchestrator after the model has chosen. Nothing secret reaches a prompt,
  and so nothing secret reaches the transcript either.

Every prompt and response is written to `logs/` (gitignored) so a run's
reasoning can be read back afterwards.
"""

import asyncio
import base64
import contextvars
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]
#: `SIMBA_LLM_LOG_DIR` moves the transcripts: the installed app keeps them in
#: the person's profile folder (`frontend/electron/backend.ts`, 2026-11-13).
LOG_DIR = Path(os.environ.get("SIMBA_LLM_LOG_DIR") or REPO_ROOT / "logs")

ANTHROPIC_DEFAULT_MODEL = "claude-opus-5"
#: The page as the planner is shown it, JPEG bytes, for the call being made
#: (2026-11-28, `browser.picture_for_model`). Set by the planner around one
#: call, so no provider's signature changes; read by those that can see.
PICTURE: contextvars.ContextVar[bytes | None] = contextvars.ContextVar("PICTURE", default=None)


def picture_wanted() -> bool:
    """`SIMBA_PICTURE=off` sends the list alone, as before 2026-11-28."""
    return os.environ.get("SIMBA_PICTURE", "on").strip().lower() not in ("off", "0", "no")


def _sees(base_url: str | None, model: str) -> bool:
    """Whether this service and model take a picture: OpenRouter's Claude,
    GPT and Gemini models, and Anthropic itself. Free fallbacks get text."""
    if not picture_wanted():
        return False
    return bool(base_url and "openrouter" in base_url
                and re.search(r"claude|gpt-4o|gpt-5|gemini", model or "", re.IGNORECASE))


PICTURE_NOTE = ("\n\nA picture of the page as it looks now is attached. Each listed element has "
                "its id on a yellow tag at its top-left corner. Use the picture to see what is "
                "open, ticked, covered or said (a warning, a pop-up, a panel); act only with ids "
                "from the list. Grey boxes are private details or frames, hidden on purpose.")
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
MAX_TOKENS = 16000
HISTORY_LIMIT = 10  # actions kept in the prompt; see build_user_prompt
# Where a setback goes in the prompt: "above" the element list, or "after" it.
#
# An ablation switch, not a setting. Above is the design (see
# `build_user_prompt`); after is where it used to be, kept only so the two can
# be compared on a run rather than argued about. Read per call so a benchmark
# can flip arms between processes.
SETBACK_ABOVE = "above"
SETBACK_AFTER = "after"
RATE_LIMIT_RETRIES = 4  # a free tier meters per minute; wait it out
#: The longest one wait for a rate limit, whatever the server asks (2026-11-14).
MAX_WAIT_S = 20.0
#: How long one call may take before it is given up (2026-11-14). The SDK's own
#: default is ten minutes, with two silent retries on top: on 2026-11-14 single
#: planner calls took 95 to 113 seconds in the real window, with nothing in the
#: transcript between the question and the answer, and a probe that night had
#: Gemini's Flash models time out or answer 503 while Flash-Lite and Groq
#: answered in one or two seconds (EVALUATION.md, 2026-11-14c). A call that has
#: not answered by now is treated as one that cannot answer now: the chain
#: moves on. `SIMBA_LLM_TIMEOUT_S` changes it.
CALL_TIMEOUT_S = float(os.environ.get("SIMBA_LLM_TIMEOUT_S") or 10.0)
#: A provider in a chain that could not answer this many calls running is
#: rested for `REST_S`, and the calls go straight to the next (2026-11-14).
REST_AFTER = 2
#: Seconds for a provider with none after it (2026-11-26). `SIMBA_LLM_LONE_TIMEOUT_S`.
LONE_TIMEOUT_S = float(os.environ.get("SIMBA_LLM_LONE_TIMEOUT_S") or 60.0)
REST_S = 180.0

#: Which provider answered, and how long it took, in `logs/backend.log`. Never
#: a prompt, a response or a provider's own error text.
log = logging.getLogger("simba.llm")

# US dollars per million tokens, (prompt, completion). Rates move and vary by
# region, so this is a lookup to keep current rather than a source of truth —
# an unknown model costs nothing rather than guessing, and a run says so.
RATES_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-opus-5": (5.00, 25.00),
    "claude-sonnet-5": (2.00, 10.00),
    # The planner from 2026-11-26 (Raham): Sonnet 5.5, with Haiku 5.5 kept as
    # the cheaper choice. OpenRouter names them "anthropic/claude-sonnet-5.5"
    # and reports the cost it charged, which wins over this table (`_usage_of`).
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-haiku-4-5": (1.00, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
    # Free tier at time of writing; priced here at the published paid rates so
    # a run reports what it would cost rather than zero.
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-3.8-flash": (0.30, 2.50),
    "gemini-3.6-flash": (0.30, 2.50),
}


def rate_for(model: str) -> tuple[float, float] | None:
    """The table's rate for a model however a provider spells it:
    "anthropic/claude-sonnet-5.5" is "claude-sonnet-5-5"."""
    name = (model or "").strip().lower()
    if name in RATES_PER_MTOK:
        return RATES_PER_MTOK[name]
    name = name.rsplit("/", 1)[-1].split(":", 1)[0].replace(".", "-")
    return RATES_PER_MTOK.get(name)


@dataclass
class Usage:
    """What one call, or a whole run, consumed."""

    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    model: str = ""
    priced: bool = True

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, prompt: int, completion: int, model: str,
            charged: float | None = None) -> "Usage":
        """`charged`: what the provider itself says the call cost (OpenRouter
        reports it), used rather than the table when it is there."""
        rate = rate_for(model)
        self.calls += 1
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.model = model
        if charged is not None:
            self.cost_usd += charged
        elif rate is None:
            self.priced = False
        else:
            self.cost_usd += (prompt * rate[0] + completion * rate[1]) / 1_000_000
        return self

    def as_dict(self) -> dict:
        return {
            "model": self.model,
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "cost_usd": round(self.cost_usd, 6),
            "priced": self.priced,
        }

    def summary_row(self, label: str) -> str:
        """One line in EVALUATION.md's table format."""
        # Per-run costs here are fractions of a cent; four places round
        # them all to $0.0000, which reads as free rather than small.
        cost = f"${self.cost_usd:.6f}" if self.priced else "unpriced"
        return (
            f"| {label} | {self.model} | {self.calls} | {self.prompt_tokens} | "
            f"{self.completion_tokens} | {self.total_tokens} | {cost} |"
        )


def estimate_cost(prompt_tokens: int, completion_tokens: int, model: str) -> float | None:
    """Dollars for one call, or None if the model has no rate on file."""
    rate = RATES_PER_MTOK.get(model)
    if rate is None:
        return None
    return (prompt_tokens * rate[0] + completion_tokens * rate[1]) / 1_000_000


class Action(BaseModel):
    """What the model wants done next."""

    # "answer" (2026-11-13): the page shows what the goal asked for. `value` is
    # the answer copied exactly from the page; `element_id` is 0. The planner
    # checks the page says it before anyone sees it (`llm_loop.OpenGoalPlanner`).
    # "open" (2026-11-21): a page of the same website, at an address the
    # site's notes write; `value` is the address, `element_id` 0. Checked
    # against the notes before anything happens (`llm_loop.OpenGoalPlanner`).
    action: Literal["click", "type", "select", "answer", "ask", "open"]
    element_id: int
    value: str | None = None
    reasoning: str
    # Options this page shows, for a task that compares (2026-11-26): each
    # with the facts the task reports, copied from the page. Checked against
    # the page before they are kept (`llm_loop.OpenGoalPlanner._keep_notes`).
    notes: "list[Note] | None" = None
    # For "ask" (2026-11-28): the ids of the elements that are the choices,
    # each one the person may pick (the editions' buttons, the ways to pay).
    # SIMBA shows them as buttons and presses the one picked.
    options: "list[int] | None" = None


class NoteFact(BaseModel):
    name: str
    value: str


class Note(BaseModel):
    item: str
    facts: list[NoteFact] = []


Action.model_rebuild()


class LLMError(RuntimeError):
    """The provider could not produce a usable action."""


ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string",
                   "enum": ["click", "type", "select", "answer", "ask", "open"]},
        "element_id": {"type": "integer"},
        "value": {"type": ["string", "null"]},
        "reasoning": {"type": "string"},
        "notes": {"type": ["array", "null"], "items": {
            "type": "object",
            "properties": {
                "item": {"type": "string"},
                "facts": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}, "value": {"type": "string"}},
                    "required": ["name", "value"], "additionalProperties": False}},
            },
            "required": ["item", "facts"], "additionalProperties": False}},
        "options": {"type": ["array", "null"], "items": {"type": "integer"}},
    },
    "required": ["action", "element_id", "value", "reasoning", "notes", "options"],
    "additionalProperties": False,
}


def _strip_fences(raw: str) -> str:
    """JSON a model wrapped in a ```json fence when the schema was not pinned."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def validate_action(raw: object) -> Action:
    """The one gate every provider's output passes through.

    Structured outputs make a bad shape unlikely on some providers and
    impossible on none, so nothing is trusted: both paths validate here, and
    both produce the same error text for the retry to feed back.
    """
    try:
        if isinstance(raw, (str, bytes)):
            return Action.model_validate_json(raw)
        return Action.model_validate(raw)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'response'}: {e['msg']}"
            for e in error.errors()
        )
        raise LLMError(f"response did not match the action schema — {problems}") from error
    except ValueError as error:
        raise LLMError(f"response was not valid JSON: {error}") from error


class Provider(Protocol):
    async def decide(
        self,
        system_prompt: str,
        page: str,
        goal: str,
        feedback: str | None = None,
        history: list[str] | None = None,
    ) -> Action: ...


def setback_placement() -> str:
    """Where a setback is put. `SIMBA_SETBACK_PLACEMENT=after` restores the
    old position, for the comparison recorded in EVALUATION.md."""
    choice = os.environ.get("SIMBA_SETBACK_PLACEMENT", SETBACK_ABOVE).strip().lower()
    return SETBACK_AFTER if choice == SETBACK_AFTER else SETBACK_ABOVE


SETBACK_HEADING = (
    "SOMETHING WENT WRONG WITH YOUR LAST ANSWER. Put it right before "
    "anything else — do not move on to another part of the task."
)


def build_user_prompt(
    page: str, goal: str, feedback: str | None, history: list[str] | None = None
) -> str:
    parts = [f"Goal: {goal}", ""]
    above = setback_placement() == SETBACK_ABOVE

    # Feedback goes first, in the imperative, above the history and above the
    # element list.
    #
    # It used to be appended after the page, and one live decision looked
    # like it mattered: the model was told in plain words that the date it had
    # set was the wrong one, and it clicked search anyway with the setback
    # eighteen element lines below the thing it was about. Re-asked with the
    # words moved up, it addressed the date.
    #
    # That was one call, and it did not hold up. Measured on runs — a replica
    # page rigged to fail, `SIMBA_SETBACK_PLACEMENT` switching the position —
    # placement changed nothing in 8 of 8 runs; what decided recovery was the
    # options the page left (EVALUATION.md, 2026-09-18). The position stays
    # because it costs nothing and reads better, **not** because it is known
    # to work. Do not cite it as a finding: the supported half of "What
    # perception emits decides what a planner can use" is about emitting what
    # the input lacks, not about moving what it has.
    if feedback and above:
        parts += [SETBACK_HEADING, f"Problem: {feedback}", ""]

    # Without this the model has no memory of its own actions and will keep
    # choosing the step it already completed.
    #
    # The goal is always carried in full; the action list is capped at the
    # last HISTORY_LIMIT. This is a deliberate choice, not an oversight. The
    # two alternatives:
    #   - Unbounded history. Exact, but the prompt grows without limit, so
    #     cost and latency climb with every step and a long task eventually
    #     runs into the context window.
    #   - Summarise older actions. Keeps some of the dropped context, but
    #     costs an extra model call per summary and can quietly rewrite what
    #     actually happened, which is a bad trade in a verification path.
    # A flat window is predictable and cheap. Revisit if tasks start needing
    # to recall something from more than HISTORY_LIMIT actions ago.
    if history:
        recent = history[-HISTORY_LIMIT:]
        dropped = len(history) - len(recent)
        parts += ["Already done, in order:"]
        if dropped:
            parts += [f"  (…{dropped} earlier action{'s' if dropped > 1 else ''} omitted)"]
        parts += [f"  {i}. {done}" for i, done in enumerate(recent, start=dropped + 1)]
        parts += ["", "Choose what comes next. Do not repeat any of the above.", ""]
    else:
        parts += ["Nothing has been done yet. This is the first action.", ""]

    parts += ["Interactive elements on the page:", page]

    # The arm this exists to compare against: the same words, after the list,
    # which is where they were until 2026-09-09 and where a live run showed
    # the model reading past them.
    if feedback and not above:
        parts += ["", SETBACK_HEADING, f"Problem: {feedback}"]
    return "\n".join(parts)


class Transcript:
    """Appends every prompt and response to logs/, as JSON lines."""

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            path = LOG_DIR / f"llm-{stamp}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path

    def record(self, **entry: object) -> None:
        entry["ts"] = datetime.now(timezone.utc).isoformat()
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _anthropic_content(user_prompt: str):
    """The prompt, with the page's picture when there is one."""
    picture = PICTURE.get() if picture_wanted() else None
    if not picture:
        return user_prompt
    return [{"type": "text", "text": user_prompt + PICTURE_NOTE},
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.b64encode(picture).decode("ascii")}}]


class AnthropicProvider:
    """Anthropic, using structured outputs so the shape is guaranteed."""

    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str = ANTHROPIC_DEFAULT_MODEL,
        effort: str = "low",
        transcript: Transcript | None = None,
    ) -> None:
        from anthropic import AsyncAnthropic

        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model
        self._effort = effort
        self._transcript = transcript or Transcript()
        self.usage = Usage()

    async def decide(
        self,
        system_prompt: str,
        page: str,
        goal: str,
        feedback: str | None = None,
        history: list[str] | None = None,
    ) -> Action:
        import anthropic

        user_prompt = build_user_prompt(page, goal, feedback, history)
        self._transcript.record(
            provider=self.name, model=self._model, system=system_prompt, user=user_prompt
        )

        try:
            message = await self._client.messages.parse(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=system_prompt,
                output_config={"effort": self._effort},
                output_format=Action,
                messages=[{"role": "user", "content": _anthropic_content(user_prompt)}],
            )
        except anthropic.APIError as error:
            self._transcript.record(provider=self.name, error=str(error))
            raise LLMError(f"Anthropic call failed: {error}") from error

        if message.stop_reason == "refusal":
            self._transcript.record(provider=self.name, refusal=str(message.stop_details))
            raise LLMError("the model declined to answer")

        for block in message.content:
            parsed = getattr(block, "parsed_output", None)
            if parsed is None:
                continue
            raw = parsed.model_dump() if isinstance(parsed, BaseModel) else parsed
            self._transcript.record(provider=self.name, raw_response=raw)
            # Validated even though structured outputs should guarantee it.
            action = validate_action(raw)
            self._record_usage(
                getattr(message.usage, "input_tokens", 0),
                getattr(message.usage, "output_tokens", 0),
            )
            self._transcript.record(provider=self.name, response=action.model_dump())
            return action

        self._transcript.record(provider=self.name, malformed=str(message.content))
        raise LLMError("no structured action in the response")

    async def choose_route(self, system_prompt: str, goal: str):
        """One classification of a typed goal. See `router.py`.

        No retries and no waiting out rate limits: the router gives this a
        few seconds and falls back to keywords, so a failure here is cheap
        and a wait is not.
        """
        import anthropic

        from backend.orchestrator.router import RouteChoice

        self._transcript.record(
            provider=self.name, model=self._model, purpose="route", user=goal
        )
        try:
            message = await self._client.messages.parse(
                model=self._model,
                max_tokens=2000,
                system=system_prompt,
                output_config={"effort": "low"},
                output_format=RouteChoice,
                messages=[{"role": "user", "content": goal}],
            )
        except anthropic.APIError as error:
            self._transcript.record(provider=self.name, purpose="route", error=str(error))
            raise LLMError(f"Anthropic route call failed: {error}") from error
        for block in message.content:
            parsed = getattr(block, "parsed_output", None)
            if parsed is not None:
                self._record_usage(
                    getattr(message.usage, "input_tokens", 0),
                    getattr(message.usage, "output_tokens", 0),
                )
                choice = RouteChoice.model_validate(
                    parsed.model_dump() if isinstance(parsed, BaseModel) else parsed)
                self._transcript.record(
                    provider=self.name, purpose="route", response=choice.model_dump())
                return choice
        raise LLMError("no route in the response")

    async def read_details(self, system_prompt: str, goal: str):
        """The details a typed goal states. See `details.py`.

        One attempt and no waiting, like `choose_route`: the caller bounds it
        and reads the goal by keywords if this does not answer.
        """
        import anthropic

        from backend.orchestrator.details import DetailsChoice

        self._transcript.record(
            provider=self.name, model=self._model, purpose="details", user=goal
        )
        try:
            message = await self._client.messages.parse(
                model=self._model,
                max_tokens=2000,
                system=system_prompt,
                output_config={"effort": "low"},
                output_format=DetailsChoice,
                messages=[{"role": "user", "content": goal}],
            )
        except anthropic.APIError as error:
            self._transcript.record(provider=self.name, purpose="details", error=str(error))
            raise LLMError(f"Anthropic details call failed: {error}") from error
        for block in message.content:
            parsed = getattr(block, "parsed_output", None)
            if parsed is not None:
                self._record_usage(
                    getattr(message.usage, "input_tokens", 0),
                    getattr(message.usage, "output_tokens", 0),
                )
                choice = DetailsChoice.model_validate(
                    parsed.model_dump() if isinstance(parsed, BaseModel) else parsed)
                self._transcript.record(
                    provider=self.name, purpose="details", response=choice.model_dump())
                return choice
        raise LLMError("no details in the response")

    async def interpret(self, system_prompt: str, request: str) -> dict:
        """One reading of a typed goal (`task_spec.py`, 2026-11-26)."""
        import anthropic

        from backend.orchestrator.task_spec import TaskSpec

        self._transcript.record(provider=self.name, model=self._model, purpose="task_spec",
                                user=request)
        try:
            message = await self._client.messages.parse(
                model=self._model, max_tokens=4000, system=system_prompt,
                output_config={"effort": "low"}, output_format=TaskSpec,
                messages=[{"role": "user", "content": request}])
        except anthropic.APIError as error:
            self._transcript.record(provider=self.name, purpose="task_spec", error=str(error))
            raise LLMError(f"Anthropic task_spec call failed: {error}") from error
        for block in message.content:
            parsed = getattr(block, "parsed_output", None)
            if parsed is not None:
                self._record_usage(getattr(message.usage, "input_tokens", 0),
                                   getattr(message.usage, "output_tokens", 0))
                reading = parsed.model_dump() if isinstance(parsed, BaseModel) else parsed
                self._transcript.record(provider=self.name, purpose="task_spec", response=reading)
                return reading
        raise LLMError("no task_spec in the response")

    def _record_usage(self, prompt_tokens: int, completion_tokens: int) -> None:
        before = self.usage.cost_usd
        self.usage.add(prompt_tokens, completion_tokens, self._model)
        self._transcript.record(
            provider=self.name,
            model=self._model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            call_cost_usd=round(self.usage.cost_usd - before, 6),
            run_cost_usd=round(self.usage.cost_usd, 6),
            run_total_tokens=self.usage.total_tokens,
        )


def label_for(base_url: str | None) -> str:
    """A provider by the name people know it, from where it is served: what
    the app shows as "worked out with …" (2026-11-13)."""
    from urllib.parse import urlsplit

    if not base_url:
        return "OpenAI"
    host = (urlsplit(base_url).hostname or "").lower()
    for part, label in (("googleapis.com", "Gemini"), ("groq.com", "Groq"),
                        ("openrouter.ai", "OpenRouter"), ("openai.com", "OpenAI"),
                        ("anthropic.com", "Claude")):
        if host == part or host.endswith("." + part):
            return label
    return host or "OpenAI"


def cached(messages: list[dict]) -> list[dict]:
    """The messages with the system prompt marked for the provider's cache
    (2026-11-27). The rules a planner sends are the same on every move of a
    run, and 88% of what a Sonnet move cost on 26 Nov was sending (6,000 prompt
    tokens to 164 back, `logs/llm-*.jsonl`); a cached prompt is billed at a
    fraction of the price on every move after the first. OpenRouter passes the
    mark to Anthropic as is; nothing else in a message changes."""
    out: list[dict] = []
    for message in messages:
        content = message.get("content")
        if message.get("role") == "system" and isinstance(content, str) and content:
            message = {**message, "content": [
                {"type": "text", "text": content, "cache_control": {"type": "ephemeral"}}]}
        out.append(message)
    return out


def _usage_of(completion) -> tuple[int, int, float | None]:
    """Prompt and completion tokens of a chat completion, and what the
    provider says it charged when it says (OpenRouter's `usage.cost`)."""
    counts = getattr(completion, "usage", None)
    charged = getattr(counts, "cost", None)
    if charged is None:
        charged = (getattr(counts, "model_extra", None) or {}).get("cost")
    try:
        charged = float(charged) if charged is not None else None
    except (TypeError, ValueError):
        charged = None
    return (getattr(counts, "prompt_tokens", 0) or 0,
            getattr(counts, "completion_tokens", 0) or 0, charged)


class OpenAICompatibleProvider:
    """Any OpenAI-compatible chat completions endpoint."""

    name = "openai"

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        model: str = OPENAI_DEFAULT_MODEL,
        transcript: Transcript | None = None,
        wait_out_rate_limits: bool = True,
    ) -> None:
        from openai import AsyncOpenAI

        # No retries of the SDK's own, and a timeout (2026-11-14): its
        # defaults wait out a slow or overloaded service silently, which is
        # the pause the fallbacks exist to avoid (`CALL_TIMEOUT_S`).
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, max_retries=0,
                                   timeout=CALL_TIMEOUT_S)
        self._base_url = base_url
        self._model = model
        #: Who answered, for the person to see (2026-11-13): "Gemini", "Groq".
        self.label = label_for(base_url)
        #: First in a chain, a rate limit moves to the next provider at once
        #: rather than waiting it out (`FallbackProvider`).
        self.wait_out_rate_limits = wait_out_rate_limits
        self._transcript = transcript or Transcript()
        # Seconds spent waiting out rate limits, excluded from real latency.
        self.throttled_seconds = 0.0
        self.usage = Usage()

    def with_model(self, model: str) -> "OpenAICompatibleProvider":
        """The same provider and key, another of its models (2026-11-14): the
        planner's, which is not the one that routes a goal."""
        return OpenAICompatibleProvider(
            api_key=self._client.api_key, base_url=self._base_url, model=model,
            transcript=self._transcript, wait_out_rate_limits=self.wait_out_rate_limits)

    async def decide(
        self,
        system_prompt: str,
        page: str,
        goal: str,
        feedback: str | None = None,
        history: list[str] | None = None,
    ) -> Action:
        asked = time.monotonic()
        try:
            action = await self._decide(system_prompt, page, goal, feedback, history)
        except LLMError as error:
            log.info("%s (%s) did not answer after %.1fs: %s", self.label, self._model,
                     time.monotonic() - asked, type(error.__cause__ or error).__name__)
            raise
        log.info("%s (%s) answered in %.1fs", self.label, self._model,
                 time.monotonic() - asked)
        return action

    async def _decide(
        self,
        system_prompt: str,
        page: str,
        goal: str,
        feedback: str | None = None,
        history: list[str] | None = None,
    ) -> Action:
        import openai

        user_prompt = build_user_prompt(page, goal, feedback, history)
        picture = PICTURE.get() if _sees(self._base_url, self._model) else None
        if picture:
            user_prompt += PICTURE_NOTE
        self._transcript.record(
            provider=self.name, model=self._model, system=system_prompt, user=user_prompt,
            picture_bytes=len(picture) if picture else 0
        )
        text_only = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        messages = text_only
        if picture:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    {"type": "text", "text": user_prompt},
                    {"type": "image_url", "image_url": {
                        "url": "data:image/jpeg;base64," + base64.b64encode(picture).decode("ascii")}},
                ]},
            ]

        # A JSON schema pins the shape. Plain json_object only guarantees
        # valid JSON, and models drift between key names and nest the action
        # under a wrapper. Not every compatible endpoint accepts a schema, so
        # fall back rather than fail.
        try:
            completion = await self._call_with_backoff(messages, self._schema_format())
        except openai.BadRequestError:
            self._transcript.record(provider=self.name, note="schema rejected, using json_object")
            try:
                try:
                    completion = await self._call_with_backoff(messages, {"type": "json_object"})
                except openai.BadRequestError:
                    if messages is text_only:
                        raise
                    # The picture itself refused: the list alone, as before.
                    self._transcript.record(provider=self.name, note="picture refused")
                    completion = await self._call_with_backoff(text_only, {"type": "json_object"})
            except openai.OpenAIError as error:
                self._transcript.record(provider=self.name, error=str(error))
                raise LLMError(f"OpenAI-compatible call failed: {error}") from error
        except openai.OpenAIError as error:
            self._transcript.record(provider=self.name, error=str(error))
            raise LLMError(f"OpenAI-compatible call failed: {error}") from error

        raw = completion.choices[0].message.content or ""
        self._transcript.record(provider=self.name, raw_response=raw)

        self._record_usage(*_usage_of(completion))

        action = validate_action(raw)

        self._transcript.record(provider=self.name, response=action.model_dump())
        return action

    def _record_usage(self, prompt_tokens: int, completion_tokens: int,
                      charged: float | None = None) -> None:
        before = self.usage.cost_usd
        self.usage.add(prompt_tokens, completion_tokens, self._model, charged)
        self._transcript.record(
            provider=self.name,
            model=self._model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            call_cost_usd=round(self.usage.cost_usd - before, 6),
            run_cost_usd=round(self.usage.cost_usd, 6),
            run_total_tokens=self.usage.total_tokens,
        )

    async def _call_with_backoff(self, messages: list[dict], response_format: dict):
        """Wait out rate limits rather than failing the run.

        Free tiers meter per minute, so a burst of planning calls trips the
        limit even when the daily allowance is untouched. The server says how
        long to wait; honour it. Time spent waiting is accumulated separately
        so a benchmark can report it apart from real latency.
        """
        import openai

        delay = 1.0
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            try:
                return await self._call(messages, response_format)
            except openai.RateLimitError as error:
                if attempt == RATE_LIMIT_RETRIES or not self.wait_out_rate_limits:
                    raise
                wait = min(_retry_after(error) or delay, MAX_WAIT_S)
                self.throttled_seconds += wait
                self._transcript.record(
                    provider=self.name, rate_limited=True, waited_seconds=round(wait, 1)
                )
                await asyncio.sleep(wait)
                delay = min(delay * 2, 60.0)
        raise AssertionError("unreachable")

    async def choose_route(self, system_prompt: str, goal: str):
        """One classification of a typed goal. See `router.py`.

        One attempt, no backoff: the router bounds it with a timeout and
        falls back to keywords, and a free tier's per-minute wait is exactly
        the pause a person should not sit through before anything happens.
        """
        import openai

        from backend.orchestrator.router import ROUTE_SCHEMA, RouteChoice

        self._transcript.record(
            provider=self.name, model=self._model, purpose="route", user=goal
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": goal},
        ]
        schema = {"type": "json_schema",
                  "json_schema": {"name": "route", "strict": True, "schema": ROUTE_SCHEMA}}
        try:
            try:
                completion = await self._call(messages, schema)
            except openai.BadRequestError:
                completion = await self._call(messages, {"type": "json_object"})
        except openai.OpenAIError as error:
            self._transcript.record(provider=self.name, purpose="route", error=str(error))
            raise LLMError(f"OpenAI-compatible route call failed: {error}") from error
        raw = completion.choices[0].message.content or ""
        self._record_usage(*_usage_of(completion))
        try:
            choice = RouteChoice.model_validate_json(raw)
        except ValidationError as error:
            raise LLMError(f"route response did not match: {error}") from error
        self._transcript.record(provider=self.name, purpose="route", response=choice.model_dump())
        return choice

    async def read_details(self, system_prompt: str, goal: str):
        """The details a typed goal states. See `details.py`.

        One attempt, no backoff, for the reason `choose_route` has none.
        """
        import openai

        from backend.orchestrator.details import DETAILS_SCHEMA, DetailsChoice

        self._transcript.record(
            provider=self.name, model=self._model, purpose="details", user=goal
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": goal},
        ]
        schema = {"type": "json_schema",
                  "json_schema": {"name": "details", "strict": True, "schema": DETAILS_SCHEMA}}
        try:
            try:
                completion = await self._call(messages, schema)
            except openai.BadRequestError:
                completion = await self._call(messages, {"type": "json_object"})
        except openai.OpenAIError as error:
            self._transcript.record(provider=self.name, purpose="details", error=str(error))
            raise LLMError(f"OpenAI-compatible details call failed: {error}") from error
        raw = completion.choices[0].message.content or ""
        self._record_usage(*_usage_of(completion))
        try:
            choice = DetailsChoice.model_validate_json(raw)
        except ValidationError as error:
            raise LLMError(f"details response did not match: {error}") from error
        self._transcript.record(
            provider=self.name, purpose="details", response=choice.model_dump())
        return choice

    async def interpret(self, system_prompt: str, request: str) -> dict:
        """One reading of a typed goal (`task_spec.py`, 2026-11-26). One
        attempt: the caller bounds it and tells the person if it fails."""
        import openai

        from backend.orchestrator.task_spec import SPEC_SCHEMA

        self._transcript.record(provider=self.name, model=self._model, purpose="task_spec",
                                user=request)
        messages = [{"role": "system", "content": system_prompt},
                    {"role": "user", "content": request}]
        schema = {"type": "json_schema",
                  "json_schema": {"name": "task_spec", "strict": True, "schema": SPEC_SCHEMA}}
        try:
            try:
                completion = await self._call(messages, schema)
            except openai.BadRequestError as error:
                if "valid model" in str(error):
                    raise
                completion = await self._call(messages, {"type": "json_object"})
        except openai.OpenAIError as error:
            self._transcript.record(provider=self.name, purpose="task_spec", error=str(error))
            raise LLMError(f"OpenAI-compatible task_spec call failed: {error}") from error
        raw = completion.choices[0].message.content or ""
        self._record_usage(*_usage_of(completion))
        try:
            reading = json.loads(_strip_fences(raw))
        except json.JSONDecodeError as error:
            raise LLMError("task_spec response was not JSON") from error
        self._transcript.record(provider=self.name, purpose="task_spec", response=reading)
        return reading

    @property
    def model(self) -> str:
        return self._model

    def _schema_format(self) -> dict:
        return {
            "type": "json_schema",
            "json_schema": {"name": "action", "strict": True, "schema": ACTION_SCHEMA},
        }

    async def _call(self, messages: list[dict], response_format: dict):
        # The last provider in a chain has nothing to fall back to, so it is
        # given longer than `CALL_TIMEOUT_S` (2026-11-26: Sonnet 5.5 alone on
        # OpenRouter; ten seconds was set for a free Gemini with Groq behind it).
        timeout = LONE_TIMEOUT_S if self.wait_out_rate_limits else CALL_TIMEOUT_S
        extra: dict = {}
        if self.label == "OpenRouter":
            # OpenRouter says what each call cost (`_usage_of`), and its effort
            # for a reasoning model (`SIMBA_LLM_EFFORT`, low by default: one
            # move on a page is not a hard problem, and thinking is billed).
            extra["usage"] = {"include": True}
            effort = os.environ.get("SIMBA_LLM_EFFORT", "low").strip().lower()
            if effort in ("low", "medium", "high") and "claude" in self._model:
                extra["reasoning"] = {"effort": effort}
            if "claude" in self._model:
                messages = cached(messages)
        return await self._client.chat.completions.create(
            model=self._model,
            max_tokens=MAX_TOKENS,
            response_format=response_format,
            messages=messages,
            timeout=timeout,
            extra_body=extra or None,
        )


#: Groq, the automatic fallback (2026-11-13): its free tier's model with the
#: most room, and where it is served (EVALUATION.md, 2026-11-12).
GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

#: OpenRouter, the third (2026-11-13): one of its free models, after Groq. A
#: model by NVIDIA rather than Google, so a Google outage or limit that stops
#: Gemini does not stop this too — OpenRouter's free Gemma came back
#: "rate-limited upstream" at Google AI Studio on the day it was chosen. It
#: takes structured output, which every planner call asks for.
#: `OPENROUTER_MODEL` picks another; free models come and go.
OPENROUTER_DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl:free"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

#: The fallbacks, in order: key, address and model variables, and defaults.
FALLBACKS = (
    ("GROQ_API_KEY", "GROQ_BASE_URL", "GROQ_MODEL", GROQ_BASE_URL, GROQ_DEFAULT_MODEL),
    ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "OPENROUTER_MODEL", OPENROUTER_BASE_URL,
     OPENROUTER_DEFAULT_MODEL),
)


def _cannot_answer_now(error: BaseException | None) -> bool:
    """Whether a provider's failure is one another provider might not share:
    a rate limit, no connection, a timeout, the provider's own fault, or a key
    it will not take. Not a response of the wrong shape: that is the planner's
    to retry with the error fed back, and another provider would hide it."""
    try:
        import openai
    except ImportError:  # pragma: no cover - openai is a pinned dependency
        return False
    return isinstance(error, (openai.RateLimitError, openai.APIConnectionError,
                              openai.APITimeoutError, openai.InternalServerError,
                              openai.AuthenticationError, openai.PermissionDeniedError,
                              openai.NotFoundError))


class FallbackProvider:
    """Providers in order (2026-11-13, the advisor's direction): Gemini first,
    Groq when Gemini cannot answer now, and OpenRouter after Groq (2026-11-13). Each call goes to the first that
    can; `answered_by` says which did, for the person to see."""

    name = "chain"

    def __init__(self, providers: list) -> None:
        self.providers = providers
        self.answered_by: str | None = None
        #: How many calls the first provider could not answer.
        self.fell_back = 0
        #: Per provider: calls it could not answer running, and until when it
        #: is rested (2026-11-14). A provider that is slow tonight is not
        #: waited for on every move.
        self._missed = [0] * len(providers)
        self._rested_until = [0.0] * len(providers)

    @property
    def label(self) -> str:
        return self.answered_by or getattr(self.providers[0], "label", "the model")

    @property
    def usage(self):
        return getattr(self.providers[0], "usage", None)

    @property
    def throttled_seconds(self) -> float:
        return sum(getattr(p, "throttled_seconds", 0.0) for p in self.providers)

    async def _first_that_can(self, call):
        last: LLMError | None = None
        now = time.monotonic()
        # Rested providers are skipped, unless every one is, and then all are
        # asked: a chain never refuses to try.
        awake = [i for i in range(len(self.providers)) if self._rested_until[i] <= now]
        for index, provider in enumerate(self.providers):
            if awake and index not in awake:
                continue
            try:
                result = await call(provider)
            except LLMError as error:
                if not _cannot_answer_now(error.__cause__):
                    raise
                last = error
                self._missed[index] += 1
                if self._missed[index] >= REST_AFTER and index < len(self.providers) - 1:
                    self._rested_until[index] = time.monotonic() + REST_S
                    self._missed[index] = 0
                    log.info("%s is rested for %.0fs: it could not answer %d calls running",
                             getattr(provider, "label", "a provider"), REST_S, REST_AFTER)
                continue
            self._missed[index] = 0
            if index > 0:
                self.fell_back += 1
            self.answered_by = getattr(provider, "label", None)
            return result
        self.answered_by = None
        assert last is not None
        raise last

    async def decide(self, system_prompt: str, page: str, goal: str,
                     feedback: str | None = None, history: list[str] | None = None) -> Action:
        return await self._first_that_can(
            lambda p: p.decide(system_prompt, page, goal, feedback, history))

    async def choose_route(self, system_prompt: str, goal: str):
        return await self._first_that_can(lambda p: p.choose_route(system_prompt, goal))

    async def read_details(self, system_prompt: str, goal: str):
        return await self._first_that_can(lambda p: p.read_details(system_prompt, goal))

    async def interpret(self, system_prompt: str, request: str) -> dict:
        return await self._first_that_can(lambda p: p.interpret(system_prompt, request))


def _fallbacks(transcript: Transcript | None, first_label: str) -> list:
    """Groq, then OpenRouter, each only if its key is set and it is not the
    provider already first. None with `SIMBA_LLM_FALLBACK=0`."""
    if os.environ.get("SIMBA_LLM_FALLBACK", "1").strip() == "0":
        return []
    found = []
    for key_name, url_name, model_name, url, model in FALLBACKS:
        key = os.environ.get(key_name)
        base_url = os.environ.get(url_name) or url
        if not key or label_for(base_url) == first_label:
            continue
        found.append(OpenAICompatibleProvider(
            api_key=key, base_url=base_url, model=os.environ.get(model_name) or model,
            transcript=transcript, wait_out_rate_limits=False))
    return found


def _chained(first, transcript: Transcript | None):
    """`first`, then whichever fallbacks have keys. Every provider but the
    last moves on at once from a rate limit; the last waits it out, since
    nothing comes after it."""
    rest = _fallbacks(transcript, getattr(first, "label", ""))
    chain = [first, *rest]
    # `SIMBA_LLM_FIRST=openrouter` (2026-11-15): the one named is asked first
    # and the others keep their order after it. For a paid OpenRouter key
    # when the free Gemini hangs; a name no provider answers to changes nothing.
    wanted = os.environ.get("SIMBA_LLM_FIRST", "").strip().lower()
    chosen = next((p for p in chain if getattr(p, "label", "").lower() == wanted), None)
    if wanted and chosen is not None:
        chain = [chosen, *[p for p in chain if p is not chosen]]
    for provider in chain:
        provider.wait_out_rate_limits = provider is chain[-1]
    return FallbackProvider(chain) if rest else first


#: The open-goal planner's model on Gemini (2026-11-14). Raham asked for Flash
#: rather than Flash-Lite, and then, the same evening, to keep Flash-Lite
#: until billing is set up: on the free key that night `gemini-3.8-flash`
#: timed out or answered 503 and `gemini-3.6-flash` took 7 to 9 seconds a
#: move, against 1 to 2 for Flash-Lite and Groq (EVALUATION.md, 2026-11-14c).
#: So nothing is swapped unless `SIMBA_PLANNER_MODEL` names the models to ask,
#: in order, with commas between them: `gemini-3.8-flash,gemini-3.6-flash`.
#: Each is then tried before Groq and OpenRouter. Flash-Lite still routes a
#: goal and reads its details either way.
GEMINI_PLANNER_MODELS: tuple[str, ...] = ()


def planner_models() -> tuple[str, ...]:
    named = [m.strip() for m in os.environ.get("SIMBA_PLANNER_MODEL", "").split(",") if m.strip()]
    return tuple(named) or GEMINI_PLANNER_MODELS


def planner_provider_from_env(transcript: Transcript | None = None) -> Provider:
    """The provider for a goal with no plan (2026-11-14): the configured chain,
    as it is — or, when `SIMBA_PLANNER_MODEL` names models and Gemini is
    first, with Gemini asked on those models instead of the configured one.
    Any other first provider is left as it is configured."""
    provider = provider_from_env(transcript)
    chain = list(provider.providers) if isinstance(provider, FallbackProvider) else [provider]
    first = chain[0]
    models = planner_models()
    if (not models or getattr(first, "label", None) != "Gemini"
            or not hasattr(first, "with_model")):
        return provider
    flash = [first.with_model(model) for model in models]
    chain = [*flash, *chain[1:]]
    for member in chain:
        member.wait_out_rate_limits = member is chain[-1]
    return FallbackProvider(chain) if len(chain) > 1 else chain[0]


def provider_from_env(transcript: Transcript | None = None) -> Provider:
    """Build the configured provider. Keys come from the environment or .env.

    With `SIMBA_LLM_PROVIDER=openai` and a `GROQ_API_KEY` or an
    `OPENROUTER_API_KEY` too, the provider is the chain (2026-11-13; OpenRouter
    third since 2026-11-13): the configured one first, then Groq (`GROQ_MODEL`,
    `GROQ_BASE_URL`), then OpenRouter (`OPENROUTER_MODEL`,
    `OPENROUTER_BASE_URL`); only the last waits out a rate limit.
    `SIMBA_LLM_FALLBACK=0` keeps the configured one alone."""
    _load_dotenv()
    # Set up in the app's first-time setup (2026-11-13), it wins over `.env`.
    from backend.orchestrator.ai_settings import AiStore, provider_for

    saved = AiStore().load()
    if saved is not None:
        return _chained(provider_for(saved, transcript), transcript)
    choice = os.environ.get("SIMBA_LLM_PROVIDER", "").strip().lower()
    # OpenRouter alone (2026-11-15): a key for it and for nothing else is the
    # whole configuration. Named, or with no other key to go by, it is the
    # provider; before this a `.env` with only OpenRouter's lines asked for
    # Anthropic's key and every call failed.
    openrouter_key = os.environ.get("OPENROUTER_API_KEY")
    if openrouter_key and not os.environ.get("OPENAI_API_KEY") and (
            choice == "openrouter" or (choice in ("", "openai")
                                       and not os.environ.get("ANTHROPIC_API_KEY"))):
        return _chained(OpenAICompatibleProvider(
            api_key=openrouter_key,
            base_url=os.environ.get("OPENROUTER_BASE_URL") or OPENROUTER_BASE_URL,
            model=os.environ.get("OPENROUTER_MODEL") or OPENROUTER_DEFAULT_MODEL,
            transcript=transcript), transcript)
    choice = choice or "anthropic"

    if choice == "anthropic":
        return AnthropicProvider(
            api_key=_require_key("ANTHROPIC_API_KEY"),
            model=os.environ.get("ANTHROPIC_MODEL", ANTHROPIC_DEFAULT_MODEL),
            effort=os.environ.get("SIMBA_LLM_EFFORT", "low"),
            transcript=transcript,
        )

    if choice == "openai":
        first = OpenAICompatibleProvider(
            api_key=_require_key("OPENAI_API_KEY"),
            base_url=os.environ.get("OPENAI_BASE_URL") or None,
            model=os.environ.get("OPENAI_MODEL", OPENAI_DEFAULT_MODEL),
            transcript=transcript,
        )
        return _chained(first, transcript)

    raise LLMError(f"unknown SIMBA_LLM_PROVIDER {choice!r}; expected 'anthropic' or 'openai'")


def _retry_after(error: Exception) -> float | None:
    """Seconds the server asked us to wait, if it said."""
    headers = getattr(getattr(error, "response", None), "headers", None)
    if headers:
        raw = headers.get("retry-after")
        if raw:
            try:
                return float(raw)
            except ValueError:
                pass
    match = re.search(r"retry in ([0-9.]+)s", str(error))
    if match:
        return float(match.group(1)) + 1.0
    return None


def _require_key(name: str) -> str:
    key = os.environ.get(name)
    if not key:
        raise LLMError(f"{name} is not set. Put it in .env, which is never committed.")
    return key


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    # `SIMBA_ENV_FILE`: the installed app's host points it at `.env` in the
    # person's profile folder, since the install folder is the program and is
    # replaced on every update (2026-11-13). Unset: the repository's, as before.
    load_dotenv(os.environ.get("SIMBA_ENV_FILE") or REPO_ROOT / ".env")
