"""The site's station list, read before anything is asked (BUGS.md W1, 2026-11-19).

Found live: Pakistan Railways' page shows a two-item language switcher
(Urdu, English) about three seconds before its 340 stations arrive from the
server. `read_stations` took the first list that held still for half a
second, so on a slow answer the "stations" were the two languages, and the
goal's Lahore was "not a station": "I couldn't find a station called Lahore."
It happened on some runs and not others, which is why a restart seemed to
help. These drive `read_stations` on a page that builds its lists the same way.
"""

import asyncio
from urllib.parse import quote

from playwright.async_api import async_playwright

from backend.orchestrator import details

STATIONS = ["DAHARKI", "LAHORE JN.", "LAHORE CANTT", "KARACHI CITY", "KARACHI CANTT",
            "RAWALPINDI", "MULTAN CANTT", "PESHAWAR CITY", "QUETTA", "HYDERABAD JN.",
            "FAISALABAD", "SUKKUR", "BAHAWALPUR", "SAHIWAL"]


def page(stations_after_ms: int | None) -> str:
    """A language switcher at once; the stations later, or never."""
    add = "" if stations_after_ms is None else (
        "setTimeout(() => { const ul = document.createElement('ul');"
        f" for (const s of {STATIONS!r}) {{ const li = document.createElement('li');"
        " li.textContent = s; ul.appendChild(li); }"
        " document.getElementById('from').appendChild(ul); }, " + str(stations_after_ms) + ");")
    body = ("<div class='lang-select'><ul><li>اردو</li><li>English</li></ul></div>"
            "<div class='el-select-dropdown' id='from'></div>"
            f"<script>{add}</script>")
    return "data:text/html;charset=utf-8," + quote(f"<title>Train</title>{body}")


async def _read(url: str) -> list[str]:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            tab = await browser.new_page()
            await tab.goto(url)
            return await details.read_stations(tab)
        finally:
            await browser.close()


def test_a_short_list_that_comes_first_is_not_the_stations(monkeypatch) -> None:
    monkeypatch.setattr(details, "STATION_LIST_WAIT_S", 6.0)
    names = asyncio.run(_read(page(stations_after_ms=2500)))
    assert "LAHORE JN." in names and "English" not in names


def test_with_no_station_list_at_all_nothing_is_held_to_one(monkeypatch) -> None:
    # Then the places are taken as typed and the site is asked as it goes, as
    # before there was a list to read: never the language switcher.
    monkeypatch.setattr(details, "STATION_LIST_WAIT_S", 2.0)
    assert asyncio.run(_read(page(stations_after_ms=None))) == []


def test_a_list_already_there_is_read_at_once(monkeypatch) -> None:
    monkeypatch.setattr(details, "STATION_LIST_WAIT_S", 6.0)

    async def timed() -> tuple[list[str], float]:
        loop = asyncio.get_running_loop()
        started = loop.time()
        names = await _read(page(stations_after_ms=0))
        return names, loop.time() - started

    names, seconds = asyncio.run(timed())
    assert "KARACHI CITY" in names
    assert seconds < 5.0
