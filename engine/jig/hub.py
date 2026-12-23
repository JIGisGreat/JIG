"""The live events' hub: what `/api/events` pushes to the editor."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

# How often, at most, the queue is pushed to the editor while runs report progress.
QUEUE_PUSH_INTERVAL = 0.1


class Hub:
    """Pushes log entries, queue changes and data changes
    (docs/architecture/operations/how-it-works.md#keeping-views-current) to every `/api/events`
    client. Entries can be added from worker threads (sync endpoints), so delivery goes through the
    event loop."""

    def __init__(self, queue: Callable[[], list[dict[str, Any]]]):
        self.queue = queue
        self.clients: set[asyncio.Queue] = set()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.queue_pending = False

    def subscribe(self) -> asyncio.Queue:
        self.loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue()
        self.clients.add(q)
        return q

    def _soon(self, fn: Callable[[], object]) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        try:
            here = asyncio.get_running_loop()
        except RuntimeError:
            here = None
        if here is self.loop:
            fn()
        else:
            self.loop.call_soon_threadsafe(fn)

    def publish(self, message: dict[str, Any]) -> None:
        if self.clients:
            self._soon(lambda: [q.put_nowait(message) for q in list(self.clients)])

    def queue_changed(self) -> None:
        if not self.clients or self.queue_pending:
            return
        self.queue_pending = True

        def later() -> None:
            assert self.loop is not None
            self.loop.call_later(QUEUE_PUSH_INTERVAL, self._push_queue)

        self._soon(later)

    def _push_queue(self) -> None:
        self.queue_pending = False
        self.publish({"type": "queue", "runs": self.queue()})
