"""The stand-in Docker's containers' output (`docker_api.py`): `GET /containers/{id}/logs`,
multiplexed or a TTY's raw stream, its tail and `since`, and followed while it runs, each line
`write` adds sent as it's written, in chunks of `log_chunk` bytes so frames are split across
them; a container stopping ends its streams (`end_logs`)."""

from __future__ import annotations

import asyncio
import calendar
import time
from typing import Any

import httpx2


class Logs:
    containers: dict[str, dict[str, Any]]

    def __init__(self) -> None:
        # Each container's output, as (stream, time, text), its time as Docker gives it; those
        # with a TTY; the streams followed, fed as `write` adds to them and ended as it stops;
        # and how many bytes a chunk of the stream has at most, to split frames across them.
        self.logs: dict[str, list[tuple[str, str, str]]] = {}
        self.tty: set[str] = set()
        self.log_feeds: dict[str, list[asyncio.Queue[bytes | None]]] = {}
        self.log_streams = 0
        self.log_chunk = 0
        self._log_ns = 0

    def find(self, name: str) -> dict[str, Any] | None:
        raise NotImplementedError

    def write(self, name: str, text: str, stream: str = "stdout", ns: int = 0) -> None:
        """A line the container writes, now (or stamped `ns`, as stdout and stderr are stamped
        apart, an earlier stamp coming later), to its followers too."""
        c = self.find(name)
        assert c is not None
        if not ns:
            ns = self._log_ns = max(time.time_ns(), self._log_ns + 1000)
        seconds, ns = divmod(ns, 1_000_000_000)
        at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
        # Docker leaves the fraction's trailing zeros off.
        at += f".{ns:09d}".rstrip("0").rstrip(".") + "Z"
        line = (stream, at, text)
        self.logs.setdefault(c["Id"], []).append(line)
        for feed in self.log_feeds.get(c["Id"], []):
            feed.put_nowait(self._framed(c["Id"], line))

    def end_logs(self, cid: str) -> None:
        """Its followers' streams end, as the container stopping ends them."""
        for feed in self.log_feeds.get(cid, []):
            feed.put_nowait(None)

    def _framed(self, cid: str, line: tuple[str, str, str]) -> bytes:
        stream, at, text = line
        payload = f"{at} {text}\n".encode()
        if cid in self.tty:
            return payload
        kind = 2 if stream == "stderr" else 1
        return bytes([kind, 0, 0, 0]) + len(payload).to_bytes(4, "big") + payload

    def _chunks(self, data: bytes) -> list[bytes]:
        size = self.log_chunk or len(data) or 1
        return [data[i : i + size] for i in range(0, len(data), size)]

    def _logs(self, name, query) -> httpx2.Response:
        c = self.find(name)
        if c is None:
            return httpx2.Response(404, json={"message": f"No such container: {name}"})
        cid = c["Id"]
        wanted = {s for s in ("stdout", "stderr") if query.get(s) == "1"}
        since = float(query.get("since") or 0)

        def unix(at: str) -> float:
            whole, _, fraction = at.rstrip("Z").partition(".")
            seconds = calendar.timegm(time.strptime(whole, "%Y-%m-%dT%H:%M:%S"))
            return seconds + float("0." + (fraction or "0"))

        lines = [ln for ln in self.logs.get(cid, []) if ln[0] in wanted and unix(ln[1]) >= since]
        tail = query.get("tail", "all")
        if tail != "all":
            lines = lines[len(lines) - int(tail) :] if int(tail) else []
        follow = query.get("follow") == "1" and c["State"] == "running"
        feed: asyncio.Queue[bytes | None] = asyncio.Queue()
        if follow:
            self.log_streams += 1
            self.log_feeds.setdefault(cid, []).append(feed)

        async def body():
            try:
                for chunk in self._chunks(b"".join(self._framed(cid, ln) for ln in lines)):
                    yield chunk
                while follow and (data := await feed.get()) is not None:
                    for chunk in self._chunks(data):
                        yield chunk
            finally:
                if follow:
                    self.log_feeds[cid].remove(feed)

        return httpx2.Response(200, content=body())
