"""API tokens, for scripts and tests: sent as `Authorization: Bearer jig_…`, kept as their SHA-256
hash in `account.json`'s `tokens` with a name and when each was made and last used
(docs/architecture/sign-in/sessions.md#api-tokens). A token reaches what a session does but the
account."""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
import unicodedata
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from .account import Account, AccountError
from .sessions import SAVE_USE_EVERY, Watchers

PREFIX = "jig_"
MAX_NAME = 64


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class Token:
    id: str
    name: str
    hash: str
    made: float
    used: float | None = None

    def shown(self) -> dict[str, Any]:
        """What the list shows: never the hash."""
        return {"id": self.id, "name": self.name, "made": self.made, "used": self.used}


def check_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise AccountError("Name the token: what will use it")
    if len(name) > MAX_NAME:
        raise AccountError("A token's name is at most {most} characters", most=MAX_NAME)
    if any(unicodedata.category(c).startswith("C") for c in name):
        raise AccountError("A token's name can't have control characters")
    return name


class Tokens:
    """The account's tokens, found by hash. When each was last used is noted at once and saved at
    most every ten minutes, as a session's is. `watch` tells a token's WebSockets it was revoked."""

    def __init__(self, account: Account, clock: Callable[[], float] = time.time):
        self.account = account
        self.clock = clock
        self._lock = threading.RLock()
        self._source: dict | None = None
        self._by_hash: dict[str, Token] = {}
        # Last used, by id: noted at each use, saved now and then.
        self._used: dict[str, float] = {}
        self._saved_use: dict[str, float] = {}
        self._watchers = Watchers()

    def _all(self) -> dict[str, Token]:
        """By hash, read again when the account changed."""
        data = self.account.data()
        if data is not self._source:
            self._source = data
            self._by_hash = {}
            for item in (data or {}).get("tokens") or []:
                try:
                    token = Token(**item)
                except TypeError:
                    continue
                self._by_hash[token.hash] = token
                if token.used is not None:
                    self._used[token.id] = max(self._used.get(token.id, 0.0), token.used)
                    self._saved_use.setdefault(token.id, token.used)
        return self._by_hash

    def _save(self, tokens: list[Token]) -> None:
        for t in tokens:
            t.used = self._used.get(t.id, t.used)
        self.account.change(lambda data: {**data, "tokens": [asdict(t) for t in tokens]})
        self._saved_use = {t.id: t.used or 0.0 for t in tokens}

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            tokens = sorted(self._all().values(), key=lambda t: t.made)
            return [{**t.shown(), "used": self._used.get(t.id, t.used)} for t in tokens]

    def check(self, name: str) -> str:
        """A new token's name, made tidy: `AccountError` if it isn't one, or is taken."""
        name = check_name(name)
        with self._lock:
            if any(t.name.casefold() == name.casefold() for t in self._all().values()):
                raise AccountError("There's a token named “{name}” already", name=name)
        return name

    def make(self, name: str) -> tuple[str, dict[str, Any]]:
        """A new token: the token itself, shown once and not kept, and what the list shows."""
        with self._lock:
            name = self.check(name)
            tokens = list(self._all().values())
            secret = PREFIX + secrets.token_urlsafe(32)
            token = Token(secrets.token_hex(8), name, _hash(secret), self.clock())
            self._save([*tokens, token])
            return secret, token.shown()

    def find(self, secret: str) -> Token | None:
        """The token sent, noting it was used; None if it isn't one, or was revoked."""
        if not secret.startswith(PREFIX):
            return None
        with self._lock:
            token = self._all().get(_hash(secret))
            if token is None:
                return None
            now = self._used[token.id] = self.clock()
            if now - self._saved_use.get(token.id, 0.0) > SAVE_USE_EVERY:
                self._save(list(self._by_hash.values()))
            return token

    def revoke(self, id: str) -> bool:
        with self._lock:
            tokens = list(self._all().values())
            kept = [t for t in tokens if t.id != id]
            if len(kept) == len(tokens):
                return False
            self._save(kept)
            self._used.pop(id, None)
        self._watchers.ended([id])
        return True

    def revoke_all(self) -> int:
        """Every token revoked, as Sign Out Everywhere and a new password can ask: how many."""
        with self._lock:
            ids = [t.id for t in self._all().values()]
            if not ids:
                return 0
            self._save([])
            for id in ids:
                self._used.pop(id, None)
        self._watchers.ended(ids)
        return len(ids)

    def watch(self, id: str, end: Callable[[], None]) -> Callable[[], None]:
        """Call `end` when the token is revoked; gives the function that stops watching."""
        return self._watchers.add(id, end)
