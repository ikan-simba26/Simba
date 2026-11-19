"""Repo-root fixtures, and the reason this file exists at all.

Putting the repo root on `sys.path` so tests can import `backend.*` and
`shared.*` — run the suite from here with `python -m pytest`.

It also owns the one Playwright instance the whole session shares. Two
`sync_playwright()` context managers alive at once in the same process fail
with "Sync API inside the asyncio loop", which is a confusing way to be told
that only one may exist. Every module that needs a browser takes this fixture
rather than opening its own.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Playwright, sync_playwright

#: Where every test's `tmp_path` lives. CLAUDE.md keeps temporary files inside
#: the repository, in its ignored paths; pytest's default is the system temp
#: directory, and until 2026-10-03 seven test files wrote there. Absolute, so
#: it holds whichever directory pytest is run from. pytest empties it at the
#: start of every run, so nothing else may keep files in it.
BASETEMP = Path(__file__).resolve().parent / ".scratch" / "pytest"


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """`--basetemp` is `.scratch/pytest` unless the command line says otherwise.

    First, because pytest's own temp-path factory reads the option when it is
    configured, and a value set after that is never seen.

    `.scratch/` itself is made here if it is not there (2026-10-17): it is
    ignored, so a fresh clone has none, and pytest makes only the last folder
    of the path — on a fresh clone every test that used `tmp_path` errored."""
    if not config.option.basetemp:
        BASETEMP.parent.mkdir(parents=True, exist_ok=True)
        config.option.basetemp = str(BASETEMP)


def pytest_report_header(config: pytest.Config) -> str:
    """The machine's power source, processor speed and free memory, at the
    top of every run (2026-10-17). The backend half took 805s on one commit
    on 2026-10-16 and 1435s on the same commit a day later, and nothing said
    what the machine was doing either time."""
    from tools.evaluation.conditions import power, power_line

    return power_line(power()).replace("power       ", "power: ", 1)


@pytest.fixture(scope="session")
def playwright_instance() -> Playwright:
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(autouse=True)
def _own_added_websites(tmp_path_factory, monkeypatch) -> None:
    """Every test gets its own file of websites a person added (2026-11-13).
    "Forget me and start again" deletes that file, and the reset's tests would
    otherwise delete the real one in `data/` on the machine running them. A
    test that sets `SIMBA_CATALOGUE_LOCAL` itself still wins."""
    import os

    if "SIMBA_CATALOGUE_LOCAL" not in os.environ:
        monkeypatch.setenv("SIMBA_CATALOGUE_LOCAL",
                           str(tmp_path_factory.mktemp("catalogue") / "catalogue.local.json"))


@pytest.fixture(autouse=True)
def _own_ai_setup(tmp_path_factory, monkeypatch) -> None:
    """Every test gets its own (empty) AI setup file (2026-11-13), so a key set
    up in the app on the machine running them is never read by a test, and no
    test can overwrite it."""
    import os

    if "SIMBA_AI_SETTINGS" not in os.environ:
        monkeypatch.setenv("SIMBA_AI_SETTINGS",
                           str(tmp_path_factory.mktemp("ai") / "ai.json"))


#: The run's own file of bookings, for whatever starts before a test's own
#: fixture runs (`_session_bookings`).
_SESSION_BOOKINGS: list[str] = []


@pytest.fixture(scope="session", autouse=True)
def _session_bookings(tmp_path_factory):
    """A file of bookings for the whole run, set before anything starts
    (2026-11-19). A backend a module's fixture starts in a subprocess is
    started before any test's own fixture runs, so `_own_bookings` came too
    late for it, and it kept its practice orders in the real
    `data/bookings.json`: 13 in one night of test runs, all practice orders at
    127.0.0.1. A file set from outside the run still wins."""
    import os

    if "SIMBA_BOOKINGS" in os.environ:
        yield
        return
    path = str(tmp_path_factory.mktemp("session-bookings") / "bookings.json")
    _SESSION_BOOKINGS.append(path)
    os.environ["SIMBA_BOOKINGS"] = path
    try:
        yield
    finally:
        os.environ.pop("SIMBA_BOOKINGS", None)


@pytest.fixture(autouse=True)
def _own_bookings(tmp_path_factory, monkeypatch) -> None:
    """Every test gets its own file of bookings (2026-11-19). Without it the
    scripted orders of the test runs ("Order the book for me (practice)",
    number 4711, at 127.0.0.1) were kept in the real `data/bookings.json` and
    filled the person's My bookings. A test that sets `SIMBA_BOOKINGS` itself
    still wins; the run's own file (`_session_bookings`) does not."""
    import os

    if os.environ.get("SIMBA_BOOKINGS") in (None, *_SESSION_BOOKINGS):
        monkeypatch.setenv("SIMBA_BOOKINGS",
                           str(tmp_path_factory.mktemp("bookings") / "bookings.json"))
