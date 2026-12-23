"""Slowing guesses down (docs/architecture/sign-in/signing-in.md#signing-in). JIG has one user, who
has no reason to get it wrong more than a time or two, so it's strict:

- **Per address:** after three wrong tries, each next one must wait after the last, from five
  seconds, tripling, up to five minutes. A try sooner is refused unchecked. An IPv6 address is
  counted by its /56 (`visitors.WIDE`), the network a home is given, any address of which its
  owner can send from.
- **Blocked:** ten wrong tries from an address in a day, and it's refused for six hours. Kept in
  memory, so restarting the engine lifts it.
- **From everywhere,** against guessing from many addresses: after twenty wrong tries in an hour,
  or sixty in a day (a slow spread from many addresses, each under its own waits), an address's
  waits start from its first wrong try, not its fourth, and one with three wrong
  tries waits the same waits counted from everyone's. And every address that hasn't signed in
  before takes turns: one checked try every `TURN` seconds among them all, each given its turn
  in the order it first asked and told when to come back (`Retry-After`), so a flood gets at most
  `3600 / TURN` guesses an hour however many addresses it has, and the owner, from an address
  of their own, is checked when their turn comes, after the flood's addresses ahead of them.
  An address that has signed in before (`known`: a session's, or one this throttle let in)
  doesn't take turns, so the owner from their usual place gets in at once.

Tries are checked one at a time, so many sent at once don't get round any of it, and a refused
one is answered at once rather than held, so a flood doesn't queue in front of the user. A burst
is told as it starts (`on_wrong`, an address's third wrong try in an hour; `on_flood`, everyone's
reaching either limit), for the security log.

API tokens are 32 random bytes, so a wrong one isn't a guess worth counting with these; but a
flood of them is still a scan, so `TokenTries` refuses the wrong tokens of an address that sends
`MOST_WRONG_TOKENS` of them in a while (a right one is let in), and tells of everyone's past
`FLOOD_OF_TOKENS` in an hour."""

from __future__ import annotations

import asyncio
import ipaddress
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import TypeVar

from ..visitors import WIDE, visitor

FREE_TRIES = 3
FIRST_WAIT = 5.0
MAX_WAIT = 5 * 60.0
# The waits count the wrong tries in the last hour.
WINDOW = 3600.0
BLOCK_AFTER = 10
BLOCK_WINDOW = 24 * 3600.0
BLOCKED_FOR = 6 * 3600.0
# From every address together.
FREE_TRIES_EVERYWHERE = 20
# And in a day, against a slow spread that never reaches the hour's.
FREE_TRIES_DAY = 60
# Then one checked try every TURN seconds among addresses not known, each to come back for its turn
# within LATE seconds after it, or lose it.
TURN = 30.0
LATE = 60.0
# The most addresses waiting their turn, so a flood can't fill the memory.
MOST_WAITING = 100_000
# A wait is worked out as FIRST_WAIT * 3 ** over, the power capped long past MAX_WAIT.
MOST_OVER = 10

T = TypeVar("T")


def backoff(failures: int, free: int = FREE_TRIES) -> float:
    """How long after the last wrong try the next may come."""
    over = failures - free
    return 0.0 if over < 0 else min(MAX_WAIT, FIRST_WAIT * 3.0 ** min(over, MOST_OVER))


class Refused(Exception):
    """Too soon after wrong tries, or from a blocked address: `retry_after` seconds."""

    def __init__(self, retry_after: float, blocked: bool):
        super().__init__(retry_after, blocked)
        self.retry_after = retry_after
        self.blocked = blocked


