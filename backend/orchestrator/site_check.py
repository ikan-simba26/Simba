"""Which website a task is for, checked before anything opens (2026-11-27).

Live, 27 Nov: "priceoye.pk" typed as "price.oye.pk" in the website box was
told "price.oye.pk asks programs like me not to use that page". The website
does not exist; robots.txt was never read. A person told the wrong reason
cannot fix the real one. So, before a page opens:

  * the website box may hold an address, a listed website's name, or a bare
    name ("priceoye", "price oye"). A name is looked up in the list, then
    tried as an address under the usual endings (.pk, .com.pk, .com …), the
    first that exists kept: the read-back that follows says the website, so
    the person sees the guess before anything is done;
  * a website the goal names and a different one in the box: which one is the
    person's to say, never settled by which field wins;
  * a website that does not exist: said so, with the nearest that does
    ("Did you mean priceoye.pk?") when one is near: stray dots, a missing or
    extra "www.", a listed website one or two letters off;
  * a website that does not answer: said so, and a computer that is offline is
    told so rather than blamed on the website.

Nothing here reads a page: it asks the name service whether a host exists.
"""

from __future__ import annotations

import asyncio
import difflib
import re
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from backend.orchestrator.catalogue import (_IN_SENTENCE, _NOT_HOSTS, CatalogueError,
                                            CatalogueStore, clean_address, host_of)

#: How long the name service is given for one name.
RESOLVE_S = 4.0
#: The endings a bare name is tried under, in the order one is chosen: the
#: government's own first, then this country's, then the world's. Live, 27
#: Nov: "nadra", "hec" and "dgip" each exist under .com.pk or .com too, and
#: those are not the offices people mean.
ENDINGS = (".gov.pk", ".pk", ".com.pk", ".com", ".edu.pk", ".org.pk", ".org", ".net")
#: Hosts that always exist, asked when a website does not: no answer from
#: them means this computer is offline, not that the website is gone.
ALWAYS_THERE = ("one.one.one.one", "dns.google")
LOCAL = ("127.0.0.1", "localhost")
#: What a website box may hold that is a name, not an address.
_NAME = re.compile(r"^[a-z0-9][a-z0-9 .'&-]{1,60}$", re.IGNORECASE)


@dataclass(frozen=True)
class Settled:
    """The website a task is for, or why it cannot be decided here.

    `problem` is a `goal.answered` reason code, never words: `two_sites`
    (`site` from the box, `suggestion` from the goal), `no_such_site` (with a
    `suggestion` when one is near), `site_down`, `offline`."""

    site: str | None
    problem: str | None = None
    suggestion: str | None = None


async def exists(host: str) -> bool | None:
    """Whether a host has an address: True, False when the name service says
    there is no such name, None when it could not be asked in time."""
    if not host or host in LOCAL:
        return True

    def ask() -> bool:
        try:
            socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            return True
        except socket.gaierror as error:
            # EAI_AGAIN: the name service itself did not answer.
            if getattr(socket, "EAI_AGAIN", None) == error.errno:
                raise TimeoutError from error
            return False

    try:
        return await asyncio.wait_for(asyncio.to_thread(ask), RESOLVE_S)
    except (asyncio.TimeoutError, TimeoutError, OSError):
        return None


async def online() -> bool:
    """Whether this computer can reach the internet at all."""
    for host in ALWAYS_THERE:
        if await exists(host):
            return True
    return False


def _with_host(address: str, host: str) -> str:
    parts = urlsplit(address)
    netloc = host + (f":{parts.port}" if parts.port else "")
    return urlunsplit((parts.scheme or "https", netloc, parts.path or "/", parts.query, ""))


