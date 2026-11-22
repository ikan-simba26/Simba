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
    if _not_set_by_a_test("SIMBA_CATALOGUE_LOCAL"):
        monkeypatch.setenv("SIMBA_CATALOGUE_LOCAL",
                           str(tmp_path_factory.mktemp("catalogue") / "catalogue.local.json"))


@pytest.fixture(autouse=True)
def _own_recipes_and_profile(tmp_path_factory, monkeypatch) -> None:
    """Every test its own recipes and profile (2026-11-22). They were one file
    for the whole session, and a test's local site runs on whatever port is
    free: a recipe one test kept for "127.0.0.1:<port>" and its goal was
    replayed by a later test that drew the same port, in place of the model
    it scripted. That is how two `test_calm_planner` tests failed in a long
    run and passed alone. A test that sets either itself still wins."""
    own = tmp_path_factory.mktemp("own-stores")
    for name, file in (("SIMBA_RECIPES", "recipes.json"), ("SIMBA_PROFILE", "profile.json")):
        if _not_set_by_a_test(name):
            monkeypatch.setenv(name, str(own / file))


@pytest.fixture(autouse=True)
def _own_ai_setup(tmp_path_factory, monkeypatch) -> None:
    """Every test gets its own (empty) AI setup file (2026-11-13), so a key set
    up in the app on the machine running them is never read by a test, and no
    test can overwrite it."""
    if _not_set_by_a_test("SIMBA_AI_SETTINGS"):
        monkeypatch.setenv("SIMBA_AI_SETTINGS",
                           str(tmp_path_factory.mktemp("ai") / "ai.json"))


#: Every store SIMBA keeps on this machine, by the setting that moves it, and
#: the file name it gets for the run (`_session_stores`).
STORES = {
    "SIMBA_BOOKINGS": "bookings.json",
    "SIMBA_RECIPES": "recipes.json",
    "SIMBA_VAULT": "vault.json",
    "SIMBA_ROUTINES": "routines.json",
    "SIMBA_TILES": "tiles.json",
    "SIMBA_TRACE_DB": "traces.db",
    "SIMBA_CATALOGUE_LOCAL": "catalogue.local.json",
    "SIMBA_AI_SETTINGS": "ai.json",
    "SIMBA_PROFILE": "profile.json",
    "SIMBA_STEPS": "steps.jsonl",
}
#: The run's own files, for whatever starts before a test's own fixture runs.
_SESSION: dict[str, str] = {}


@pytest.fixture(scope="session", autouse=True)
def _session_stores(tmp_path_factory):
    """The run's own copy of every store, set before anything starts
    (2026-11-19). A backend a module's fixture starts in a subprocess is
    started before any test's own fixture runs, so it used the real files in
    `data/`: in one night it kept 13 practice orders in the real My bookings,
    and "forget me and start again", which the tile and routine tests send to
    such a backend, emptied the real recipes and trace memory. A file set
    from outside the run still wins."""
    import os

    folder = tmp_path_factory.mktemp("session-stores")
    for name, file in STORES.items():
        if name not in os.environ:
            _SESSION[name] = str(folder / file)
            os.environ[name] = _SESSION[name]
    try:
        yield
    finally:
        for name in list(_SESSION):
            os.environ.pop(name, None)
            del _SESSION[name]


def _not_set_by_a_test(name: str) -> bool:
    """Whether a store's setting is unset or only the run's own (`_SESSION`):
    then a test's own fixture gives it a file of its own."""
    import os

    return os.environ.get(name) in (None, _SESSION.get(name))


@pytest.fixture(autouse=True)
def _own_bookings(tmp_path_factory, monkeypatch) -> None:
    """Every test gets its own file of bookings (2026-11-19). Without it the
    scripted orders of the test runs ("Order the book for me (practice)",
    number 4711, at 127.0.0.1) were kept in the real `data/bookings.json` and
    filled the person's My bookings. A test that sets `SIMBA_BOOKINGS` itself
    still wins; the run's own file (`_session_stores`) does not."""
    if _not_set_by_a_test("SIMBA_BOOKINGS"):
        monkeypatch.setenv("SIMBA_BOOKINGS",
                           str(tmp_path_factory.mktemp("bookings") / "bookings.json"))
