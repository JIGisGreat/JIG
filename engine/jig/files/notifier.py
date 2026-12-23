"""The threads that hear changes for `Watching` (docs/architecture/file-watching.md): each a
`watchfiles` notifier over some folders, the same depth for each, made again when they change, the
new one before the old one stops, so nothing happening meanwhile is missed."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from watchfiles._rust_notify import RustNotify

if TYPE_CHECKING:
    from .watching import Watching

# Changes are grouped until none comes for STEP_MS, or for DEBOUNCE_MS at most, so a file written
# in many pieces is one change. A polled place is looked at every POLL_MS.
DEBOUNCE_MS = 800
STEP_MS = 50
POLL_MS = 1000
# How long a notifier waits with nothing heard before looking whether its places changed.
WAIT_MS = 200
# How long a notifier being replaced is given to hand over what it heard but hasn't yet read
# (and a poller, POLL_MS more, to look once more).
DRAIN_MS = 100

# watchfiles' kinds, as triggers name them.
KINDS = {1: "created", 2: "changed", 3: "deleted"}


@dataclass(frozen=True)
class Heard:
    """A change heard at `path`; `told` when JIG made it and announced it itself (`made`), and
    `by` the automations whose runs made it (docs/architecture/file-watching.md#the-trigger):
    neither for a change from outside JIG, and only `by` for what a program JIG ran wrote."""

    change: str
    path: Path
    by: frozenset[str] = frozenset()
    told: bool = False


class Notifier(threading.Thread):
    """Watches some folders, the same depth for each, until stopped; made again when they change."""

    def __init__(self, recursive: bool, owner: Watching):
        super().__init__(name=f"watching-{'deep' if recursive else 'flat'}", daemon=True)
        self.recursive = recursive
        self.owner = owner
        self.wanted: list[str] = []
        # What it's watching now, once its notifier is made, and whether it couldn't be.
        self.opened: list[str] = []
        self.failed = False
        self.polled = False
        self.dirty = False
        self.stopping = False
        self.cond = threading.Condition()

    def want(self, paths: list[str]) -> None:
        with self.cond:
            if paths != self.wanted:
                self.wanted, self.dirty = paths, True
                self.cond.notify()

    def stop(self) -> None:
        with self.cond:
            self.stopping = True
            self.cond.notify()

    def renew(self) -> None:
        with self.cond:
            self.dirty = True
            self.cond.notify()

    def is_set(self) -> bool:
        """`watch`'s stop event: stopping only, as watchfiles drops what it has gathered when
        it's set. The places changing is looked at between batches (WAIT_MS)."""
        return self.stopping

    def run(self) -> None:
        notify: RustNotify | None = None
        while True:
            with self.cond:
                while not (self.stopping or self.dirty or notify is not None):
                    self.cond.wait()
                if self.stopping:
                    break
                paths, rebuild, self.dirty = self.wanted, self.dirty, False
            if rebuild:
                polled = self.polled
                fresh, there = self._open(paths)
                self.opened = there if fresh is not None else []
                if notify is not None:
                    self._drain(notify, polled)
                notify = fresh
                # A place that came or went while it was being made is seen to now.
                self.owner.check()
                continue
            assert notify is not None
            try:
                self._heard(notify.watch(DEBOUNCE_MS, STEP_MS, WAIT_MS, self))
            except (OSError, RuntimeError) as e:  # the watches ran out as folders were made
                notify.close()
                notify = None
                self.opened = []
                self.owner.poll(str(e))
                with self.cond:
                    self.dirty = True
        if notify is not None:
            notify.close()

    def _open(self, paths: list[str]) -> tuple[RustNotify | None, list[str]]:
        """A notifier for those of `paths` there, and which they are."""
        self.failed = False
        there = [p for p in paths if os.path.exists(p)]
        if not there:
            return None, []
        try:
            polling = self.polled = self.owner.polling
            return RustNotify(there, False, polling, POLL_MS, self.recursive, True), there
        except (OSError, RuntimeError) as e:
            if self.owner.polling:
                self.owner.said(f"Couldn't watch files for changes: {e}")
                self.failed = True
                return None, []
            self.owner.poll(str(e))
            return self._open(paths)

    def _drain(self, notify: RustNotify, polled: bool) -> None:
        """What a notifier being replaced heard but hasn't handed over. A new poller takes its
        places as it finds them, so the old one looks once more after it, until it finds nothing."""
        wait = POLL_MS + DRAIN_MS if polled else DRAIN_MS
        for _ in range(3):
            got = notify.watch(DEBOUNCE_MS, STEP_MS, wait, None)
            self._heard(got)
            if not (isinstance(got, set) and got):
                break
        notify.close()

    def _heard(self, got: object) -> None:
        if isinstance(got, set) and got:
            self.owner.deliver([Heard(KINDS.get(k, "changed"), Path(p)) for k, p in got])
