"""The one HTTP client accounts reach their services with: OAuth's token endpoints, discovery and
CalDAV and CardDAV, counted inside a run as a node's web requests are (`counted.py`). Tests replace
`TRANSPORT` with an `httpx.MockTransport`."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from typing import Any

import httpx2 as httpx

from ..counted import Counted

TRANSPORT: httpx.AsyncBaseTransport | None = None
TIMEOUT = httpx.Timeout(30.0, connect=10.0)
# A request that got no answer: InvalidURL isn't an HTTPError, and an address can pass the
# account's checks and still be one httpx won't send to (a port past 65535).
FAILED = (httpx.HTTPError, httpx.InvalidURL)

try:
    USER_AGENT = f"JIG/{version('jig')}"
except PackageNotFoundError:
    USER_AGENT = "JIG"


def client(**kwargs: Any) -> httpx.AsyncClient:
    headers = {"user-agent": USER_AGENT, **kwargs.pop("headers", {})}
    return Counted(timeout=TIMEOUT, transport=TRANSPORT, headers=headers, **kwargs)


def unreachable(what: str, e: Exception) -> str:
    """A request that got no answer, in words."""
    return f"Can't reach {what} ({type(e).__name__})"
