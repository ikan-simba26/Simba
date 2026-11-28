"""Whether a website's robots.txt lets SIMBA use a page (2026-11-13).

The advisor's direction keeps every rule, and one of them is to respect each
site's robots.txt. Asked once, before the AI planner opens a page nobody
wrote a plan for; a page the site asks programs not to use is never opened
(`goal.answered` `not_allowed`). Our own copies, on this machine, are not
asked.

Read as the standard says (RFC 9309, 2026-11-27): a robots.txt the server does
not give (any 4xx: 404, and 401 or 403 from a shield that turns programs away)
states no rules, so nothing is disallowed; a server error (5xx) is read as
"no", and so is a site that does not answer in time — SIMBA would rather not
start than start where it was not allowed. Until 2026-11-27 a 401 or 403 was
read as "no", and NADRA's fee page, which its site forbids nothing on, was
refused.
"""

from __future__ import annotations

import asyncio
import logging
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

log = logging.getLogger("simba.robots")

#: Who SIMBA says it is, to robots.txt. The browser it drives sends its own.
USER_AGENT = "SIMBA"
TIMEOUT_S = 6.0
LOCAL = ("127.0.0.1", "localhost")


def _read(address: str) -> str:
    """`allowed`, `not_allowed` or `not_answering` (2026-11-27: a website that
    did not answer was said to forbid programs; see `verdict`)."""
    parts = urlsplit(address)
    robots = urljoin(f"{parts.scheme}://{parts.netloc}", "/robots.txt")
    parser = RobotFileParser()
    request = urllib.request.Request(robots, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        # RFC 9309, 2.3.1.3 and 2.3.1.4 (2026-11-27): a robots.txt the server
        # does not give (any 4xx, 401 and 403 included) states no rules, and a
        # server error (5xx) is read as "everything disallowed". NADRA's shield
        # answers 403 "Access Denied" to any program asking for robots.txt,
        # while its pages open in a browser; read as "no", SIMBA refused a
        # government fee page whose site forbids nothing.
        return "allowed" if error.code < 500 else "not_answering"
    except (urllib.error.URLError, TimeoutError, OSError):
        return "not_answering"
    if body.lstrip().lower().startswith(("<!doctype", "<html")):
        return "allowed"  # a page, not rules: the site has none
    parser.parse(body.splitlines())
    return "allowed" if parser.can_fetch(USER_AGENT, address) else "not_allowed"


async def verdict(address: str) -> str:
    """`allowed`, `not_allowed` (its robots.txt says no), or `not_answering`
    (no robots.txt could be read: the website is down, does not exist, or this
    computer is offline; `site_check.trouble` says which). Either of the last
    two means SIMBA does not start. Never raises."""
    if (urlsplit(address).hostname or "") in LOCAL:
        return "allowed"
    try:
        said = await asyncio.to_thread(_read, address)
    except Exception:  # noqa: BLE001 - an unreadable answer is not permission
        said = "not_answering"
    log.info("robots.txt on %s: %s", urlsplit(address).netloc, said.replace("_", " "))
    return said


async def allowed(address: str) -> bool:
    """Whether SIMBA may open `address`. Never raises."""
    return await verdict(address) == "allowed"
