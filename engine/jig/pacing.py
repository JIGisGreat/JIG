"""Web requests paced per site (docs/architecture/safeguards/what-goes-out.md#pacing): a steady
rate, a cap on requests open at once, and a site's `429` or `503` with `Retry-After` held to; and
robots.txt read and kept per site.

A site is a host name, lower-case, without its port, or the address an IP host spells however it's
written (`site_of`). This machine and the local network aren't paced (`local`): they're the user's
own, and nothing sent to them reaches anyone else. The pace is the engine's, across every run, so
many runs at once can't multiply it."""

from __future__ import annotations

import asyncio
import ipaddress
import re
import time
import urllib.robotparser
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime

# A burst of this many goes at once before the steady rate takes over.
BURST = 5
# What a site asked to be left for longer than this, in seconds, isn't waited for: the request
# fails, saying when to try again.
MOST_WAIT = 60.0
# The longest a site's Retry-After is held, and how long a 429 without one holds it.
MOST_HOLD = 3600.0
HOLD = 10.0
# The most sites kept, the one used longest ago forgotten first.
SITES_KEPT = 5000
# robots.txt is read again after this, and the most kept.
ROBOTS_FOR = 3600.0
ROBOTS_KEPT = 1000
# A robots.txt that couldn't be read allows everything for this long before it's tried again.
ROBOTS_FAILED_FOR = 300.0
# The longest Crawl-delay followed, in seconds.
MOST_DELAY = 30.0
# Names on the local network by their ending, as routers and mDNS give them.
LOCAL_ENDINGS = (".local", ".lan", ".home.arpa", ".internal", ".localdomain")
# robots.txt is read for this user agent's rules.
AGENT = "JIG"


# One part of an IPv4 address as inet_aton reads it: decimal, octal with a leading 0, or hex.
_PART = re.compile(r"0[xX][0-9a-fA-F]*|[0-9]+")


def _ipv4(host: str) -> ipaddress.IPv4Address | None:
    """The IPv4 address a host spells in any form inet_aton takes (`1572395042`, `0x5db8d822`,
    `127.1`, `0177.0.0.1`), which the system's resolver connects to as that address."""
    parts = host.split(".")
    if not 1 <= len(parts) <= 4 or not all(_PART.fullmatch(p) for p in parts):
        return None
    nums = []
    for p in parts:
        if p[:2].lower() == "0x":
            nums.append(int(p[2:] or "0", 16))
        elif len(p) > 1 and p.startswith("0"):
            try:
                nums.append(int(p, 8))
            except ValueError:
                return None
        else:
            nums.append(int(p))
    *front, last = nums
    if any(n > 255 for n in front) or last >= 256 ** (4 - len(front)):
        return None
    value = last
    for i, n in enumerate(front):
        value += n << (8 * (3 - i))
    return ipaddress.IPv4Address(value)


def _ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return _ipv4(host)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _plain(host: str) -> str:
    return host.strip("[]").lower().rstrip(".")


def site_of(host: str) -> str:
    """What a site is counted by: an IP host as the address it spells, so every spelling of one
    address is one site; a name lower-case, without a dot at its end."""
    host = _plain(host)
    ip = _ip(host)
    return str(ip) if ip is not None else host


def local(host: str) -> bool:
    """Whether a host is this machine or on the local network: a loopback, private or
    link-local address however it's written, `localhost`, a name without a dot, or one with a
    local ending. A name that resolves to a local address isn't told: it's paced as any site."""
    host = _plain(host)
    if not host:
        return False
    ip = _ip(host)
    if ip is None:
        return host == "localhost" or "." not in host or host.endswith(LOCAL_ENDINGS)
    return ip.is_loopback or ip.is_private or ip.is_link_local


