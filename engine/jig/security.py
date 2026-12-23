"""The security log (docs/architecture/safeguards/automated-attacks.md#the-security-log): sign-ins
and bursts of wrong tries, new browsers, API tokens made and revoked, signers trusted, the
secrets unlocked, and the limits on what goes out met and changed. Each is a line of `jig.log`
for whoever's at the machine and an entry of its own file, `security.jsonl` in the logs folder,
which Info's Security source reads back across restarts. It is kept out of JIG's log, which
tokens and agents read (`/api/log`, the activity records, the event socket's hello): only a
signed-in browser's event socket is sent them as they happen (`listeners`).

Only the engine writes it, from the account's endpoints, `trust_signer` and `trust_mcp_server`,
and as a run meets a limit on what goes out (`operations/outgoing.py`): no node or operation adds
to it, changes it or clears it, and Info's Clear Log leaves it. A flood can't push out what
matters: the bursts (wrong tries, blocks, wrong tokens, limits met) are kept apart,
`BURST_KEPT` of them, and a file past `MOST_BYTES` is rewritten, while running too, to what's
kept, through a temporary file that replaces it. An address's wrong tokens are noted
`TOKENS_NOTED` times an hour, then counted into one entry an hour."""

from __future__ import annotations

import contextlib
import json
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from .log import EngineLog

FILE = "security.jsonl"
# The entries kept in memory and served, the newest last: what matters, and the bursts apart.
KEPT = 1000
BURST_KEPT = 300
# Past this, the file is rewritten to what's kept.
MOST_BYTES = 2 * 2**20
# An address's wrong-token refusals told of each hour before they're only counted.
TOKENS_NOTED = 3
HOUR = 3600.0
# The most addresses whose wrong tokens are being counted.
MOST_ADDRESSES = 10_000

Kind = Literal[
    "signed_in",
    "wrong_tries",
    "blocked",
    "many_wrong_tries",
    "wrong_tokens",
    "new_browser",
    "token_made",
    "token_revoked",
    "signer_trusted",
    "mcp_trusted",
    "mcp_untrusted",
    "secrets_unlocked",
    "password_changed",
    "session_ended",
    "plain_http",
    "limit_met",
    "limit_answered",
    "limits_changed",
]


BURSTS = frozenset(
    {"wrong_tries", "blocked", "many_wrong_tries", "wrong_tokens", "limit_met", "limit_answered"}
)


class SecurityLog:
    def __init__(self, log: EngineLog, folder: Path | None, clock: Callable[[], float] = time.time):
        self.log = log
        self.clock = clock
        self.path = folder / FILE if folder is not None else None
        self.important: deque[dict[str, Any]] = deque(maxlen=KEPT)
        self.bursts: deque[dict[str, Any]] = deque(maxlen=BURST_KEPT)
        # Told each entry as it's made, from any thread: a signed-in browser's event socket.
        self.listeners: set[Callable[[dict[str, Any]], None]] = set()
        # Each address's wrong tokens this hour: (when it began, told of, counted since).
        self._tokens: dict[str, tuple[float, int, int]] = {}
        self._bytes = 0
        self._lock = threading.Lock()
        self._read()

    def _read(self) -> None:
        if self.path is None:
            return
        try:
            with open(self.path, "rb") as f:
                size = f.seek(0, 2)
                start = max(0, size - 2 * MOST_BYTES)  # never the whole of a huge file
                f.seek(start)
                data = f.read()
        except OSError:
            return
        lines = data.decode("utf-8", errors="replace").splitlines()
        if start:
            lines = lines[1:]  # the first is cut
        for text in lines:
            with contextlib.suppress(ValueError):
                entry = json.loads(text)
                if isinstance(entry, dict) and isinstance(entry.get("message"), str):
                    self._keep(entry)
        self._bytes = size
        if size > MOST_BYTES:
            self._rewrite()

    def _keep(self, entry: dict[str, Any]) -> None:
        (self.bursts if entry.get("security") in BURSTS else self.important).append(entry)

    def _rewrite(self) -> None:
        """The file made what's kept, through a temporary file that replaces it."""
        if self.path is None:
            return
        kept = "".join(json.dumps(e, ensure_ascii=False, default=str) + "\n" for e in self._all())
        with contextlib.suppress(OSError):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(self.path.name + ".tmp")
            temporary.write_text(kept, encoding="utf-8")
            temporary.replace(self.path)
            self._bytes = len(kept.encode("utf-8"))

    def _all(self) -> list[dict[str, Any]]:
        return sorted([*self.important, *self.bursts], key=lambda e: e["time"])

    def note(
        self,
        kind: Kind,
        message: str,
        level: Literal["info", "warning"] = "info",
        **fields: Any,
    ) -> dict[str, Any]:
        """Write it to the machine's log and the security log's file; the entry kept."""
        entry = {
            "time": self.clock(),
            "level": level,
            "message": message,
            "source": "jig",
            "security": kind,
            **{k: v for k, v in fields.items() if v is not None},
        }
        if self.log.files:
            with contextlib.suppress(OSError):
                self.log.files.line(f"{level.upper():7} {message}")
        with self._lock:
            self._keep(entry)
            if self.path is not None:
                text = json.dumps(entry, ensure_ascii=False, default=str) + "\n"
                with contextlib.suppress(OSError):
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(text)
                    self._bytes += len(text.encode("utf-8"))
                if self._bytes > MOST_BYTES:
                    self._rewrite()
        for listener in list(self.listeners):
            with contextlib.suppress(Exception):
                listener(entry)
        return entry

    def read(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._all()

    # What the gate tells of (`account/gate.py`).

    def wrong_tokens(self, where: str) -> None:
        """An address refused for wrong API tokens: the first `TOKENS_NOTED` an hour noted, the
        rest counted into one entry when its hour has passed."""
        now = self.clock()
        with self._lock:
            began, noted, counted = self._tokens.get(where, (now, 0, 0))
            summary = 0
            if now - began >= HOUR:
                began, noted, summary, counted = now, 0, counted, 0
            speak = noted < TOKENS_NOTED
            if speak:
                noted += 1
            else:
                counted += 1
            if len(self._tokens) >= MOST_ADDRESSES and where not in self._tokens:
                self._tokens = {a: v for a, v in self._tokens.items() if now - v[0] < HOUR}
                while len(self._tokens) >= MOST_ADDRESSES:
                    del self._tokens[next(iter(self._tokens))]
            self._tokens[where] = (began, noted, counted)
        if summary:
            self.note(
                "wrong_tokens",
                f"{summary} more times {where}'s wrong API tokens were refused in the last hour",
                "warning",
                address=where,
            )
        if speak:
            self.note(
                "wrong_tokens",
                f"Too many wrong API tokens from {where}: its tokens are refused for ten minutes",
                "warning",
                address=where,
            )

    def tokens_flood(self, count: int) -> None:
        self.note(
            "wrong_tokens", f"{count} wrong API tokens from every address within an hour", "warning"
        )

    def plain_http(self, where: str) -> None:
        self.note(
            "plain_http",
            f"Reached over plain HTTP from {where}: the password, the codes and everything JIG "
            "shows cross the network unencrypted. Put a reverse proxy with HTTPS in front",
            "warning",
            address=where,
        )