def near_hosts(host: str, listed: list[str]) -> list[str]:
    """Hosts a mistyped one may have meant, most likely first."""
    host = (host or "").lower().strip(".")
    bare = host[4:] if host.startswith("www.") else host
    labels = bare.split(".")
    found: list[str] = []

    def add(candidate: str) -> None:
        if candidate and candidate != host and candidate not in found:
            found.append(candidate)

    # A listed website one or two letters off, or the same name with a dot in it.
    squashed = bare.replace(".", "")
    for other in listed:
        if other.replace(".", "") == squashed:
            add(other)
    for other in difflib.get_close_matches(bare, listed, n=2, cutoff=0.82):
        add(other)
    # A stray dot: "price.oye.pk" was "priceoye.pk". Each pair of neighbouring
    # labels joined, the ending kept.
    for index in range(len(labels) - 2):
        joined = labels[:index] + [labels[index] + labels[index + 1]] + labels[index + 2:]
        add(".".join(joined))
    # "www." missing or extra.
    add(bare if host.startswith("www.") else f"www.{bare}")
    # A ".com" where ".com.pk" was meant, and the other way.
    if bare.endswith(".com"):
        add(bare + ".pk")
    if bare.endswith(".com.pk"):
        add(bare[:-3])
    return found


def _name_of(typed: str) -> str | None:
    """A bare website name ("priceoye", "Price Oye") as one host word, or None."""
    text = (typed or "").strip()
    if not _NAME.match(text) or "." in text.strip("."):
        return None
    word = re.sub(r"[^a-z0-9-]", "", text.lower())
    return word if len(word) >= 3 else None


#: A domain parked or for sale: a name that exists and is no website.
_PARKED = re.compile(
    r"(domain (?:is |may be )?for sale|buy this domain|this domain (?:is|has been|may be)|"
    r"parked (?:free|domain|by)|domain parking|hugedomains|sedo|dan\.com|afternic|"
    r"godaddy\.com/forsale|the domain .{0,40} is for sale|coming soon)", re.IGNORECASE)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
#: How long one home page is given, and how much of it is read.
HOME_S = 5.0
HOME_BYTES = 60_000


def _home(address: str) -> tuple[str, bool] | None:
    """Where a website's home page ends up after its redirects, and whether it
    is parked; None when it does not answer at all."""
    request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0 SIMBA"})
    try:
        with urllib.request.urlopen(request, timeout=HOME_S) as response:  # noqa: S310
            final = response.geturl()
            body = response.read(HOME_BYTES).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        # A shield that turns programs away (NADRA answers 403) is a website.
        return (error.geturl() or address, False) if error.code < 500 else None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    title = _TITLE.search(body)
    said = (title.group(1) if title else "") + " " + body[:20_000]
    return final, bool(_PARKED.search(said))


async def _home_in_time(address: str) -> tuple[str, bool] | None:
    """`_home`, given `HOME_S`; one that takes longer counts as a website."""
    try:
        return await asyncio.wait_for(asyncio.to_thread(_home, address), HOME_S)
    except asyncio.TimeoutError:
        return address, False


async def _guess(name: str) -> str | None:
    """The website a bare name is, as an address: the first ending (in
    `ENDINGS`' order) that exists and is a website, not a parked domain or one
    for sale; at the address its home page ends up at, when that is still the
    name's. Every ending is asked at once: one at a time took up to 16s.

    The read-back that follows names the website, so the person sees the
    guess before anything is done, and can say no."""
    async def probe(ending: str) -> str | None:
        address = f"https://{name}{ending}/"
        if not await exists(name + ending):
            return None
        home = await _home_in_time(address)
        if home is None or home[1]:
            return None
        return home[0] if name in host_of(home[0]) else address

    # All asked at once, answered in order: the first real one is kept as
    # soon as it is known, without waiting for the slower ones after it.
    probes = [asyncio.create_task(probe(ending)) for ending in ENDINGS]
    try:
        for asked in probes:
            found = await asked
            if found is not None:
                return found
        return None
    finally:
        for asked in probes:
            asked.cancel()


def _address(typed: str | None) -> str | None:
    try:
        return clean_address(typed) if typed else None
    except CatalogueError:
        return None


