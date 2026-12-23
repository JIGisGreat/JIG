"""The engine's activity log, shown by the Info editor (docs/editors/info.md).

Entries are kept in memory, newest last, up to a limit, and pushed to subscribers (the
`/api/events` WebSocket) as they're added. Levels are `info`, `warning`, `error` and
`result` (a run's Group Output values). Python logging records from the `jig` logger,
and warnings and errors from any logger, are added too.

With log files (docs/architecture/logging.md#log-files), every entry is also written to them, and
`record()` writes activity records that are too detailed for Info (each node of a run) to the
files only."""

from __future__ import annotations

import contextlib
import logging
import sys
import time
import traceback
from collections import deque
from collections.abc import Callable, Collection
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from .activity import LogFiles

Level = Literal["info", "warning", "error", "result"]

MAX_ENTRIES = 2000

Listener = Callable[[dict[str, Any]], None]

# The values the run whose code is running keeps out of the log (a password, `Run.hidden`), with
# those of the runs that started it. Everything written to the log while it's set hides them: the
# lines of the operations its nodes call and the engine's own, not just the run's (B45).
HIDDEN: ContextVar[tuple[str, ...]] = ContextVar("hidden", default=())


class EngineLog:
    def __init__(self, max_entries: int = MAX_ENTRIES):
        self.entries: deque[dict[str, Any]] = deque(maxlen=max_entries)
        self.listeners: set[Listener] = set()
        self.files: LogFiles | None = None
        self._seq = 0

    def add(self, level: Level, message: str, **fields: Any) -> dict[str, Any]:
        """Add an entry. Extra fields (`workflow`, `run`, `node`, `outputs`, `by`, …) are kept
        as given, without None values. `operation=True` marks a change to the user's data, which
        the files record as an `operation`."""
        kind = "operation" if fields.pop("operation", False) else "log"
        if secrets := HIDDEN.get():
            message, fields = hide(message, secrets), hide(fields, secrets)
        entry = {
            "seq": self._seq,
            "time": time.time(),
            "level": level,
            "message": message,
            **{k: v for k, v in fields.items() if v is not None},
        }
        self._seq += 1
        self.entries.append(entry)
        if self.files:
            try:
                self.files.record({"kind": kind, **entry})
                self.files.line(_line(entry))
            except OSError:
                pass  # a full or read-only disk mustn't stop the engine
        for listener in list(self.listeners):
            listener(entry)
        return entry

    def record(self, kind: str, **fields: Any) -> None:
        """Write an activity record to the log files only (docs/architecture/logging.md)."""
        if self.files:
            if secrets := HIDDEN.get():
                fields = hide(fields, secrets)
            with contextlib.suppress(OSError):
                self.files.record({"kind": kind, "time": time.time(), **fields})

    def machine(self, message: str) -> None:
        """A line for the machine's log alone, `jig.log` and the console, never Info or the event
        socket: what only someone at the machine may read, such as the setup code
        (docs/architecture/sign-in/account.md#setup)."""
        if self.files:
            with contextlib.suppress(OSError):
                self.files.line(f"INFO    {message}")
                return
        print(f"jig: {message}", file=sys.stderr, flush=True)

    def info(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.add("info", message, **fields)

    def warning(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.add("warning", message, **fields)

    def error(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.add("error", message, **fields)

    def clear(self) -> None:
        self.entries.clear()

    def handler(self) -> logging.Handler:
        """A logging handler that adds records to this log."""
        return _Handler(self)


# The shortest secret a run hides: a shorter one would turn up by chance in the rest of the text
# and mangle it, and is too short to keep anything from anyone
# (docs/editors/layout-editor/running-and-rendering.md#running).
SHORTEST_SECRET = 4


def hide(value: Any, secrets: Collection[str]) -> Any:
    """A value with each secret in it, wherever it's found in its text, shown as `•••`."""
    from .activity import SECRET  # activity imports the executor, which imports this

    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, SECRET)
        return value
    if isinstance(value, dict):
        return {k: hide(v, secrets) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [hide(v, secrets) for v in value]
    return value


class HiddenLog(EngineLog):
    """A run's view of the log that keeps values out of it (a password control's, given as a
    workflow input, docs/editors/layout-editor/running-and-rendering.md#running): every entry and
    record it writes has them hidden, wherever they turn up."""

    def __init__(self, log: EngineLog, secrets: Collection[str]):
        self.inner = log
        self.secrets = list(secrets)

    def add(self, level: Level, message: str, **fields: Any) -> dict[str, Any]:
        return self.inner.add(level, hide(message, self.secrets), **hide(fields, self.secrets))

    def record(self, kind: str, **fields: Any) -> None:
        self.inner.record(kind, **hide(fields, self.secrets))


class _Handler(logging.Handler):
    def __init__(self, log: EngineLog):
        super().__init__(logging.INFO)
        self.log = log

    def emit(self, record: logging.LogRecord) -> None:
        # Other libraries' info records (uvicorn's access log, say) are noise here.
        if record.levelno < logging.WARNING and not record.name.startswith("jig"):
            return
        level: Level = (
            "error"
            if record.levelno >= logging.ERROR
            else "warning"
            if record.levelno >= logging.WARNING
            else "info"
        )
        detail = "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else None
        try:
            self.log.add(level, record.getMessage(), source=record.name, detail=detail)
        except Exception:  # logging must never take the engine down
            self.handleError(record)


def _line(entry: dict[str, Any]) -> str:
    """An entry as a line of the engine log."""
    parts = [f"{entry['level'].upper():7}", entry["message"]]
    if (label := entry.get("label")) and label not in entry["message"]:
        parts.append(f"· {label}")
    if by := entry.get("by"):
        who = "the user" if by.get("kind") == "user" else by.get("text", by.get("kind"))
        parts.append(f"(by {who})")
    text = " ".join(parts)
    return f"{text}\n{entry['detail'].rstrip()}" if entry.get("detail") else text
