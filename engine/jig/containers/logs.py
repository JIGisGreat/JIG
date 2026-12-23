"""A container's output (docs/editors/containers/logs-and-console.md#logs): `GET
/containers/{id}/logs` read as Docker streams it, multiplexed into stdout and stderr by 8-byte frame
headers, or raw (all stdout) for a container with a TTY, and cut into lines, each with Docker's
timestamp. Read whole for Read Container Logs, or followed for the Info editor; at most about
`MAX_BYTES` kept either way. The lines keep the colours programs write (ANSI escapes), for the Info
editor to draw; `plain` drops them, and every other escape, for Read Container Logs, so an agent
reads text. None of it is written to JIG's own log."""

from __future__ import annotations

import calendar
import re
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from ..messages import Message, msg
from .client import Api, checked
from .errors import Refused

STDOUT, STDERR = "stdout", "stderr"
# About how much output is kept: what Read Container Logs gives and what Info shows.
MAX_BYTES = 512 * 1024
# A line longer than this is cut: Docker's own log driver splits lines at 16 KB.
MAX_LINE = 16 * 1024
# The most lines asked for at once.
MAX_TAIL = 10_000

LOGS_FAILED = msg("Container {name}'s output couldn't be read: {why}")
NOT_A_TIME = msg(
    "“{since}” isn't a time: give one such as 2026-11-27T10:00:00Z, or 30s, 10m, 2h or 1d ago"
)

# A line, as JIG gives it: its stream, its time (UTC, to the nanosecond, always as wide, so
# times compare as text; empty when Docker gave none) and its text.
Line = tuple[str, str, str]

_STAMP = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)$")
# An escape sequence or a control character but tab, as the editor's `utils/ansi.ts` reads
# them: CSI (colours, cursor moves), OSC ended by BEL or ST (or the line), DCS, SOS, PM and APC
# ended by ST, any other ESC sequence, C1's CSI, and the rest.
_ESCAPES = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"
    r"|\x1b[PX^_][^\x1b]*(?:\x1b\\)?"
    r"|\x1b[ -/]*[0-~]"
    r"|\x9b[0-?]*[ -/]*[@-~]"
    r"|[\x00-\x08\x0a-\x1f\x7f]"
)
_AGO = re.compile(r"^(\d+)\s*([smhd])$")
_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def stamp(text: str) -> str:
    """Docker's RFC 3339 time as JIG gives it, `2026-11-27T10:00:01.123456789Z`; empty for
    one that isn't."""
    m = _STAMP.match(text)
    if not m:
        return ""
    whole, fraction, zone = m[1], (m[2] or "")[:9].ljust(9, "0"), m[3]
    if zone != "Z":
        at = datetime.fromisoformat(whole + zone).astimezone(UTC)
        whole = at.strftime("%Y-%m-%dT%H:%M:%S")
    return f"{whole}.{fraction}Z"


def plain(text: str) -> str:
    """A line's text without its escape sequences and control characters (but tab)."""
    return _ESCAPES.sub("", text)


def unix(at: str) -> str:
    """A time as JIG gives it, as Docker's `since` takes it: seconds and nanoseconds."""
    seconds = calendar.timegm(datetime.strptime(at[:19], "%Y-%m-%dT%H:%M:%S").timetuple())
    return f"{seconds}.{at[20:29]}"


def since_of(since: str, now: datetime | None = None) -> str:
    """What Read Container Logs takes as `since` (a time, or 30s, 10m, 2h, 1d ago) as Docker's
    `since`; empty for none."""
    since = since.strip()
    if not since:
        return ""
    if m := _AGO.match(since):
        at = (now or datetime.now(UTC)) - timedelta(seconds=int(m[1]) * _UNITS[m[2]])
        return f"{calendar.timegm(at.timetuple())}.000000000"
    try:
        at = datetime.fromisoformat(since)
    except ValueError:
        raise Refused(Message(NOT_A_TIME, since=since)) from None
    at = at.replace(tzinfo=at.tzinfo or UTC).astimezone(UTC)
    return f"{calendar.timegm(at.timetuple())}.{at.microsecond * 1000:09d}"


class Frames:
    """Docker's stream read as chunks come, into what each stream said: multiplexed, each
    frame an 8-byte header (the stream: 1 stdout, 2 stderr; then the length, big-endian) and
    its bytes, a header or a frame split across chunks put back together; raw, for a TTY, all
    stdout."""

    def __init__(self, tty: bool) -> None:
        self.tty = tty
        self.held = b""

    def feed(self, chunk: bytes) -> list[tuple[str, bytes]]:
        if self.tty:
            return [(STDOUT, chunk)] if chunk else []
        data = self.held + chunk if self.held else chunk
        out: list[tuple[str, bytes]] = []
        at = 0
        while len(data) - at >= 8:
            size = int.from_bytes(data[at + 4 : at + 8], "big")
            if len(data) - at - 8 < size:
                break
            out.append((STDERR if data[at] == 2 else STDOUT, data[at + 8 : at + 8 + size]))
            at += 8 + size
        self.held = data[at:]
        return out


class Lines:
    """What each stream said, cut into lines, each with its time; a line not yet ended held
    until it is, or cut once it's past `MAX_LINE`."""

    def __init__(self, timestamps: bool = True) -> None:
        self.timestamps = timestamps
        self.held: dict[str, bytes] = {STDOUT: b"", STDERR: b""}

    def feed(self, stream: str, data: bytes) -> list[Line]:
        parts = (self.held[stream] + data).split(b"\n")
        rest = parts.pop()
        if len(rest) > MAX_LINE:
            parts.append(rest)
            rest = b""
        self.held[stream] = rest
        return [self.line(stream, p) for p in parts]

    def end(self) -> list[Line]:
        """What was held when the stream ends."""
        out = [self.line(s, held) for s, held in self.held.items() if held]
        self.held = {STDOUT: b"", STDERR: b""}
        return out

    def line(self, stream: str, raw: bytes) -> Line:
        text = raw.decode("utf-8", "replace").rstrip("\r")
        at = ""
        if self.timestamps:
            head, _, rest = text.partition(" ")
            if at := stamp(head):
                text = rest
        if len(text) > MAX_LINE:
            text = text[:MAX_LINE] + "…"
        return (stream, at, text)


