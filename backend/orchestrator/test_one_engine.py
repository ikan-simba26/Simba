"""One engine for the live web, behind a flag (2026-11-19, the revised plan's step 3).

`SIMBA_ENGINE=one`: every typed goal for a live website runs on the AI engine
(`llm_loop.OpenGoalPlanner` over `loop.carry_out`, held by `safety.py`),
the written train plan included. The written plans stay for the practice
copies, which are on this machine. Off by default: what runs today is
unchanged until the benchmark says otherwise.
"""

import pytest

from backend.orchestrator import app
from backend.orchestrator.railways_plan import RAILWAYS_URL
from backend.orchestrator.router import Route


class NoCatalogue:
    def for_address(self, address: str):  # noqa: ARG002
        return None


def flow(name: str) -> Route:
    return Route("flow", name, (name,), "keywords")


@pytest.fixture
def classic(monkeypatch):
    monkeypatch.delenv("SIMBA_ENGINE", raising=False)
    monkeypatch.delenv("SIMBA_RAILWAYS_URL", raising=False)


@pytest.fixture
def one(monkeypatch):
    monkeypatch.setenv("SIMBA_ENGINE", "one")
    monkeypatch.delenv("SIMBA_RAILWAYS_URL", raising=False)


def test_off_by_default(classic) -> None:
    assert not app.one_engine()
    assert app.live_site_for("railways", None) is None
    assert app.runs_written_flow(flow("railways"), None, False, NoCatalogue())


def test_the_written_train_plan_still_runs_on_its_own_site_when_off(classic) -> None:
    assert app.runs_written_flow(flow("railways"), RAILWAYS_URL, False, NoCatalogue())


def test_with_one_engine_a_train_look_up_goes_to_the_ai_engine_on_the_live_site(one) -> None:
    site = app.live_site_for("railways", None)
    assert site == RAILWAYS_URL
    assert not app.runs_written_flow(flow("railways"), site, False, NoCatalogue())


def test_with_one_engine_the_practice_copies_keep_their_written_plans(one) -> None:
    for name in ("registration", "billing"):
        assert app.live_site_for(name, None) is None
        assert app.runs_written_flow(flow(name), None, False, NoCatalogue())


def test_with_one_engine_our_own_copy_of_the_train_search_keeps_its_plan(one, monkeypatch) -> None:
    monkeypatch.setenv("SIMBA_RAILWAYS_URL", "http://127.0.0.1:5200/train")
    assert app.live_site_for("railways", None) is None
    assert app.runs_written_flow(flow("railways"), None, False, NoCatalogue())


def test_a_site_already_named_is_kept(one) -> None:
    assert app.live_site_for("railways", "https://www.readings.com.pk/") == \
        "https://www.readings.com.pk/"


def test_a_booking_never_runs_a_written_plan(classic) -> None:
    assert not app.runs_written_flow(flow("railways"), None, True, NoCatalogue())


def test_greetings_and_questions_are_not_flows(one) -> None:
    assert app.live_site_for(None, None) is None
    assert not app.runs_written_flow(Route("greeting", None, (), "keywords"), None, False,
                                     NoCatalogue())
