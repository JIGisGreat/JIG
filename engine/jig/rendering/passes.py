"""One-time passes for the print page
(docs/editors/layout-editor/running-and-rendering.md#rendering): what lets the browser a render
opens read what it draws. Each is 32 random bytes, kept here only as its SHA-256 hash, in memory,
with the job it was made for; it lets in only requests that read (the gate, `account/gate.py`), and
ends when its render does, or after `LASTS` seconds at most. The browser holds it as the session
cookie of a private window of its own, so it goes nowhere else."""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

# The most a pass lasts, however long its render takes.
LASTS = 600.0


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class Pass:
    job: dict[str, Any]
    until: float
    hash: str = field(default="", repr=False)


class Passes:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self._lock = threading.Lock()
        self._by_hash: dict[str, Pass] = {}

    def make(self, job: dict[str, Any], lasts: float = LASTS) -> str:
        """A new pass for `job`; its token, which isn't kept."""
        token = secrets.token_urlsafe(32)
        hashed = _hash(token)
        with self._lock:
            self._by_hash[hashed] = Pass(job, self.clock() + lasts, hashed)
        return token

    def find(self, token: str) -> Pass | None:
        if not token:
            return None
        hashed = _hash(token)
        with self._lock:
            now = self.clock()
            for h in [h for h, p in self._by_hash.items() if p.until <= now]:
                del self._by_hash[h]
            return self._by_hash.get(hashed)

    def end(self, token: str) -> None:
        with self._lock:
            self._by_hash.pop(_hash(token), None)


def print_address(environ: Mapping[str, str]) -> tuple[str, int]:
    """Where the print page is opened, and the engine's port, whose session cookie lets it in:
    the dev server while developing (`JIG_DEV_EDITOR`, which passes `/api` on), else the engine
    itself, on the address it listens on, this machine's own when that's every address."""
    port = int(environ.get("JIG_PORT") or 8730)
    dev = (environ.get("JIG_DEV_EDITOR") or "").rstrip("/")
    if dev:
        return dev, port
    host = (environ.get("JIG_HOST") or "127.0.0.1").strip()
    if host in ("", "0.0.0.0", "::"):
        host = "127.0.0.1"
    return f"http://{f'[{host}]' if ':' in host else host}:{port}", port
