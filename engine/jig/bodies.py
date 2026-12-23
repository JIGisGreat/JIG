"""How big a request's body may be (docs/architecture/deployment/access.md#request-sizes), in the
middleware between `access.py`'s checks and the gate: a body is counted as it comes, so one that
says it's too big is refused before any of it is read, and one sent in chunks without end is cut
off at the limit, as the public server's forms are (`sites/inbound._body`).

- **Before signing in,** setup's, sign-in's and the first-start notice's (the gate's `OPEN` and
  `BEFORE_SETUP` that take a body), a few kilobytes: they hold a name, a password and a code, or
  nothing.
- **Every other request,** `MOST_BODY`: a workflow, a document or a layout saved, a dashboard's
  data, a text file written.
- **A file's bytes,** read whole by the endpoints that keep a dropped or uploaded file
  (`UPLOADS`), up to `MOST_UPLOAD`.
- **A file written as it comes** (`STREAMED`: an import's file and a model), not limited here: each
  is written to disk as it comes, never held, and an import has its own limit
  (`sharing.MAX_SIZE`)."""

from __future__ import annotations

import json
import re

from starlette.exceptions import HTTPException

from .account.gate import BEFORE_SETUP, OPEN

# A body before signing in, in bytes.
MOST_OPEN = 16 * 1024
# A body signed in, but for the files below.
MOST_BODY = 256 * 1024 * 1024
# A file's bytes, read whole.
MOST_UPLOAD = 4 * 1024 * 1024 * 1024

# The endpoints whose body is a file, read whole (`await request.body()`): (method, path).
UPLOADS = frozenset(
    {
        ("PUT", "/api/files/raw"),
        ("POST", "/api/images"),
        ("POST", "/api/resources/images/upload"),
        ("POST", "/api/previews/upload"),
        ("PUT", "/api/geometry/thumbnail"),
        ("POST", "/api/fonts/upload"),
        ("POST", "/api/speech/dictate"),
        ("POST", "/api/speech/note"),
    }
)
# The endpoints whose body is written as it comes (`request.stream()`).
STREAMED = frozenset({("PUT", "/api/store/upload"), ("POST", "/api/import/upload")})
OPENED = frozenset((m, p) for m, p in OPEN | BEFORE_SETUP if m not in ("GET", "HEAD"))
TOO_BIG = "That's too big to send to JIG: at most {most}"


def most(method: str, path: str) -> int | None:
    """The most a request's body may be, in bytes; None for no limit here."""
    if (method, path) in OPENED:
        return MOST_OPEN
    if (method, path) in STREAMED:
        return None
    if (method, path) in UPLOADS:
        return MOST_UPLOAD
    return MOST_BODY


def _size(n: int) -> str:
    for unit, scale in (("GB", 1024**3), ("MB", 1024**2), ("KB", 1024)):
        if n >= scale:
            return f"{n // scale} {unit}"
    return f"{n} bytes"


class TooBig(HTTPException):
    def __init__(self, limit: int):
        super().__init__(413, TOO_BIG.format(most=_size(limit)))


def _declared(headers: list[tuple[bytes, bytes]]) -> int | None:
    for name, value in headers:
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


def limited(inner):
    """ASGI middleware applying `most` to every request's body."""

    async def asgi(scope, receive, send):
        if scope["type"] != "http":
            return await inner(scope, receive, send)
        limit = most(scope.get("method", "GET"), re.sub(r"/+$", "", scope.get("path", "")) or "/")
        if limit is None:
            return await inner(scope, receive, send)
        declared = _declared(scope.get("headers") or [])
        if declared is not None and declared > limit:
            return await _refuse(send, limit)
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    # Raised in the endpoint reading it, which answers 413
                    # (FastAPI passes an HTTPException on as it is).
                    raise TooBig(limit)
            return message

        started = False

        async def sending(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            return await inner(scope, counted, sending)
        except TooBig:
            if started:
                raise
            return await _refuse(send, limit)

    return asgi


async def _refuse(send, limit: int) -> None:
    body = json.dumps({"detail": TOO_BIG.format(most=_size(limit))}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
