"""The page's half of a session (docs/architecture/sign-in/sessions.md#sessions). Browsers send a
cookie to every program serving on the same host name, whatever its port, so the cookie alone
isn't a session: the page keeps a key of its own, given at sign-in, in its `localStorage`, which a
browser keeps per origin, port included, and sends it with every request as `X-JIG-Session`, and
with a WebSocket as one of the protocols it offers (`jig-session.<key>`, beside `jig`, which the
engine accepts with). What can't send a header, a picture's `<img>`, a video's `<video>` or a font,
is let in by the cookie alone, and only to read pictures (`PICTURES`), or with the key in the
address, as `key=`, for a read of those paths alone (`QUERY`), where a page's own address for a
video, a sound or a background is all it can send."""

from __future__ import annotations

import logging
import mimetypes
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

HEADER = b"x-jig-session"
# The protocol a page's WebSocket offers beside its key's, which the engine accepts with.
PROTOCOL = "jig"
KEYED = "jig-session."
# What the cookie alone reads, as the editor shows it by address rather than by `fetch`: images and
# their thumbnails, frames and proxies of media, the pictures of files, fonts, and the pictures
# agents, dashboards, chats, contacts, backgrounds and previews have.
PICTURES = tuple(
    re.compile(p)
    for p in (
        r"/api/images/[0-9a-f]{16}",
        r"/api/resources/images/[^/]+/thumbnail",
        r"/api/files/raw",
        r"/api/site-assets/[0-9a-f]{16}\.[a-z]+",
        r"/api/files/pdf/page",
        r"/api/media/(?:thumbnail|frame)",
        r"/api/media/proxies/[^/]+",
        r"/api/geometry/thumbnail",
        r"/api/fonts/[^/]+/files/[^/]+",
        r"/api/(?:agents|dashboards|chats)/[^/]+/pictures/[^/]+",
        r"/api/backgrounds/[^/]+",
        r"/api/previews/[^/]+",
        r"/api/asset-libraries/[^/]+/previews/[^/]+",
        r"/api/contact-photos/.+",
    )
)
# The parameter a page's key goes in for a read of those paths, which no other path takes.
QUERY = "key"
# What's made of a file by its `path`, read by the cookie alone only from the files folder.
FILES = frozenset(
    {
        "/api/files/raw",
        "/api/files/pdf/page",
        "/api/media/thumbnail",
        "/api/media/frame",
        "/api/geometry/thumbnail",
    }
)
# A file's own bytes, only for what's shown by address: a picture, a video or a sound.
SHOWN = ("image/", "video/", "audio/")


def offered(scope: Any) -> list[str]:
    """The protocols a WebSocket's page offered."""
    return [str(p).strip() for p in scope.get("subprotocols") or []]


def key_of(scope: Any) -> str:
    """The page's key a request or WebSocket came with, or empty: the header, a WebSocket's
    protocol, or for a read of a picture's or media's address the `key` it names once."""
    headers = dict(scope.get("headers") or [])
    sent = headers.get(HEADER, b"").decode("latin-1").strip()
    if sent:
        return sent
    if scope.get("type") == "websocket":
        return next((p[len(KEYED) :] for p in offered(scope) if p.startswith(KEYED)), "")
    if scope.get("method", "GET") in ("GET", "HEAD") and reads(scope.get("path", "")):
        given = parse_qs(scope.get("query_string", b"").decode("latin-1")).get(QUERY, [])
        return given[0] if len(given) == 1 else ""
    return ""


def reads(path: str) -> bool:
    """Whether `path` is one a page shows by its address (`PICTURES`)."""
    return any(p.fullmatch(path) for p in PICTURES)


_KEY_IN_ADDRESS = re.compile(r"([?&])key=[^&\s]*")


class _HideKey(logging.Filter):
    """Keeps a page's key out of the access log's lines, which name each address asked for."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _KEY_IN_ADDRESS.sub(r"\1key=…", a) if isinstance(a, str) else a for a in record.args
            )
        return True


def hide_key_in_log() -> None:
    """Put the filter on uvicorn's access log, once."""
    log = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _HideKey) for f in log.filters):
        log.addFilter(_HideKey())


def picture(method: str, path: str, query: bytes, files: Path | None = None) -> bool:
    """Whether the cookie alone may read this: a picture read by address. A file's is one path,
    named once (a repeated key is read as its first by this and as its last by the route), inside
    the files folder `files`."""
    if method not in ("GET", "HEAD") or not reads(path):
        return False
    if path not in FILES:
        return True
    given = parse_qs(query.decode("latin-1"), keep_blank_values=True)
    named = given.get("path", [])
    if len(named) != 1 or files is None:
        return False
    if path == "/api/files/raw":
        kind = mimetypes.guess_type(named[0])[0] or ""
        if not kind.startswith(SHOWN):
            return False
    return _inside(named[0], files)


def _inside(named: str, files: Path) -> bool:
    """Whether a user-given path is in the files folder, links followed."""
    from ..files.paths import resolve

    try:
        target = os.path.realpath(resolve(files, named))
    except (ValueError, OSError):
        return False
    base = os.path.realpath(files)
    return target == base or target.startswith(base.rstrip(os.sep) + os.sep)


def accepting(scope: Any, send):
    """`send` for a WebSocket, accepting with `PROTOCOL` when its page offered it: a browser that
    offered protocols drops a connection that names none."""
    if PROTOCOL not in offered(scope):
        return send

    async def sending(message: dict) -> None:
        if message.get("type") == "websocket.accept" and not message.get("subprotocol"):
            message = {**message, "subprotocol": PROTOCOL}
        await send(message)

    return sending
