"""What goes out, counted (docs/architecture/safeguards/what-goes-out.md): each run's sites,
refusals and failed connections, and every run's over the last hour, so one that looks like an
attack is paused to ask (`trips.py`); each mail account's recipients in the last hour; and each
paid service's use today.

A run is counted by its root, so the runs it starts count with it. Its counts are in memory: the
latest `RUNS_KEPT` roots, besides those still running and those stopped at a limit
(`STOPPED_KEPT`), and the hour's. The mail and today's use are kept in the data folder's
`outgoing.json`, written a moment after a change, so a restart doesn't start them again."""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .storage import read_json, write_json
from .trips import Watch

RUNS_KEPT = 500
# The most roots stopped at a limit kept besides, so a Stop holds for the runs they start later.
STOPPED_KEPT = 1000
HOUR = 3600.0
# The most mail accounts and services counted.
COUNTED_KEPT = 500
WRITE_AFTER = 0.5


class Counts:
    """Each run's `Watch`, each mail account's recipients and each paid service's use today."""

    def __init__(
        self,
        path: Path,
        clock: Callable[[], float] = time.monotonic,
        wall: Callable[[], float] = time.time,
    ):
        self.path = path
        self.clock = clock
        self.wall = wall
        self.runs: OrderedDict[str, Watch] = OrderedDict()
        # Every run's together over the last hour, so an attack split over runs pauses too.
        self.hour = Watch(within=HOUR)
        self._data: dict[str, Any] | None = None
        self._writing: asyncio.TimerHandle | None = None

    def watch(self, root: str, running: Callable[[], set[str]] = set) -> Watch:
        """A root run's counts. Past `RUNS_KEPT`, the one used longest ago is forgotten, but
        never one whose runs are `running`, and one stopped at a limit only past
        `STOPPED_KEPT` of them."""
        w = self.runs.get(root)
        if w is None:
            w = self.runs[root] = Watch()
            self._trim(root, running)
        self.runs.move_to_end(root)
        return w

    def _trim(self, root: str, running: Callable[[], set[str]]) -> None:
        if len(self.runs) <= RUNS_KEPT:
            return
        alive = running() | {root}
        stopped = [k for k, w in self.runs.items() if w.stopped and k not in alive]
        while len(stopped) > STOPPED_KEPT:
            del self.runs[stopped.pop(0)]
        idle = [k for k, w in self.runs.items() if not w.stopped and k not in alive]
        for k in idle[: max(0, len(self.runs) - RUNS_KEPT)]:
            del self.runs[k]

    # ── Kept in outgoing.json ───────────────────────────────────────────────

    def _all(self) -> dict[str, Any]:
        if self._data is None:
            got = read_json(self.path)
            self._data = {
                "day": str(got.get("day") or ""),
                "used": got["used"] if isinstance(got.get("used"), dict) else {},
                "mail": got["mail"] if isinstance(got.get("mail"), dict) else {},
            }
        today = date.fromtimestamp(self.wall()).isoformat()
        if self._data["day"] != today:
            self._data["day"], self._data["used"] = today, {}
        return self._data

    def _save(self) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            self.flush()
            return
        if self._writing is None:
            self._writing = loop.call_later(WRITE_AFTER, self.flush)

    def flush(self) -> None:
        if self._writing is not None:
            self._writing.cancel()
            self._writing = None
        if self._data is not None:
            write_json(self.path, self._data)

    def clear(self) -> None:
        """Everything, as Delete Everything leaves it."""
        if self._writing is not None:
            self._writing.cancel()
            self._writing = None
        self._data = None
        self.runs.clear()
        self.hour = Watch(within=HOUR)
        self.path.unlink(missing_ok=True)

    # ── Mail per account per hour ────────────────────────────────────────────

    def mailed(self, account: str) -> int:
        """Recipients an account's mail from runs reached in the last hour."""
        now = self.wall()
        sent = [s for s in self._all()["mail"].get(account) or [] if _recent(s, now)]
        return sum(int(s[1]) for s in sent)

    def mail(self, account: str, recipients: int) -> None:
        kept = self._all()["mail"]
        now = self.wall()
        kept[account] = [s for s in kept.get(account) or [] if _recent(s, now)]
        kept[account].append([now, recipients])
        _bounded(kept)
        self._save()

    # ── Paid services' use today ─────────────────────────────────────────────

    def used(self, what: str) -> int:
        """Today's use: a connection's tokens (`connection:<id>`), or `searches`."""
        return int(self._all()["used"].get(what) or 0)

    def use(self, what: str, amount: int) -> None:
        if amount <= 0:
            return
        used = self._all()["used"]
        used[what] = int(used.get(what) or 0) + amount
        _bounded(used)
        self._save()

    def today(self) -> dict[str, Any]:
        """For Preferences: today's use and each account's mail in the last hour."""
        data = self._all()
        return {
            "day": data["day"],
            "used": dict(data["used"]),
            "mail": {a: self.mailed(a) for a in data["mail"]},
        }


def _recent(sent: Any, now: float) -> bool:
    return (
        isinstance(sent, list)
        and len(sent) == 2
        and isinstance(sent[0], int | float)
        and now - sent[0] < HOUR
    )


def _bounded(kept: dict[str, Any]) -> None:
    while len(kept) > COUNTED_KEPT:
        kept.pop(next(iter(kept)))


@dataclass
class Budget:
    """A paid service's use today against its limit: `full` before a request, `spend` after."""

    what: str
    counts: Counts
    limit: Callable[[], int]

    def full(self) -> bool:
        return self.counts.used(self.what) >= self.limit()

    def spend(self, amount: int) -> None:
        self.counts.use(self.what, amount)
