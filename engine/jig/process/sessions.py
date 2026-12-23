"""What the Terminal's sessions share (docs/editors/terminal.md#sessions), whatever runs in them:
a name, the recent output kept for the next area that connects, the areas watching, and whether
it has ended. A shell on a pseudo-terminal (`terminals.py`) is one kind; a process run in a
container through Docker's API (`containers/console.py`) is another. Areas reach either over
`/api/terminals/<id>` alike."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Any

# Recent output a session keeps, replayed when an area connects.
BACKLOG = 512 * 1024
# Input waiting for a busy session; more is dropped.
MAX_PENDING_INPUT = 1024 * 1024

# What a session sends those watching it: its output, or an event as JSON.
Outgoing = bytes | dict[str, Any]


class Session:
    """One session. Output goes to every connected area and into a backlog for the next one;
    input and size come from whichever area the user types in. A kind gives `write`, `resize`
    and `close`, and calls `_output` with what it reads and `_finish` when it ends."""

    kind = "terminal"

    def __init__(self, id: str, name: str, on_change: Callable[[], None]):
        self.id = id
        self.name = name
        self.created = datetime.now().astimezone().isoformat(timespec="seconds")
        self.exit_code: int | None = None
        # Whether it has ended: a shell with its exit code, a container's process with one if
        # Docker could still say it.
        self.ended = False
        self.backlog = bytearray()
        self.subscribers: set[asyncio.Queue[Outgoing]] = set()
        self._on_change = on_change
        # What closing it left to say after "Closed <name>": how a container's process that
        # still ran was ended, or that it may still be running.
        self.note = ""

    @property
    def running(self) -> bool:
        return not self.ended

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "running": self.running,
            "exit_code": self.exit_code,
            "created": self.created,
        }

    def _send(self, message: Outgoing) -> None:
        for q in list(self.subscribers):
            q.put_nowait(message)

    def subscribe(self) -> tuple[asyncio.Queue[Outgoing], bytes]:
        """A queue of what happens from now on, and the backlog before it. Called on the loop, so
        nothing falls between the two."""
        q: asyncio.Queue[Outgoing] = asyncio.Queue()
        self.subscribers.add(q)
        return q, bytes(self.backlog)

    def _output(self, data: bytes) -> None:
        self.backlog += data
        if len(self.backlog) > BACKLOG:
            del self.backlog[: len(self.backlog) - BACKLOG]
        self._send(data)

    def _finish(self, code: int | None) -> None:
        """It ended: say so to those watching and to the list."""
        if self.ended:
            return
        self.ended = True
        self.exit_code = code
        self._send({"type": "exit", "code": code})
        self._on_change()

    def clear(self) -> None:
        self.backlog.clear()
        self._send({"type": "clear"})

    def write(self, data: bytes) -> None:
        raise NotImplementedError

    def resize(self, cols: int, rows: int) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        raise NotImplementedError


def size(cols: Any, rows: Any) -> tuple[int, int]:
    """A size an area asks for, kept to what a terminal can be."""
    return max(2, min(int(cols), 1000)), max(1, min(int(rows), 1000))