class Throttle:
    """The wrong tries at signing in, setting up and unlocking, by address. `on_block` hears of
    an address blocked; `known` is whether an address (as `visitor` counts it) has signed in
    before."""

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        on_block: Callable[[str], None] = lambda _: None,
        known: Callable[[str], bool] = lambda _: False,
        on_wrong: Callable[[str, int], None] = lambda _a, _n: None,
        on_flood: Callable[[int, bool], None] = lambda _n, _day: None,
    ):
        self.clock = clock or (lambda: time.monotonic())  # looked up each time: tests move it
        self.on_block = on_block
        self.known = known
        # Told of an address's burst of wrong tries, and of everyone's (how many, and whether
        # it's the day's limit that was reached rather than the hour's).
        self.on_wrong = on_wrong
        self.on_flood = on_flood
        self.failures: dict[str, list[float]] = {}
        self.everywhere: list[float] = []
        self.blocked: dict[str, float] = {}  # address: until
        # Addresses let in by a right try, known from then on.
        self.let_in: set[str] = set()
        # While everyone's tries are waited on: each address's turn, in the order they asked,
        # and when the next one after the last given is.
        self.turns: dict[str, float] = {}
        self.next_turn = 0.0
        self._lock: asyncio.Lock | None = None

    def _forget(self, now: float) -> None:
        self.everywhere = [t for t in self.everywhere if t > now - BLOCK_WINDOW]
        for address in list(self.failures):
            kept = [t for t in self.failures[address] if t > now - BLOCK_WINDOW]
            if kept:
                self.failures[address] = kept
            else:
                del self.failures[address]
        self.blocked = {a: until for a, until in self.blocked.items() if until > now}
        self.turns = {a: turn for a, turn in self.turns.items() if turn + LATE > now}

    def _wait(self, times: list[float], free: int, now: float) -> float:
        recent = [t for t in times if t > now - WINDOW]
        if not recent:
            return 0.0
        return max(0.0, recent[-1] + backoff(len(recent), free) - now)

    def refusal(self, address: str) -> Refused | None:
        """Why a try from `address` now would be refused, or None, when it's checked: a try let
        through while everyone's tries are waited on takes its turn."""
        now = self.clock()
        self._forget(now)
        address = visitor(address, WIDE)
        if address in self.blocked:
            return Refused(self.blocked[address] - now, True)
        mine = self.failures.get(address, [])
        known = address in self.let_in or self.known(address)
        busy = 0.0 if known else self._wait(self.everywhere, FREE_TRIES_EVERYWHERE, now)
        # A slow spread over the day: no wait of everyone's, but turns all the same.
        spread = not known and len(self.everywhere) >= FREE_TRIES_DAY
        # While everyone's tries are waited on, an address's own wait starts from its first.
        wait = self._wait(mine, 1 if busy or spread else FREE_TRIES, now)
        if len([t for t in mine if t > now - WINDOW]) >= FREE_TRIES:
            wait = max(wait, busy)
        if wait <= 0 and (busy or spread):
            wait = self._turn(address, now)
        return Refused(wait, False) if wait > 0 else None

    def _turn(self, address: str, now: float) -> float:
        """How long until `address`'s turn, given one after the last if it has none; 0 takes it."""
        turn = self.turns.get(address)
        if turn is None:
            turn = max(now, self.next_turn)
            if len(self.turns) >= MOST_WAITING:
                return turn - now  # not kept: asked again, it may find room
            self.turns[address] = turn
            self.next_turn = turn + TURN
        if turn > now:
            return turn - now
        del self.turns[address]
        return 0.0

    def failed(self, address: str) -> None:
        now = self.clock()
        address = visitor(address, WIDE)
        mine = self.failures.setdefault(address, [])
        mine.append(now)
        self.everywhere.append(now)
        if len([t for t in mine if t > now - WINDOW]) == FREE_TRIES:
            self.on_wrong(address, FREE_TRIES)
        hour = len([t for t in self.everywhere if t > now - WINDOW])
        if hour == FREE_TRIES_EVERYWHERE:
            self.on_flood(hour, False)
        elif len(self.everywhere) == FREE_TRIES_DAY and hour < FREE_TRIES_EVERYWHERE:
            self.on_flood(FREE_TRIES_DAY, True)
        if len(mine) >= BLOCK_AFTER:
            self.blocked[address] = now + BLOCKED_FOR
            del self.failures[address]
            self.on_block(address)

    async def attempt(self, address: str, check: Callable[[], Awaitable[T]]) -> T:
        """`check`, unless it's too soon (`Refused`). A falsy result counts as wrong; a right one
        clears this address's wrong tries."""
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            if refused := self.refusal(address):
                raise refused
            result = await check()
            if result:
                self.failures.pop(visitor(address, WIDE), None)
                self.let_in.add(visitor(address, WIDE))
            else:
                self.failed(address)
            return result


# Wrong API tokens from one address in a while before it's refused, and for how long.
MOST_WRONG_TOKENS = (30, 600.0)
TOKENS_REFUSED_FOR = 600.0
# Everyone's wrong tokens in an hour that are told of, once an hour.
FLOOD_OF_TOKENS = 300


