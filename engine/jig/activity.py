"""Activity records and the log files (docs/architecture/logging.md).

Everything the engine does is recorded: runs, every node that executes (inputs, outputs, time),
operations on the user's data with what caused them, and the Info log's entries. Records go to
``activity.jsonl`` (one JSON object per line) and a readable line goes to ``jig.log`` (and
standard error, for ``docker logs``), both in the ``logs`` location.

Rotation is built in, so nothing outside JIG is needed: a file that reaches the size limit is
renamed with a number and gzipped, at most ``keep`` old files are kept per log, and old files past
``days`` are removed at start-up and on every rotation. Each log has its own limits, the activity
records' longer, since they're what's looked back on; they're environment variables read when the
engine starts (docs/architecture/logging.md#log-files).
"""

from __future__ import annotations

import gzip
import json
import logging
import logging.handlers
import os
import shutil
import sys
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

from .event_values import jsonable

ACTIVITY_FILE = "activity.jsonl"
ENGINE_FILE = "jig.log"

# Longest value kept in a record, in characters of JSON (docs/architecture/logging.md#values).
VALUE_LIMIT = 2_000
SECRET = "•••"


class Limits(NamedTuple):
    """When a log file is rotated (`max_mb`), and how many old ones are kept, for how long."""

    max_mb: float
    keep: int
    days: int


# The defaults, and the variables that set them.
ENGINE_LIMITS = Limits(10, 10, 30)
ACTIVITY_LIMITS = Limits(10, 100, 365)
ENGINE_VARIABLES = ("JIG_LOG_MAX_MB", "JIG_LOG_KEEP", "JIG_LOG_DAYS")
ACTIVITY_VARIABLES = ("JIG_ACTIVITY_MAX_MB", "JIG_ACTIVITY_KEEP", "JIG_ACTIVITY_DAYS")


def summarize(value: Any, limit: int = VALUE_LIMIT) -> Any:
    """A value as recorded: as it is when it's small, otherwise cut to `limit` characters of
    text or JSON, with the full length noted."""
    value = jsonable(value)
    if isinstance(value, str):
        return value if len(value) <= limit else f"{value[:limit]}… ({len(value):,} characters)"
    text = json.dumps(value, ensure_ascii=False)
    if len(text) <= limit:
        return value
    return f"{text[:limit]}… ({len(text):,} characters of JSON)"


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    try:
        return max(1, int(env.get(name, "")))
    except ValueError:
        return default


def _limits(env: Mapping[str, str], names: tuple[str, str, str], default: Limits) -> Limits:
    mb, keep, days = names
    return Limits(
        _int(env, mb, int(default.max_mb)),
        _int(env, keep, default.keep),
        _int(env, days, default.days),
    )


class LogFiles:
    """The two rotated log files in one folder, each with its own limits."""

    def __init__(
        self,
        folder: Path,
        engine: Limits = ENGINE_LIMITS,
        activity: Limits = ACTIVITY_LIMITS,
        stderr: bool = False,
    ):
        self.folder = folder
        self.limits = {ENGINE_FILE: engine, ACTIVITY_FILE: activity}
        folder.mkdir(parents=True, exist_ok=True)
        self.activity = self._rotating(folder / ACTIVITY_FILE, activity)
        self.engine = self._rotating(folder / ENGINE_FILE, engine)
        self.stderr = logging.StreamHandler(sys.stderr) if stderr else None
        self.prune()

    @classmethod
    def from_env(cls, folder: Path, env: Mapping[str, str], stderr: bool = True) -> LogFiles:
        return cls(
            folder,
            engine=_limits(env, ENGINE_VARIABLES, ENGINE_LIMITS),
            activity=_limits(env, ACTIVITY_VARIABLES, ACTIVITY_LIMITS),
            stderr=stderr,
        )

    def _rotating(self, path: Path, limits: Limits) -> logging.Handler:
        h = logging.handlers.RotatingFileHandler(
            path,
            maxBytes=int(limits.max_mb * 2**20),
            backupCount=limits.keep,
            encoding="utf-8",
            delay=True,
        )
        h.namer = lambda name: f"{name}.gz"

        def rotator(source: str, dest: str) -> None:
            with open(source, "rb") as src, gzip.open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            os.remove(source)
            self.prune()

        h.rotator = rotator
        return h

    @staticmethod
    def _emit(handler: logging.Handler, text: str) -> None:
        handler.handle(logging.makeLogRecord({"msg": text, "levelno": logging.INFO}))

    def record(self, record: dict[str, Any]) -> None:
        """Append one activity record."""
        self._emit(self.activity, json.dumps(record, ensure_ascii=False, default=str))

    def line(self, text: str) -> None:
        """Append one line to the engine log (and standard error)."""
        stamp = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
        self._emit(self.engine, f"{stamp} {text}")
        if self.stderr:
            self._emit(self.stderr, f"jig: {text}")

    def prune(self) -> None:
        """Remove each log's rotated files older than its `days`."""
        for name, limits in self.limits.items():
            cutoff = time.time() - limits.days * 86_400
            for f in self.folder.glob(f"{name}.*.gz"):
                try:
                    if f.stat().st_mtime < cutoff:
                        f.unlink()
                except OSError:
                    pass

    def files(self) -> list[Path]:
        return sorted(p for p in self.folder.iterdir() if p.is_file())

    def size(self) -> int:
        return sum(p.stat().st_size for p in self.files())

    def clear(self) -> None:
        """Remove the rotated files and empty the current ones."""
        for h in (self.activity, self.engine):
            h.close()  # reopened on the next write (delay=True)
        for p in self.files():
            if p.name in (ACTIVITY_FILE, ENGINE_FILE):
                p.write_text("")
            elif p.name.startswith((ACTIVITY_FILE, ENGINE_FILE)):
                p.unlink(missing_ok=True)

    def read(self, limit: int = 500) -> list[dict[str, Any]]:
        """The newest records in the current activity file, newest last."""
        path = self.folder / ACTIVITY_FILE
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        out = []
        for text in lines[-limit:]:
            try:
                out.append(json.loads(text))
            except json.JSONDecodeError:
                continue
        return out

    def close(self) -> None:
        for h in (self.activity, self.engine):
            h.close()
