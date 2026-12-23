"""Microsoft Graph as far as accounts need it (docs/communication/accounts.md#microsoft-graph):
its REST API at `https://graph.microsoft.com/v1.0`, signed in with an access token for Graph
(`oauth.py` gets one per resource). A collection is read whole by following `@odata.nextLink`,
which is sent the token only while it stays on Graph; a request Graph throttles (429, or 503 and
504 when it's busy) is sent again once its `Retry-After` has passed, a few times at most.

`test` is Test Account's: who's signed in, then how many calendars, To Do lists and contact
folders. Outlook's calendars, contacts and To Do lists are synced through it, behind the adapter
the sync loop shares with CalDAV (`syncing.py`)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx2 as httpx

from . import http
from .caldav import Conflict, Unfinished
from .dav import Auth, DavError

BASE = "https://graph.microsoft.com/v1.0"
HOST = "graph.microsoft.com"
# Answers that say to wait and ask again, how often a request is sent in all, and the longest
# one `Retry-After` is waited, in seconds.
BUSY = (429, 503, 504)
TRIES = 5
LONGEST = 120.0
# Requests in one JSON batch, as many as Graph takes.
BATCH = 20
# Pages followed at most in one collection, against a server that never stops.
PAGES = 10_000
# The calendars and To Do lists as they're found, asked the same way by Test Account. To Do's
# lists are asked for whole: they're small, and To Do takes fewer of OData's options.
CALENDARS = "/me/calendars?$select=id,name,hexColor,canEdit"
TODO_LISTS = "/me/todo/lists"

# Waits out `Retry-After`; tests replace it.
sleep = asyncio.sleep


class GraphError(DavError):
    """Graph refused, or couldn't answer. A `DavError`, so what syncs takes it as it takes a
    CalDAV server's."""


def client(auth: Auth) -> httpx.AsyncClient:
    if not auth.token:
        raise GraphError("Microsoft Graph needs the account signed in")
    return http.client(headers={"authorization": f"Bearer {auth.token}"})


def _url(path: str) -> str:
    if not path.startswith("https://"):
        return BASE + path
    if urlsplit(path).hostname != HOST:
        raise GraphError("Microsoft Graph sent JIG to another server, which it didn't follow")
    return path


def _wait(headers: Any, tried: int) -> float:
    """How long to wait before asking again: `Retry-After`'s seconds, else twice as long each
    time."""
    named = {str(k).lower(): v for k, v in (headers or {}).items()}
    try:
        said = float(named.get("retry-after", ""))
    except ValueError:
        said = 2.0**tried
    return min(max(said, 0.0), LONGEST)


def _why(res: httpx.Response) -> str:
    """Graph's own words for an error: its code and message."""
    try:
        error = res.json().get("error") or {}
    except (ValueError, AttributeError):
        return str(res.status_code)
    code, message = str(error.get("code") or res.status_code), str(error.get("message") or "")
    return f"{code}: {message}" if message else code


async def request(
    c: httpx.AsyncClient, method: str, path: str, body: dict[str, Any] | None = None, **headers: str
) -> httpx.Response:
    """One request to Graph, sent again while it's throttled. Raises for a refused sign-in or a
    Graph still busy; any other answer is returned."""
    return await _send(c, method, path, {"json": body}, headers)


async def upload(
    c: httpx.AsyncClient, method: str, path: str, content: bytes, kind: str
) -> httpx.Response:
    """A request whose body is bytes of type `kind` (a photo's), as `request` sends one."""
    return await _send(c, method, path, {"content": content}, {"content_type": kind})


async def _send(
    c: httpx.AsyncClient, method: str, path: str, sending: dict[str, Any], headers: dict[str, str]
) -> httpx.Response:
    url = _url(path)
    named = {k.replace("_", "-"): v for k, v in headers.items()}
    tried = 0
    while True:
        try:
            res = await c.request(method, url, headers=named, **sending)
        except http.FAILED as e:
            raise GraphError(http.unreachable("Microsoft Graph", e)) from e
        tried += 1
        if res.status_code not in BUSY or tried >= TRIES:
            break
        await sleep(_wait(res.headers, tried))
    if res.status_code == 401:
        raise GraphError("Microsoft Graph refused the sign-in ({why})", why=_why(res))
    if res.status_code in BUSY:
        raise GraphError(
            "Microsoft Graph is busy ({status_code}): it's tried again later",
            status_code=res.status_code,
        )
    return res


def failed(res: httpx.Response, what: str = "") -> GraphError:
    """What an answer that isn't a success says: to `what`, else to which request (its path, not
    its query, which can hold a delta's token)."""
    if what:
        said = f" to {what}"
    else:
        try:
            said = f" to {res.request.method} {res.request.url.path.removeprefix('/v1.0')}"
        except RuntimeError:  # an answer made without its request
            said = ""
    return GraphError(
        "Microsoft Graph answered {status_code}{said} ({why})",
        status_code=res.status_code,
        said=said,
        why=_why(res),
    )


async def get(c: httpx.AsyncClient, path: str) -> dict[str, Any]:
    res = await request(c, "GET", path)
    if not res.is_success:
        raise failed(res)
    return body_of(res)


