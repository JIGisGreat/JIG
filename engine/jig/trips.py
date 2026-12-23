"""A run that looks like an attack, counted (docs/architecture/safeguards/what-goes-out.md#a-run-
that-looks-like-an-attack): the sites reached, the refusals from each and the connections that
failed, by one run's root (`Watch`) and by every run together over the last hour (`Watch` with
`within`), so an attack split over many runs pauses too.

A request let go and not answered yet is counted as in flight (`flying`), as a refusal or a
failure it could still be: one that would take a count past its limit with those in flight waits
for one of them to land (`full`), so requests sent at once can't pass a limit together."""

from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from dataclasses import dataclass, field

from .limits import Limits

# Failed connections are counted within this, in seconds.
FAILURES_WITHIN = 60.0
# The refusals that count: the site won't let JIG in, or wants it to slow down.
REFUSALS = (401, 403, 429)
# The most sites the hour's counts keep, the one counted longest ago forgotten first.
SITES_KEPT = 5000


@dataclass
class Met:
    """A limit a run has met: its kind (`refusals`, `hosts`, `failures`), the site for
    refusals, and how many."""

    kind: str
    count: int
    host: str = ""
    # `hour` for every run's counts together over the last hour.
    within: str = ""

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.host}"

    def info(self) -> dict[str, str]:
        out = {"kind": self.kind, "count": str(self.count)}
        out = {**out, "host": self.host} if self.host else out
        return {**out, "within": self.within} if self.within else out


def _at(m: Met, limits: Limits) -> int:
    return limits.refusals if m.kind == "refusals" else getattr(limits, m.kind)


@dataclass
class Watch:
    """The counts of one run, or with `within` (seconds) every run's over that long: the sites
    reached and when last, the refusals from each and the failed connections (within a minute
    either way)."""

    within: float | None = None
    hosts: OrderedDict[str, float] = field(default_factory=OrderedDict)
    refused: OrderedDict[str, deque[float]] = field(default_factory=OrderedDict)
    failed: deque[float] = field(default_factory=deque)
    # What each limit met is let go on to, after a Go On: twice what it was met at.
    passed: dict[str, int] = field(default_factory=dict)
    # A run's: why it was stopped at a limit, once it was: every request after fails.
    stopped: str = ""
    # The hour's: each limit stopped at, and why, while its count is at it.
    held: dict[str, str] = field(default_factory=dict)
    # The question asked now, which other requests wait for: True gone on, why it was stopped,
    # or None not answered (asked again).
    asking: asyncio.Future[bool | str | None] | None = None
    # Requests let go and not answered yet, by site, and what their waiters wait on.
    flying: dict[str, int] = field(default_factory=dict)
    landing: asyncio.Future[None] | None = None

    # ── Counting ────────────────────────────────────────────────────────────

    def _trim(self, now: float) -> None:
        while self.failed and now - self.failed[0] > FAILURES_WITHIN:
            self.failed.popleft()
        if self.within is None:
            return
        while self.hosts and now - next(iter(self.hosts.values())) > self.within:
            self.hosts.popitem(last=False)
        old = [h for h, times in self.refused.items() if not times or now - times[-1] > self.within]
        for host in old:
            del self.refused[host]

    def _refusals(self, host: str, now: float) -> int:
        times = self.refused.get(host)
        if not times:
            return 0
        if self.within is not None:
            while times and now - times[0] > self.within:
                times.popleft()
        return len(times)

    def reach(self, host: str, now: float) -> None:
        self.hosts[host] = now
        self.hosts.move_to_end(host)
        while len(self.hosts) > SITES_KEPT:
            self.hosts.popitem(last=False)

    def refuse(self, host: str, now: float) -> None:
        self.refused.setdefault(host, deque()).append(now)
        self.refused.move_to_end(host)
        while len(self.refused) > SITES_KEPT:
            self.refused.popitem(last=False)

    def fail(self, now: float) -> None:
        self.failed.append(now)

    # ── Limits ──────────────────────────────────────────────────────────────

    def counted(self, host: str, now: float) -> list[Met]:
        """What sending to `host` now would make of each count."""
        self._trim(now)
        within = "hour" if self.within is not None else ""
        return [
            Met("refusals", self._refusals(host, now), host, within),
            Met("hosts", len(self.hosts) + (host not in self.hosts), within=within),
            Met("failures", len(self.failed), within=within),
        ]

    def met(self, host: str, limits: Limits, now: float) -> Met | None:
        """A limit this would meet by sending to `host` now, unless a Go On let it past.
        Refusals and failures are met once they've come; sites once one more would pass. A
        count of the hour's back under its limit asks afresh next time."""
        for m in self.counted(host, now):
            at = _at(m, limits)
            over = m.count > at if m.kind == "hosts" else m.count >= at
            if not over:
                if self.within is not None:
                    self.passed.pop(m.key, None)
                    self.held.pop(m.key, None)
            elif m.count >= self.passed.get(m.key, 0):
                return m
        return None

    def go_on(self, m: Met) -> None:
        self.passed[m.key] = max(m.count, 1) * 2

    def go_on_with(self, host: str, kind: str, now: float) -> None:
        """Gone on at another count's limit of `kind`: this one goes on from where it is, so
        one question answers both."""
        for m in self.counted(host, now):
            if m.kind == kind and m.count >= self.passed.get(m.key, 0):
                self.go_on(m)

    # ── In flight ───────────────────────────────────────────────────────────

    def full(self, host: str, limits: Limits, now: float) -> bool:
        """Whether the requests in flight could take refusals from `host`, or failed
        connections, to where a limit is met: then one more waits for one to land."""
        mine, every = self.flying.get(host, 0), sum(self.flying.values())
        for m in self.counted(host, now):
            if m.kind == "hosts":
                continue
            ahead = mine if m.kind == "refusals" else every
            at = max(_at(m, limits), self.passed.get(m.key, 0))
            if ahead and m.count + ahead >= at:
                return True
        return False

    def sent(self, host: str) -> None:
        self.flying[host] = self.flying.get(host, 0) + 1

    def landed(self, host: str) -> None:
        left = self.flying.get(host, 0) - 1
        if left > 0:
            self.flying[host] = left
        else:
            self.flying.pop(host, None)
        if self.landing is not None and not self.landing.done():
            self.landing.set_result(None)
        self.landing = None

    async def one_lands(self) -> None:
        if self.landing is None:
            self.landing = asyncio.get_running_loop().create_future()
        # Shielded: one waiter stopped doesn't stop the others' wait.
        await asyncio.shield(self.landing)