class TokenTries:
    """Wrong API tokens, by address (as `visitor` counts it): one that sends too many has its
    wrong tokens refused for a while, so a scan stops there; a right token is let in from it all
    the same, as the owner's script isn't kept out by a scan from the same address. A request
    without a token, a browser's session, isn't held. `on_wrong` hears of an address refused,
    `on_flood` of everyone's wrong tokens reaching `FLOOD_OF_TOKENS` in an hour.

    Every request pays only what it needs: the hour's count is a deque trimmed from its front,
    an address's wrong tokens are kept at most `MOST_WRONG_TOKENS`, refusals are dropped as they're
    found over, and the addresses kept are at most `MOST_WAITING`, the one seen longest ago
    forgotten first."""

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        on_wrong: Callable[[str], None] = lambda _: None,
        on_flood: Callable[[int], None] = lambda _: None,
    ):
        self.clock = clock or (lambda: time.monotonic())
        self.on_wrong = on_wrong
        self.on_flood = on_flood
        # Each address's wrong tokens within the span, the least recently seen first.
        self.wrong: dict[str, deque[float]] = {}
        self.refused: dict[str, float] = {}  # address: until, the least recently seen first
        self.everywhere: deque[float] = deque()
        self.told = -WINDOW

    def refusal(self, address: str) -> float:
        """How long `address`'s wrong tokens are refused, or 0."""
        now = self.clock()
        address = visitor(address, WIDE)
        until = self.refused.get(address, 0.0)
        if until <= now:
            self.refused.pop(address, None)
            return 0.0
        return until - now

    def failed(self, address: str) -> None:
        now = self.clock()
        address = visitor(address, WIDE)
        most, span = MOST_WRONG_TOKENS
        mine = self.wrong.pop(address, None) or deque()  # popped and put back: seen last
        while mine and mine[0] <= now - span:
            mine.popleft()
        mine.append(now)
        if len(mine) >= most:
            self._refuse(address, now)
            self.on_wrong(address)
        else:
            self.wrong[address] = mine
        while self.everywhere and self.everywhere[0] <= now - WINDOW:
            self.everywhere.popleft()
        self.everywhere.append(now)
        if len(self.everywhere) >= FLOOD_OF_TOKENS and now - self.told >= WINDOW:
            self.told = now
            self.on_flood(len(self.everywhere))
        while len(self.wrong) > MOST_WAITING:
            del self.wrong[next(iter(self.wrong))]

    def _refuse(self, address: str, now: float) -> None:
        self.refused.pop(address, None)
        self.refused[address] = now + TOKENS_REFUSED_FOR
        # Dropped from the front while over (all alike in length, so the front ends first).
        while self.refused and (
            len(self.refused) > MOST_WAITING or next(iter(self.refused.values())) <= now
        ):
            del self.refused[next(iter(self.refused))]


# What an address may ask of the open endpoints signed out in a minute: the sign-in page asks
# for five or so as it loads.
OPEN_ASKS = (120, 60.0)


class OpenAsks:
    """Signed-out requests to the open endpoints, by address (as `visitor` counts it, at /56):
    past `OPEN_ASKS` in a minute an address is refused until the minute is over, so the sign-in
    screen's picture and the rest can't be asked for as fast as a script can. A request with a
    session or a token isn't counted, nor one from this machine (the scripts that wait for the
    engine to start ask its health many times). A count per address and minute, the addresses
    kept at most `MOST_WAITING`, the one seen longest ago forgotten first."""

    def __init__(self, clock: Callable[[], float] | None = None):
        self.clock = clock or (lambda: time.monotonic())
        self.asked: dict[str, tuple[float, int]] = {}  # address: (minute's start, count)

    def refusal(self, address: str) -> float:
        """Count a request from `address`: 0 to answer it, else the seconds to wait."""
        if _here(address):
            return 0.0
        most, span = OPEN_ASKS
        now = self.clock()
        who = visitor(address, WIDE)
        start, count = self.asked.pop(who, (now, 0))
        if now - start >= span:
            start, count = now, 0
        self.asked[who] = (start, count + 1)
        if len(self.asked) > MOST_WAITING:
            del self.asked[next(iter(self.asked))]
        return 0.0 if count < most else span - (now - start)


def _here(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False
