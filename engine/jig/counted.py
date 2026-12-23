"""HTTP clients of JIG's own work that go out as a node's web request does while a run is going
(docs/architecture/safeguards/what-goes-out.md#what-counts): model providers, MCP servers over
HTTP, accounts' servers and their discovery, and the model store's downloads. A connection or an
account a workflow points at any address can't then reach it past the limits: inside a run each
request is counted by the run and the hour, paced, and asked about at a limit (`web.going_out`);
outside one it goes as it is.

Each request holds its place among a site's connections only until its answer starts, so a reply
streamed for minutes, or an MCP server's events, doesn't hold one for its whole length."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

import httpx2 as httpx

from . import web

# Set while an agent's turn asks its own model (`its_own`).
_OWN: ContextVar[bool] = ContextVar("own_model", default=False)


@contextmanager
def its_own() -> Iterator[None]:
    """An agent's requests to its own model, which its turn needs to answer at all: not held to
    the limits, so a run stopped at one still lets its agent say so."""
    token = _OWN.set(True)
    try:
        yield
    finally:
        _OWN.reset(token)


class Counted(httpx.AsyncClient):
    async def send(self, request: httpx.Request, **kwargs: Any) -> httpx.Response:
        if _OWN.get():
            return await super().send(request, **kwargs)
        async with web.going_out(str(request.url)) as going:
            try:
                res = await super().send(request, **kwargs)
            except (httpx.InvalidURL, httpx.UnsupportedProtocol):
                raise
            except httpx.TransportError:
                going.failed()
                raise
            going.answered(res.status_code, res.headers.get("retry-after"))
            return res


def client(timeout: float, follow_redirects: bool = True, guarded: bool = False) -> Counted:
    """`web.client`'s, counted; `guarded` as there, for an address the user gave."""
    return web.client(timeout, follow_redirects, Counted, guarded)
