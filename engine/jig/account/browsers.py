"""The browsers that have signed in before (docs/architecture/safeguards/automated-attacks.md#new-
browsers): each is given 32 random bytes in a cookie of its own as it signs in, which outlasts
its sessions, kept here as their SHA-256 hash in `browsers.json` beside `sessions.json`. A
sign-in from a browser without one known is a new browser's, which the security log and the
tray tell of."""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..storage import read_json, write_json

# A browser's cookie, by port, as a session's is (`gate.cookie_name`).
COOKIE_PREFIX = "jig_browser_"
# The browsers kept, those signed in from longest ago forgotten past it.
MOST = 200


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def cookie_name(scope: Any) -> str:
    server = scope.get("server") or ("", 0)
    return f"{COOKIE_PREFIX}{server[1] or 0}"


def browser_name(agent: str) -> str:
    """A user agent in a few words, "Firefox on Linux", for the security log and as Preferences ›
    Account lists the browsers (the sessions' `name`)."""
    browser = next(
        (
            name
            for pattern, name in (
                (r"Edg/", "Edge"),
                (r"OPR/", "Opera"),
                (r"Firefox/", "Firefox"),
                (r"Chrome/", "Chrome"),
                (r"Safari/", "Safari"),
            )
            if re.search(pattern, agent)
        ),
        None,
    )
    system = next(
        (
            name
            for pattern, name in (
                (r"Android", "Android"),
                (r"iPhone|iPad", "iOS"),
                (r"Windows", "Windows"),
                (r"Mac OS X|Macintosh", "macOS"),
                (r"CrOS", "ChromeOS"),
                (r"Linux", "Linux"),
            )
            if re.search(pattern, agent)
        ),
        None,
    )
    if browser and system:
        return f"{browser} on {system}"
    return browser or system or agent.strip()[:100] or "An unknown browser"


class Browsers:
    """The browsers known, by their cookie's hash, with when each last signed in."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time):
        self.path = path
        self.clock = clock
        self._lock = threading.Lock()

    def _read(self) -> dict[str, float]:
        known = read_json(self.path).get("browsers")
        if not isinstance(known, dict):
            return {}
        return {str(k): float(v) for k, v in known.items() if isinstance(v, (int, float))}

    def signed_in(self, cookie: str) -> tuple[str, bool]:
        """A browser signing in with `cookie` (empty for none): the cookie it keeps, and whether
        it's new. A known one keeps its own."""
        with self._lock:
            known = self._read()
            now = self.clock()
            if cookie and _hash(cookie) in known:
                known[_hash(cookie)] = now
                new = False
            else:
                cookie = secrets.token_urlsafe(32)
                known[_hash(cookie)] = now
                new = True
            kept = dict(sorted(known.items(), key=lambda kv: kv[1])[-MOST:])
            write_json(self.path, {"version": 1, "browsers": kept}, mode=0o600)
            return cookie, new