async def write(
    c: httpx.AsyncClient,
    method: str,
    path: str,
    body: dict[str, Any],
    match: str,
    where: str,
    read_only: str = "",
) -> dict[str, Any]:
    """An item made or changed, with the etag it was read at in `If-Match`: a `Conflict` when
    that moved, `read_only` said when Graph forbids it (403). Returns what Graph answered."""
    matched = {"if_match": match} if match else {}
    res = await request(c, method, path, body, **matched)
    if res.status_code == 412:
        raise Conflict("{path} changed in {where}", path=unquote(path), where=where)
    if res.status_code == 403 and read_only:
        raise GraphError(read_only)
    if not res.is_success:
        raise failed(res, "the change")
    return body_of(res) if res.content else {}


async def current(
    c: httpx.AsyncClient,
    path: str,
    version: Callable[[dict[str, Any]], str],
    etag: str | None,
    where: str,
) -> dict[str, Any]:
    """An item as it is now, before it's changed: a `Conflict` when it's gone or its version
    moved since JIG read it at `etag`."""
    res = await request(c, "GET", path)
    named = unquote(path.split("?")[0])
    if res.status_code == 404:
        raise Conflict("{named} was deleted in {where}", named=named, where=where)
    if not res.is_success:
        raise failed(res)
    now = body_of(res)
    if etag and version(now) != etag:
        raise Conflict("{named} changed in {where}", named=named, where=where)
    return now


async def delete(
    c: httpx.AsyncClient,
    path: str,
    version: Callable[[dict[str, Any]], str],
    etag: str | None,
    where: str,
    select: str,
) -> None:
    """An item read at `etag` deleted, with Graph's etag in `If-Match`; one already gone is fine,
    one whose version moved a `Conflict`."""
    res = await request(c, "GET", f"{path}?$select={select}")
    if res.status_code == 404:
        return
    if not res.is_success:
        raise failed(res)
    now = body_of(res)
    if etag and version(now) != etag:
        raise Conflict("{path} changed in {where}", path=unquote(path), where=where)
    match = str(now.get("@odata.etag") or "")
    res = await request(c, "DELETE", path, None, **({"if_match": match} if match else {}))
    if res.status_code == 412:
        raise Conflict("{path} changed in {where}", path=unquote(path), where=where)
    if not res.is_success and res.status_code != 404:
        raise failed(res, "delete it")


@contextmanager
def finishing(href: str, etag: str | None) -> Iterator[None]:
    """What follows a new item's making: refused, it's `Unfinished`, carrying where the item is,
    so it isn't made again."""
    try:
        yield
    except DavError as e:
        raise Unfinished(str(e), href, etag) from e


def body_of(res: httpx.Response) -> dict[str, Any]:
    try:
        body = res.json()
    except ValueError as e:
        raise GraphError("Microsoft Graph answered with JSON that couldn't be read") from e
    if not isinstance(body, dict):
        raise GraphError("Microsoft Graph answered with something other than an object")
    return body


async def pages(c: httpx.AsyncClient, path: str) -> list[dict[str, Any]]:
    """Every item of a collection, page after page."""
    out: list[dict[str, Any]] = []
    following: str | None = path
    for _ in range(PAGES):
        if not following:
            return out
        body = await get(c, following)
        value = body.get("value")
        out += [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []
        link = body.get("@odata.nextLink")
        following = link if isinstance(link, str) and link != following else None
    raise GraphError("Microsoft Graph's pages didn't end")


async def batch(c: httpx.AsyncClient, paths: dict[str, str]) -> dict[str, tuple[int, Any]]:
    """GETs sent `BATCH` to a request (JSON batching), each answer's status and body by its key;
    those Graph throttles are sent again once the longest `Retry-After` among them has passed.
    Each request in a batch is named by its place in it, since Graph takes two keys apart only
    by more than their case, and Outlook's ids can differ by case alone."""
    out: dict[str, tuple[int, Any]] = {}
    waiting, tried = dict(paths), 0
    while waiting:
        busy: dict[str, str] = {}
        wait = 0.0
        items = list(waiting.items())
        for i in range(0, len(items), BATCH):
            keys = [k for k, _ in items[i : i + BATCH]]
            asked = [
                {"id": str(n), "method": "GET", "url": v}
                for n, (_, v) in enumerate(items[i : i + BATCH])
            ]
            res = await request(c, "POST", "/$batch", {"requests": asked})
            if not res.is_success:
                raise failed(res)
            for r in body_of(res).get("responses") or []:
                n, status = str(r.get("id")), int(r.get("status") or 0)
                if not n.isdigit() or int(n) >= len(keys):
                    continue
                key = keys[int(n)]
                if status in BUSY:
                    busy[key] = waiting[key]
                    wait = max(wait, _wait(r.get("headers"), tried + 1))
                elif status == 401:
                    raise GraphError("Microsoft Graph refused the sign-in (401)")
                else:
                    out[key] = (status, r.get("body"))
        tried += 1
        if busy and tried >= TRIES:
            raise GraphError("Microsoft Graph is busy (429): it's tried again later")
        if busy:
            await sleep(wait)
        waiting = busy
    return out


async def test(auth: Auth, uses: tuple[str, ...]) -> dict[str, int]:
    """Who's signed in, then what `uses` reach: `calendars` and `task_lists` for calendars, asked
    for as finding them asks, `address_books` for contacts, the default contacts and each folder
    of them."""
    out: dict[str, int] = {}
    async with client(auth) as c:
        await get(c, "/me?$select=id")
        if "calendars" in uses:
            out["calendars"] = len(await pages(c, CALENDARS))
            out["task_lists"] = len(await pages(c, TODO_LISTS))
        if "contacts" in uses:
            out["address_books"] = 1 + len(await pages(c, "/me/contactFolders?$select=id"))
    return out
