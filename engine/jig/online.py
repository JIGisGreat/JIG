"""Whether JIG appears to be offline (docs/editors/window/status-bar.md#offline): what the
background syncs (mail, accounts' calendars, address books and task lists, subscribed calendars)
last heard from each server, so that when none can be reached the window says so once, rather
than each sync its own error.

Each sync tells `Online` how it went, with the server it asked (a URL or a host name):

- **reached** it, or the server answered with a refusal of its own (a 4xx or 5xx, a sign-in
  refused), which shows the network works;
- or **couldn't reach** it: a connection refused or cut, an address that doesn't resolve, no
  route, or no answer in time (`unreachable`).

JIG appears offline while every server heard from in the last `FRESH` seconds couldn't be
reached: "You appear to be offline", or, when they're all one server, "Can't reach {host}".
A sync's warning for a network failure is held for `HOLD` seconds, folded under the notice, and
logged only if the notice doesn't come (one server down while the rest answer) and the sync
hasn't recovered meanwhile."""

from __future__ import annotations

import errno
import socket
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

import aioimaplib
import httpx2 as httpx

from .log import EngineLog

# How long what a server last did says anything about now: longer than the five minutes
# between syncs, so each server has been asked again by then.
FRESH = 600.0
# How long a sync's warning for a network failure waits to be folded under the notice.
HOLD = FRESH
# An OSError's numbers that mean the network, not the server.
NO_ROUTE = {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN, errno.EHOSTDOWN}


def unreachable(e: BaseException) -> bool:
    """Whether `e`, or what caused it, is the network failing: a connection refused, reset or
    timed out, a name that doesn't resolve, no route. A server's own refusal, a certificate
    refused, or an answer that couldn't be read, isn't."""
    if _certificate(e):  # the server answered, whatever the client wrapped its refusal in
        return False
    seen: set[int] = set()
    at: BaseException | None = e
    while at is not None and id(at) not in seen:
        seen.add(id(at))
        if _network(at):
            return True
        at = at.__cause__ or (None if at.__suppress_context__ else at.__context__)
    return False


def _certificate(e: BaseException) -> bool:
    """Whether TLS failed anywhere behind `e`: httpcore wraps `ssl.SSLError` in the
    `ConnectError` a refused connection gives."""
    seen: set[int] = set()
    stack: list[BaseException | None] = [e]
    while stack:
        at = stack.pop()
        if at is None or id(at) in seen:
            continue
        if isinstance(at, (ssl.SSLError, ssl.CertificateError)):
            return True
        seen.add(id(at))
        stack += [at.__cause__, at.__context__]
    return False


def _network(e: BaseException) -> bool:
    if isinstance(e, (httpx.NetworkError, httpx.TimeoutException, aioimaplib.CommandTimeout)):
        return True
    if isinstance(e, (ConnectionError, TimeoutError, socket.gaierror)):
        return True
    return isinstance(e, OSError) and e.errno in NO_ROUTE


def host_of(where: str) -> str:
    """The host a URL names, or `where` itself when it's a host already."""
    return (urlsplit(where).hostname or "" if "://" in where else where).lower()


@dataclass
class Online:
    """What each server last did, and the notice it makes. `announce` is given
    `{"type": "offline", "hosts": [...]}` as the notice changes (no hosts: it's gone)."""

    log: EngineLog
    announce: Callable[[dict[str, Any]], None]
    clock: Callable[[], float] = time.time
    # Each server's host: when it was last asked, and whether it was reached.
    heard: dict[str, tuple[float, bool]] = field(default_factory=dict)
    # The syncs that asked each host, so a host none uses any more is forgotten.
    users: dict[str, set[str]] = field(default_factory=dict)
    # Each sync's warning held back: since when, what it says, and its entry's fields.
    held: dict[str, tuple[float, str, dict[str, Any]]] = field(default_factory=dict)
    # The servers that can't be reached while JIG appears offline; empty while it doesn't.
    down: list[str] = field(default_factory=list)

    def reached(self, where: str, key: str) -> None:
        """The sync `key` reached the server at `where`."""
        if host := host_of(where):
            self._heard(host, key, True)
        self.held.pop(key, None)
        self.settle()

    def failed(
        self, where: str, key: str, e: BaseException, warning: str | None, **fields: Any
    ) -> None:
        """The sync `key` failed with `e` asking the server at `where`; `warning` is what it
        would log (None when it said so before). A network failure's is held; another's is
        logged now, and counts as the server reached."""
        host = host_of(where)
        if not unreachable(e) or not host:
            if host:
                self._heard(host, key, True)
            self.held.pop(key, None)
            if warning:
                self.log.warning(warning, source="jig", **fields)
        else:
            self._heard(host, key, False)
            if warning and key not in self.held:
                self.held[key] = (self.clock(), warning, fields)
        self.settle()

    def _heard(self, host: str, key: str, reached: bool) -> None:
        self.heard[host] = (self.clock(), reached)
        self.users.setdefault(host, set()).add(key)

    def gone(self, key: str) -> None:
        """What the sync `key` asked no longer counts (its calendar, address book or task list
        was deleted), unless another sync asks the same server."""
        self.held.pop(key, None)
        for host, keys in list(self.users.items()):
            keys.discard(key)
            if not keys:
                del self.users[host]
                self.heard.pop(host, None)
        if self.down and not self.heard:  # nothing left to be offline from, nor back online
            self.down = []
            self.announce({"type": "offline", "hosts": []})
        self.settle()

    def forget(self) -> None:
        """What servers did no longer counts (an account changed or went): it's heard afresh,
        and the notice goes without saying JIG is back online."""
        self.heard.clear()
        self.users.clear()
        if self.down:
            self.down = []
            self.announce({"type": "offline", "hosts": []})

    def settle(self) -> None:
        """The notice worked out again, announced and logged when it changes; warnings held
        long enough while there's none are logged."""
        now = self.clock()
        self.heard = {h: x for h, x in self.heard.items() if x[0] + FRESH > now}
        fresh = self.heard.values()
        down = sorted(self.heard) if fresh and not any(ok for _, ok in fresh) else []
        if down != self.down:
            self._said(self.down, down)
            if not down:  # what's held waits afresh, for its sync to try again
                self.held = {k: (now, w, f) for k, (_, w, f) in self.held.items()}
            self.down = down
            self.announce({"type": "offline", "hosts": down})
        if down:
            return
        for key, (since, warning, fields) in list(self.held.items()):
            if since + HOLD <= now:
                del self.held[key]
                self.log.warning(warning, source="jig", **fields)

    def _said(self, was: list[str], down: list[str]) -> None:
        """Info told as it starts, and again when one server becomes several."""
        if down and (not was or (len(was) == 1 and len(down) > 1)):
            if len(down) == 1:
                self.log.warning(
                    f"Can't reach {down[0]}: its syncs try again on their own", source="jig"
                )
            else:
                self.log.warning(
                    f"You appear to be offline: {len(down)} servers can't be reached "
                    f"({', '.join(down)}). Syncs try again on their own",
                    source="jig",
                )
        elif was and not down:
            self.log.info("Back online: syncs carry on", source="jig")
