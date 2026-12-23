"""What an agent has read from outside JIG, and where it has sent before
(docs/architecture/safeguards/untrusted-content.md).

- **What was read**, by the scope an approval's Allow for This Chat has
  (`UntrustedOps.scope_for`): a chat's kept in `untrusted.json` for as long as the chat is, since
  what was read stays in its history; a run's outside a chat in memory, for its root run, so the
  runs it starts share it; an MCP client's in memory, until it has been idle for `MCP_IDLE`. Each
  is a short description of what was read (`{"kind": "page", "url"}`, `search`, `mail`, `mails`,
  `form`, `file`, `mcp`, …), the editor's to put in words, the latest `READ_KEPT` kept for the
  question, and a count of those ever added, so an Allow for This Chat given after reading some
  asks again once more is read. A hash of each one added (`SEEN_KEPT` of them) tells a repeat
  from something new once the list has let it go.
- **The places each agent has sent to**: email addresses and web hosts, kept per agent.
- **The files JIG fetched from outside** into the files folder (Download File, Save
  Attachments), by real path, with where each came from, so reading one later counts as reading
  from outside.
- **What was written after reading**: an automation made or changed by a chat or run that had
  read from outside, with what that had read, so its runs start with it, until the user changes
  it themselves.

Nothing here can be cleared or marked trusted by a node or an operation: deleting a chat forgets
its reads, and Delete Everything all of it. The file is written a moment after a change
(`WRITE_AFTER`), once for a burst of them, and at shutdown (`flush`)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..storage import read_json, write_json

# The most kept: descriptions of what was read per scope (the latest, for the question), hashes
# of those added, places per agent, files fetched, and runs outside a chat in memory.
READ_KEPT = 200
SEEN_KEPT = 5000
PLACES_KEPT = 2000
FETCHED_KEPT = 5000
RUNS_KEPT = 500
# An MCP client's reads are forgotten once it has made no call for this long, in seconds: the
# conversation that read them is likely over (untrusted-content.md#how-long-it-counts).
MCP_IDLE = 3600.0
# How long after a change the file is written, in seconds, so a burst of reads is one write.
WRITE_AFTER = 0.5


def host_of(url: str) -> str:
    """A web address's host, lower-case, without its port; empty when it has none."""
    try:
        return (urlsplit(url.strip()).hostname or "").lower()
    except ValueError:
        return ""


def address_place(value: str) -> dict[str, str]:
    return {"kind": "address", "address": value.strip().lower()}


def host_place(value: str) -> dict[str, str]:
    return {"kind": "host", "host": value.strip().lower()}


def place_key(p: dict[str, str]) -> str:
    """A place as it's kept: `address:<address>` or `host:<host>`."""
    kind = p.get("kind", "")
    return f"{kind}:{p.get(kind, '')}"


def real(path: str | Path) -> str:
    return os.path.realpath(path)