def retry_after(value: str | None) -> float | None:
    """A Retry-After header's seconds from now: a number of seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError, IndexError):
        return None


class TooLong(Exception):
    """A site asked to be left longer than `MOST_WAIT`: how long, in seconds."""

    def __init__(self, wait: float):
        super().__init__(wait)
        self.wait = wait


@dataclass
class Site:
    # When the next request is due by the steady rate (a virtual time: GCRA's).
    due: float = 0.0
    # Until when the site asked to be left (Retry-After).
    held: float = 0.0
    open: int = 0
    # Requests waiting for a place, in the order they came: `done` hands each its place.
    waiting: deque[asyncio.Future[None]] = field(default_factory=deque)


Sleep = Callable[[float], Awaitable[None]]


class Pacer:
    """Every site's pace, the engine's. `clock` and `sleep` are swapped by tests."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, sleep: Sleep = asyncio.sleep):
        self.clock = clock
        self.sleep = sleep
        self.sites: OrderedDict[str, Site] = OrderedDict()

    def site(self, host: str) -> Site:
        """A site's pace, kept for the `SITES_KEPT` used last. One with requests open or
        waiting, or held by its Retry-After, isn't forgotten, so while that many are, more are
        kept."""
        s = self.sites.get(host)
        if s is None:
            s = self.sites[host] = Site()
            now = self.clock()
            while len(self.sites) > SITES_KEPT:
                idle = next(
                    (k for k, v in self.sites.items() if not (v.open or v.waiting or v.held > now)),
                    None,
                )
                if idle is None:
                    break
                del self.sites[idle]
        self.sites.move_to_end(host)
        return s

    async def turn(self, host: str, rate: float, connections: int, delay: float = 0.0) -> Site:
        """Wait for a request's turn at a site: what it asked to be left for, a place among the
        requests open at once (in the order they asked), then the steady rate: a burst of
        `BURST` first, or for a request that follows robots.txt with a Crawl-delay (`delay`),
        each that far after the one before. Raises `TooLong` for a wait the site asked for past
        `MOST_WAIT`. Give the place back with `done`."""
        s = self.site(host)
        now = self.clock()
        if s.held > now:
            if s.held - now > MOST_WAIT:
                raise TooLong(s.held - now)
            await self.sleep(s.held - now)
        if s.open < connections and not s.waiting:
            s.open += 1
        else:
            waiter: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            s.waiting.append(waiter)
            try:
                await waiter  # `done` hands this request its place
            except BaseException:
                if waiter.done() and not waiter.cancelled():
                    self.done(s)  # handed a place, then stopped: the next takes it
                elif waiter in s.waiting:
                    s.waiting.remove(waiter)
                raise
        try:
            delay = min(delay, MOST_DELAY)
            interval = max(1.0 / rate, delay)
            burst = 1 if delay else BURST
            now = self.clock()
            due = max(s.due, now)
            s.due = due + interval
            wait = due - now - (burst - 1) * interval
            if wait > 0:
                await self.sleep(wait)
        except BaseException:
            self.done(s)
            raise
        return s

    def done(self, s: Site) -> None:
        """A request's place given back: handed to the first still waiting, or freed."""
        while s.waiting:
            waiter = s.waiting.popleft()
            if not waiter.done():
                waiter.set_result(None)
                return
        s.open = max(0, s.open - 1)

    def answered(self, s: Site, status: int, retry: str | None) -> None:
        """A site's answer: a `429`, or a `503` with Retry-After, holds it."""
        if status not in (429, 503):
            return
        wait = retry_after(retry)
        if wait is None:
            if status == 503:
                return
            wait = HOLD
        s.held = max(s.held, self.clock() + min(wait, MOST_HOLD))


class Robots:
    """Each site's robots.txt as last read, kept `ROBOTS_FOR` (`ROBOTS_FAILED_FOR` when it
    couldn't be read), and the reads under way, one per site, which every request waits for."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        # Each origin's: until when it's kept, and its rules.
        self.kept: OrderedDict[str, tuple[float, urllib.robotparser.RobotFileParser]] = (
            OrderedDict()
        )
        self.reading: dict[str, asyncio.Future[urllib.robotparser.RobotFileParser | None]] = {}

    def get(self, origin: str) -> urllib.robotparser.RobotFileParser | None:
        got = self.kept.get(origin)
        if got is None or self.clock() >= got[0]:
            return None
        return got[1]

    def keep(self, origin: str, status: int, text: str) -> urllib.robotparser.RobotFileParser:
        """A site's robots.txt as RFC 9309 reads an answer: a 4xx allows everything, a 5xx
        allows nothing, a 2xx is its rules."""
        parser = urllib.robotparser.RobotFileParser()
        if 400 <= status < 500:
            parser.parse([])
        elif status >= 500:
            parser.parse(["User-agent: *", "Disallow: /"])
        else:
            parser.parse(text.splitlines())
        return self._kept(origin, parser, ROBOTS_FOR)

    def failed(self, origin: str) -> urllib.robotparser.RobotFileParser:
        """A robots.txt that couldn't be reached: everything allowed, for a few minutes."""
        parser = urllib.robotparser.RobotFileParser()
        parser.parse([])
        return self._kept(origin, parser, ROBOTS_FAILED_FOR)

    def _kept(
        self, origin: str, parser: urllib.robotparser.RobotFileParser, until: float
    ) -> urllib.robotparser.RobotFileParser:
        self.kept[origin] = (self.clock() + until, parser)
        self.kept.move_to_end(origin)
        while len(self.kept) > ROBOTS_KEPT:
            self.kept.popitem(last=False)
        return parser


def allows(parser: urllib.robotparser.RobotFileParser, url: str) -> bool:
    return parser.can_fetch(AGENT, url)


def crawl_delay(parser: urllib.robotparser.RobotFileParser) -> float:
    try:
        delay = parser.crawl_delay(AGENT)
    except (AttributeError, ValueError):
        return 0.0
    return float(delay or 0.0)