def addresses_in(goal: str) -> list[str]:
    """Every web address written in a goal, made whole, one per website."""
    found: list[str] = []
    for match in _IN_SENTENCE.finditer(goal or ""):
        candidate = match.group(1).rstrip(".?!)")
        if candidate.lower() in _NOT_HOSTS:
            continue
        address = _address(candidate)
        if address and not any(_same_place(address, seen) for seen in found):
            found.append(address)
    return found


def _same_place(one: str, other: str) -> bool:
    """Two addresses of one website: hosts equal, or one inside the other
    ("en.wikipedia.org" and "wikipedia.org")."""
    a, b = host_of(one), host_of(other)
    return a == b or a.endswith("." + b) or b.endswith("." + a)


async def settle(box: str | None, goal: str, catalogue: CatalogueStore | None) -> Settled:
    """The website for a `task.start`: from the website box, the goal, or a
    listed website the goal names; checked to exist. Never raises."""
    listed = catalogue.load().sites if catalogue is not None else []
    # Only real websites: "15.Pro" in "iPhone 15 vs 15.Pro" reads like one.
    writtens = [address for address in addresses_in(goal)
                if await exists(urlsplit(address).hostname or "") is not False]
    written = writtens[0] if writtens else None
    named = catalogue.named_in(goal) if catalogue is not None else None
    from_goal = written or (named.address if named else None)

    chosen: str | None = None
    typed = (box or "").strip() or None
    # An address of another kind ("javascript:…", "file:…", "data:…") is not
    # a website a person meant: ignored, as it was before 27 Nov.
    if (typed and re.match(r"^[a-z][a-z0-9+.-]*:(?!\d)", typed, re.IGNORECASE)
            and not re.match(r"^https?:", typed, re.IGNORECASE)):
        typed = None
    if typed:
        chosen = _address(typed)
        if chosen is None:
            # A name, not an address: a listed website first, then a guess.
            by_name = catalogue.named_in(typed) if catalogue is not None else None
            if by_name is None:
                low = typed.lower()
                by_name = next((site for site in listed if site.name.lower() == low
                                or site.id == low), None)
            if by_name is not None:
                chosen = by_name.address
            else:
                word = _name_of(typed)
                if word is None:
                    return Settled(site=None, problem="no_such_site", suggestion=None)
                chosen = await _guess(word)
                if chosen is None:
                    if not await online():
                        return Settled(site=None, problem="offline")
                    return Settled(site=f"https://{word}/", problem="no_such_site")
        # The box says one website and the goal writes the address of another:
        # the person's to say. Only a written address counts: a listed name in
        # words is too often an ordinary word ("meter readings" is not the
        # Readings bookshop), and the box is then what was meant.
        if writtens and not any(_same_place(chosen, address) for address in writtens):
            return Settled(site=chosen, problem="two_sites", suggestion=written)
    elif len(writtens) > 1:
        # Two websites written and none chosen ("compare on priceoye.pk and
        # daraz.pk"): SIMBA uses one website at a time, and which is theirs.
        return Settled(site=writtens[0], problem="two_sites", suggestion=writtens[1])
    else:
        chosen = from_goal
    if chosen is None:
        return Settled(site=None)

    host = urlsplit(chosen).hostname or ""
    there = await exists(host)
    if there:
        return Settled(site=chosen)
    if there is None or not await online():
        return Settled(site=chosen, problem="offline")
    for candidate in near_hosts(host, [site.host for site in listed]):
        if await exists(candidate):
            return Settled(site=chosen, problem="no_such_site",
                           suggestion=_with_host(chosen, candidate))
    return Settled(site=chosen, problem="no_such_site")


async def trouble(address: str) -> str | None:
    """Why a website whose robots.txt could not be read cannot be used now:
    `offline`, `no_such_site`, `site_down`."""
    if not await online():
        return "offline"
    if await exists(urlsplit(address).hostname or "") is False:
        return "no_such_site"
    return "site_down"