def seen_hash(item: dict[str, str]) -> str:
    """A description of what was read, as the hash that tells a repeat of it."""
    text = json.dumps(item, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class Untrusted:
    """`untrusted.json`, read once and written soon after it changes, and the runs' and MCP
    clients' reads in memory."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.monotonic):
        self.path = path
        self.clock = clock
        self._data: dict[str, dict[str, Any]] | None = None
        self._runs: dict[str, dict[str, Any]] = {}
        self._writing: asyncio.TimerHandle | None = None

    def _all(self) -> dict[str, dict[str, Any]]:
        if self._data is None:
            got = read_json(self.path)
            self._data = {
                k: got[k] if isinstance(got.get(k), dict) else {}
                for k in ("chats", "places", "fetched", "made")
            }
        return self._data

    def _save(self) -> None:
        """Written `WRITE_AFTER` from now, on the event loop, once for a burst; at once outside
        one."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            self.flush()
            return
        if self._writing is None:
            self._writing = loop.call_later(WRITE_AFTER, self.flush)

    def flush(self) -> None:
        """Write what's waiting to be written, now."""
        if self._writing is not None:
            self._writing.cancel()
            self._writing = None
        if self._data is not None:
            write_json(self.path, self._data)

    def _entry(self, scope: str, make: bool) -> dict[str, Any] | None:
        kept = scope.startswith("chat:")
        table = self._all()["chats"] if kept else self._runs
        key = scope.removeprefix("chat:") if kept else scope
        entry = table.get(key)
        if not isinstance(entry, dict) or not isinstance(entry.get("read"), list):
            if not make:
                return None
            entry = table[key] = {"read": [], "n": 0}
            if not kept and len(table) > RUNS_KEPT:
                table.pop(next(iter(table)))
        if scope.startswith("mcp:"):
            # An idle client's reads go. Its count stays, so an Allow for This Chat given while
            # they counted can't hold for what's read next.
            now = self.clock()
            if now - float(entry.get("at") or now) > MCP_IDLE:
                entry["read"], entry["seen"] = [], []
            entry["at"] = now
        return entry

    # ── What was read ─────────────────────────────────────────────────────────

    def read(self, scope: str) -> tuple[list[dict[str, str]], int]:
        """What was read in a scope, the latest `READ_KEPT`, and how many descriptions were ever
        added to it."""
        entry = self._entry(scope, make=False)
        if entry is None:
            return [], 0
        return list(entry["read"]), int(entry.get("n") or len(entry["read"]))

    def add_read(self, scope: str, items: list[dict[str, str]]) -> bool:
        """Note what was read in a scope; whether anything was new, which a description added
        before isn't, even once the list has let it go."""
        if not items:
            return False
        entry = self._entry(scope, make=True)
        assert entry is not None
        seen = entry.get("seen")
        if not isinstance(seen, list):  # kept before hashes were: those it lists
            seen = [seen_hash(i) for i in entry["read"] if isinstance(i, dict)]
        known = set(seen)
        new: list[dict[str, str]] = []
        for i in items:
            h = seen_hash(i)
            if h not in known:
                known.add(h)
                seen.append(h)
                new.append(i)
        if not new:
            return False
        entry["read"] = (entry["read"] + new)[-READ_KEPT:]
        entry["seen"] = seen[-SEEN_KEPT:]
        entry["n"] = int(entry.get("n") or 0) + len(new)
        if scope.startswith("chat:"):
            self._save()
        return True

    def forget(self, *scopes: str) -> None:
        """Deleted chats' reads."""
        chats = self._all()["chats"]
        gone = False
        for scope in scopes:
            if scope.startswith("chat:"):
                gone = chats.pop(scope.removeprefix("chat:"), None) is not None or gone
            else:
                self._runs.pop(scope, None)
        if gone:
            self._save()

    # ── What was written after reading ────────────────────────────────────────

    def made(self, key: str) -> list[dict[str, str]]:
        """What the chat or run that last wrote a thing (`automation:<id>`) had read, for its runs
        to start with; empty for one the user wrote."""
        got = self._all()["made"].get(key)
        return [i for i in got if isinstance(i, dict)] if isinstance(got, list) else []

    def make(self, key: str, read: list[dict[str, str]]) -> None:
        """A thing written by a chat or run that had read `read` (none: the user's own now)."""
        kept = self._all()["made"]
        if not read and key not in kept:
            return
        kept.pop(key, None)
        if read:
            kept[key] = read[-READ_KEPT:]
            while len(kept) > FETCHED_KEPT:
                kept.pop(next(iter(kept)))
        self._save()

    # ── Places sent to ────────────────────────────────────────────────────────

    def new_places(self, who: str, places: list[dict[str, str]]) -> list[dict[str, str]]:
        """Those of `places` that `who` hasn't sent to, each once."""
        used = set(self._all()["places"].get(who) or [])
        out: list[dict[str, str]] = []
        for p in places:
            if place_key(p) not in used and p not in out:
                out.append(p)
        return out

    def use(self, who: str, places: list[dict[str, str]]) -> None:
        kept = self._all()["places"]
        had = [k for k in kept.get(who) or [] if isinstance(k, str)]
        added = [k for k in dict.fromkeys(place_key(p) for p in places) if k not in had]
        if added:
            kept[who] = (had + added)[-PLACES_KEPT:]
            self._save()

    # ── Files fetched from outside ────────────────────────────────────────────

    def fetched(self, path: str | Path) -> dict[str, str] | None:
        """Where a file JIG fetched came from, or None for one it didn't."""
        got = self._all()["fetched"].get(real(path))
        return got if isinstance(got, dict) else None

    def fetch(self, path: str | Path, origin: dict[str, str]) -> None:
        kept = self._all()["fetched"]
        key = real(path)
        kept.pop(key, None)
        kept[key] = origin
        while len(kept) > FETCHED_KEPT:
            kept.pop(next(iter(kept)))
        self._save()

    def clear(self) -> None:
        """Everything, as Delete Everything leaves it."""
        if self._writing is not None:
            self._writing.cancel()
            self._writing = None
        self._data = None
        self._runs.clear()


def mail_read(message: dict[str, Any]) -> dict[str, str]:
    """A message read, as `{"kind": "mail", "from", "subject"}`: its sender's address (a
    message's `from` is a list of `{name, address}`, or one) and its subject."""
    people = message.get("from")
    first = people[0] if isinstance(people, list) and people else people
    sender = first.get("address", "") if isinstance(first, dict) else str(first or "")
    return {"kind": "mail", "from": str(sender), "subject": str(message.get("subject") or "")}