def size_of(line: Line) -> int:
    """About what a line takes kept: its text, and its time and stream."""
    return len(line[2]) + 40


class Kept:
    """The latest lines, about `limit` bytes of them, the oldest let go."""

    def __init__(self, limit: int = MAX_BYTES) -> None:
        self.limit = limit
        self.lines: deque[Line] = deque()
        self.bytes = 0
        self.dropped = 0

    def add(self, lines: list[Line]) -> None:
        for line in lines:
            self.lines.append(line)
            self.bytes += size_of(line)
        while self.bytes > self.limit and len(self.lines) > 1:
            self.bytes -= size_of(self.lines.popleft())
            self.dropped += 1


class Seen:
    """The lines given lately, to tell one read again (a stream started again over the time it
    left off) from one that's new. A duplicate is the same time, stream and text; one stamped
    earlier than the latest is new all the same, since Docker stamps stdout and stderr apart and
    sends them as they come. Each is kept while within `window` seconds of the latest time, at
    most `most` of them; a line with no time is always new."""

    def __init__(self, window: float, most: int = 50_000) -> None:
        self.window, self.most = window, most
        self.keys: set[Line] = set()
        self.order: deque[tuple[float, Line]] = deque()
        self.latest = 0.0
        # The latest time as Docker gave it.
        self.last = ""
        self._second = ("", 0)

    def _seconds(self, at: str) -> float:
        head = at[:19]
        if head != self._second[0]:
            whole = calendar.timegm(datetime.strptime(head, "%Y-%m-%dT%H:%M:%S").timetuple())
            self._second = (head, whole)
        return self._second[1] + float(f"0.{at[20:29] or 0}")

    def fresh(self, line: Line) -> bool:
        """Whether `line` is new, kept as seen if so."""
        if not line[1]:
            return True
        if line in self.keys:
            return False
        at = self._seconds(line[1])
        self.keys.add(line)
        self.order.append((at, line))
        if at > self.latest or not self.last:
            self.latest, self.last = at, line[1]
        cutoff = self.latest - self.window
        while self.order and (len(self.order) > self.most or self.order[0][0] < cutoff):
            self.keys.discard(self.order.popleft()[1])
        return True


async def about(api: Api, container: str) -> dict[str, Any]:
    """What reading a container's output needs: its `id`, `name`, whether it has a `tty` and
    whether it's `running`; `Missing` when there's none."""
    doc = await api.get(
        f"/containers/{checked(container, 'container')}/json", what="container", name=container
    )
    state = doc.get("State")
    running = state.get("Running") is True if isinstance(state, dict) else state == "running"
    return {
        "id": str(doc.get("Id") or container),
        "name": str(doc.get("Name") or container).lstrip("/"),
        "tty": bool((doc.get("Config") or {}).get("Tty")),
        "running": running,
    }


def _params(follow: bool, tail: str, since: str, stdout: bool, stderr: bool) -> dict[str, str]:
    params = {
        "follow": "1" if follow else "0",
        "stdout": "1" if stdout else "0",
        "stderr": "1" if stderr else "0",
        "timestamps": "1",
        "tail": tail,
    }
    if since:
        params["since"] = since
    return params


async def stream(
    api: Api,
    found: dict[str, Any],
    heard: Callable[[list[Line]], None],
    *,
    follow: bool,
    tail: str = "all",
    since: str = "",
    stdout: bool = True,
    stderr: bool = True,
) -> None:
    """A container's output (`found` as `about` gives it), each chunk's lines to `heard` as they
    come, until the stream ends: at once when not following, else when the container stops."""
    url = f"/containers/{checked(found['id'], 'container')}/logs"
    failed = Message(LOGS_FAILED, name=found["name"])
    frames, lines = Frames(found["tty"]), Lines()
    params = _params(follow, tail, since, stdout, stderr)
    async with api.stream(url, params, failed, method="GET") as r:
        async for chunk in r.aiter_bytes():
            got = [line for s, data in frames.feed(chunk) for line in lines.feed(s, data)]
            if got:
                heard(got)
    if ended := lines.end():
        heard(ended)


async def read(
    api: Api,
    container: str,
    tail: int = 100,
    since: str = "",
    stdout: bool = True,
    stderr: bool = True,
    as_plain: bool = False,
) -> dict[str, Any]:
    """A container's output so far: its last `tail` lines (0 for all, at most `MAX_TAIL`) since
    `since`, and at most about `MAX_BYTES` of them, the oldest let go (`truncated`); each
    line's escapes dropped when `as_plain`."""
    found = await about(api, container)
    kept = Kept()
    tail = max(0, min(int(tail), MAX_TAIL))
    await stream(
        api,
        found,
        kept.add,
        follow=False,
        tail=str(tail or MAX_TAIL),
        since=since_of(since),
        stdout=stdout,
        stderr=stderr,
    )
    return {
        "id": found["id"],
        "name": found["name"],
        "tty": found["tty"],
        "running": found["running"],
        "lines": [[s, at, plain(text) if as_plain else text] for s, at, text in kept.lines],
        "truncated": kept.dropped > 0,
    }
