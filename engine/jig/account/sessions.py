"""Sessions: the browsers signed in, each with 32 random bytes in its cookie and 32 more its page
keeps (the page's key, sent as a header), kept here as their SHA-256 hashes in `sessions.json`
beside `account.json`, so they last across restarts (docs/architecture/sign-in/signing-in.md#
sessions)."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from ..storage import read_json, write_json

VERSION = 1
# A session not used for this long ends.
UNUSED_FOR = 30 * 24 * 3600.0
# When it was last used is saved at most this often, not at every request.
SAVE_USE_EVERY = 10 * 60.0
MAX_BROWSER = 300


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def forget_all(file: Path) -> None:
    """End every session in `file`, for `jig reset-password`, which may run with the engine
    stopped."""
    if file.exists():
        write_json(file, {"version": VERSION, "sessions": []}, mode=0o600)


@dataclass
class Session:
    id: str
    hash: str
    made: float
    used: float
    browser: str
    address: str
    # The hash of the page's key: none for a session from before there was one, which the cookie
    # alone never makes whole, so its browser signs in again.
    key: str = ""


class Watchers:
    """Who to tell when a session or a token ends: the code serving its WebSockets, which close."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_id: dict[str, set[Callable[[], None]]] = {}

    def add(self, id: str, end: Callable[[], None]) -> Callable[[], None]:
        """Call `end` when `id` ends; gives the function that stops watching."""
        with self._lock:
            self._by_id.setdefault(id, set()).add(end)

        def stop() -> None:
            with self._lock:
                watchers = self._by_id.get(id)
                if watchers is not None:
                    watchers.discard(end)
                    if not watchers:
                        del self._by_id[id]

        return stop

    def ended(self, ids: list[str]) -> None:
        for id in ids:
            with self._lock:
                ends = list(self._by_id.get(id, ()))
            for end in ends:
                end()


class Sessions:
    """`sessions.json`, read once at start and written on each change. `watch` tells the code
    serving a session's WebSockets when it ends, so they close."""

    def __init__(self, file: Path, clock: Callable[[], float] = time.time):
        self.file = file
        self.clock = clock
        self._lock = threading.RLock()
        self._by_hash: dict[str, Session] = {}
        self._saved_use: dict[str, float] = {}
        self._watchers = Watchers()
        for item in read_json(file).get("sessions") or []:
            with contextlib.suppress(TypeError, KeyError):
                session = Session(**item)
                self._by_hash[session.hash] = session
                self._saved_use[session.id] = session.used
        if self._expire():
            self._save()

    def _save(self) -> None:
        sessions = [asdict(s) for s in self._by_hash.values()]
        write_json(self.file, {"version": VERSION, "sessions": sessions}, mode=0o600)
        with contextlib.suppress(OSError):
            os.chmod(self.file, 0o600)
        self._saved_use = {s.id: s.used for s in self._by_hash.values()}

    def _expire(self) -> list[str]:
        since = self.clock() - UNUSED_FOR
        gone = [h for h, s in self._by_hash.items() if s.used < since]
        return [self._by_hash.pop(h).id for h in gone]

    def start(self, browser: str, address: str) -> tuple[str, str, Session]:
        """A new session: the token for the cookie and the page's key, neither kept, and the
        session."""
        token = secrets.token_urlsafe(32)
        key = secrets.token_urlsafe(32)
        now = self.clock()
        session = Session(
            id=secrets.token_hex(8),
            hash=_hash(token),
            made=now,
            used=now,
            browser=browser[:MAX_BROWSER],
            address=address,
            key=_hash(key),
        )
        with self._lock:
            self._by_hash[session.hash] = session
            self._save()
        return token, key, session

    @staticmethod
    def paired(session: Session, key: str) -> bool:
        """Whether `key` is the session's page's: the cookie and it together are the session, as
        another program on this machine's host name gets the cookie but never the key."""
        return bool(session.key and key) and hmac.compare_digest(session.key, _hash(key))

    def find(self, token: str) -> Session | None:
        """The session a cookie's token belongs to, noting it was used; None once it has ended."""
        if not token:
            return None
        with self._lock:
            session = self._by_hash.get(_hash(token))
            if session is None:
                return None
            now = self.clock()
            if session.used < now - UNUSED_FOR:
                self.end(session.id)
                return None
            session.used = now
            if now - self._saved_use.get(session.id, 0.0) > SAVE_USE_EVERY:
                self._save()
            return session

    def list(self) -> list[dict]:
        """The sessions as Preferences › Account lists them, the latest used first: never the
        hash."""
        with self._lock:
            shown = sorted(self._by_hash.values(), key=lambda s: s.used, reverse=True)
            return [
                {
                    "id": s.id,
                    "made": s.made,
                    "used": s.used,
                    "browser": s.browser,
                    "address": s.address,
                }
                for s in shown
            ]

    def end(self, id: str) -> bool:
        with self._lock:
            found = [h for h, s in self._by_hash.items() if s.id == id]
            for h in found:
                del self._by_hash[h]
            if found:
                self._save()
        self._watchers.ended([id] if found else [])
        return bool(found)

    def end_all(self, keep: str | None = None) -> None:
        """Every session but `keep`'s: Sign Out Everywhere, or the account changed on disk."""
        with self._lock:
            ended = [s.id for s in self._by_hash.values() if s.id != keep]
            self._by_hash = {h: s for h, s in self._by_hash.items() if s.id == keep}
            if ended:
                self._save()
        self._watchers.ended(ended)

    def watch(self, id: str, end: Callable[[], None]) -> Callable[[], None]:
        """Call `end` when the session ends; gives the function that stops watching."""
        return self._watchers.add(id, end)
