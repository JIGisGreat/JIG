"""Graph's delta queries (docs/communication/accounts.md#microsoft-graph), which Outlook's contact
folders and To Do's lists are synced by: the first, without a delta link, gives every item; each
after it, from the link the last one ended with, those changed or removed since. A collection
keeps its delta link as a CalDAV one keeps its sync token, and one Graph has forgotten (410, or
a sync state it no longer knows) starts again without it.

Contacts' delta gives each item whole, so they're kept in `seen` for the fetch that follows
and each is read once; To Do's can't expand JIG's extension, so its items are read again."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx2 as httpx

from . import graph
from .caldav import Changes
from .dav import Auth


async def changes(
    auth: Auth,
    start: str,
    token: str | None,
    seen: dict[str, dict[str, Any]],
    version: Callable[[dict[str, Any]], str],
) -> Changes:
    """What changed since the delta link `token`, or everything from `start` without one or when
    Graph has forgotten it; each item's version by `version`."""
    async with graph.client(auth) as c:
        try:
            return await _delta(c, token or start, token is None, seen, version)
        except _Forgotten:
            return await _delta(c, start, True, seen, version)


def forgotten(res: httpx.Response) -> bool:
    """A delta link Graph no longer knows: start again without it."""
    if res.status_code == 410:
        return True
    try:
        code = str((res.json().get("error") or {}).get("code") or "")
    except (ValueError, AttributeError):
        return False
    return res.status_code in (400, 404) and "syncstate" in code.lower()


async def _delta(
    c: httpx.AsyncClient,
    path: str,
    full: bool,
    seen: dict[str, dict[str, Any]],
    version: Callable[[dict[str, Any]], str],
) -> Changes:
    out = Changes(full=full)
    following: str | None = path
    for _ in range(graph.PAGES):
        if following is None:
            return out
        res = await graph.request(c, "GET", following)
        if not res.is_success:
            if not full and forgotten(res):
                raise _Forgotten
            raise graph.failed(res)
        body = graph.body_of(res)
        for x in body.get("value") or []:
            if not isinstance(x, dict) or not x.get("id"):
                continue
            id = str(x["id"])
            if "@removed" in x:
                out.removed.append(id)
                out.etags.pop(id, None)
                seen.pop(id, None)
            else:
                out.etags[id] = version(x)
                seen[id] = x
        following = body.get("@odata.nextLink")
        if not following:
            out.token = str(body.get("@odata.deltaLink") or "") or None
            return out
    raise graph.GraphError("Microsoft Graph's pages didn't end")


class _Forgotten(Exception):
    """Graph has forgotten the delta link."""
