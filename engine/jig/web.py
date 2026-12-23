"""Requests to the web for the Web nodes (docs/nodes/web.md): one client, the headers
every request carries, and errors in words.

Every request is marked with `access.FROM_NODE`, set after the node's own headers so nothing a
workflow or a model gives can drop it, and the engine refuses requests so marked: a node can't
reach JIG's own API (`access.py`).

A request made while a node runs goes out through the run's operations first (`going_out`,
`Operations.going_out`): paced per site, its run paused to ask at a limit, and robots.txt
followed where the caller asks (docs/architecture/safeguards/what-goes-out.md). A request that
sends something isn't carried to another site by a redirect.

Errors are raised as `WebError` with a message meant for the user."""

from __future__ import annotations

import asyncio
import functools
import json
import re
import ssl
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Protocol
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx2 as httpx

from . import web_reach
from .access import FROM_NODE
from .context import CALLING, RUNNING
from .messages import Said
from .pacing import site_of
from .web_pages import (
    MAX_PAGE,
    PAGE_TYPES,
    content_type,
    page_link,
    refresh_link,
    wanted_file,
)
from .web_pages import file_name as file_name
from .web_pages import last_part as last_part

# Tests replace this with an `httpx.MockTransport`.
TRANSPORT: httpx.AsyncBaseTransport | None = None

METHODS = [(m, m) for m in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")]

# The most HTTP Request reads into a value; a file is Download File's.
MAX_BODY = 32 * 1024 * 1024

try:
    USER_AGENT = f"JIG/{version('jig')}"
except PackageNotFoundError:
    USER_AGENT = "JIG"


class WebError(Said, Exception):
    pass


def address(url: str) -> str:
    """A web address as a request takes it: without a scheme, https://."""
    url = url.strip()
    if not url:
        raise WebError("URL is empty")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = f"https://{url}"
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise WebError(
            "“{shown}” isn't a web address: it starts with http:// or https://", shown=shown(url)
        )
    return url


def shown(url: str) -> str:
    """An address for the log and for errors: without a user name or password written into it,
    or its query, which can hold a key. Anything without a scheme (Git's git@host:path) is as
    given."""
    if "://" not in url:
        return url
    parts = urlsplit(url)
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


def headers(*given: Mapping[str, Any] | None) -> httpx.Headers:
    """Request headers: JIG's User-Agent, then each of `given` over it (names in any case), and
    the mark last. A value that isn't text is written as JSON."""
    out = httpx.Headers({"User-Agent": USER_AGENT})
    for h in given:
        if h is None or h == "":
            continue
        if not isinstance(h, Mapping):
            raise WebError("Headers must be an object of names and values")
        for k, v in h.items():
            if v is None:
                continue
            out[str(k)] = v if isinstance(v, str) else json.dumps(v)
    out[FROM_NODE] = "1"
    return out


@functools.cache
def _tls() -> ssl.SSLContext:
    # Made once: making it is most of what a new client costs (2.4 ms a request, 0.6 with it).
    return httpx.create_ssl_context()


def client[C: httpx.AsyncClient](
    timeout: float,
    follow_redirects: bool = True,
    kind: type[C] = httpx.AsyncClient,
    guarded: bool = False,
) -> C:
    """`timeout` seconds to connect and between parts of an answer, 0 as long as it takes. `kind`
    is the client's class (`counted.Counted`). `guarded`: each hop and connection checked."""
    timeouts = httpx.Timeout(timeout if timeout > 0 else None)
    made = kind(
        timeout=timeouts, follow_redirects=follow_redirects, transport=TRANSPORT, verify=_tls()
    )
    if guarded:
        if TRANSPORT is None:
            web_reach.guard(made, _tls())
        made.event_hooks["request"].append(web_reach.hop)
    return made


class Going(Protocol):
    """A request on its way, as `going_out` gives it: told how it was answered, or that it
    couldn't connect."""

    def answered(self, status: int, retry: str | None = None) -> None: ...

    def failed(self) -> None: ...


class _Unpaced:
    def answered(self, status: int, retry: str | None = None) -> None:
        pass

    def failed(self) -> None:
        pass


UNPACED = _Unpaced()


@asynccontextmanager
async def going_out(url: str, robots: bool = False, paced: bool = True) -> AsyncIterator[Going]:
    """A request to `url` let go out: inside a node's run, by its operations' limits; outside
    one, or not `paced` (JIG's own request for a site's robots.txt), as it is."""
    ctx = RUNNING.get() if paced else None
    try:
        ops = ctx.ops if ctx is not None else None
    except RuntimeError:
        ops = None
    if ops is None:
        yield UNPACED
        return
    async with ops.going_out(url, ctx, robots) as going:
        yield going


@asynccontextmanager
async def failures(url: str, timeout: float, going: Going = UNPACED) -> AsyncIterator[None]:
    """A request's transport errors as `WebError`s in words; a connection that failed or timed
    out told to `going`."""
    where = urlsplit(url).hostname or url
    try:
        yield
    except web_reach.Refused as e:
        raise WebError(e.key, **e.values) from e
    except httpx.TimeoutException as e:
        going.failed()
        raise WebError(
            "{shown} didn't answer within {timeout} s", shown=shown(url), timeout=f"{timeout:g}"
        ) from e
    except httpx.TooManyRedirects as e:
        raise WebError("{shown} redirects too many times", shown=shown(url)) from e
    except (httpx.InvalidURL, httpx.UnsupportedProtocol) as e:
        raise WebError("“{shown}” isn't a web address: {error}", shown=shown(url), error=e) from e
    except httpx.TransportError as e:
        going.failed()
        raise WebError(
            "Can't reach {where} ({type}: {error})", where=where, type=type(e).__name__, error=e
        ) from e


def status_error(method: str, res: httpx.Response, body: bytes = b"") -> WebError:
    """An error status in words, with the start of what the server said."""
    said = " ".join(body[:2000].decode(res.encoding or "utf-8", "replace").split())[:300]
    return WebError(
        f"{method} {shown(str(res.url))} answered {res.status_code} {res.reason_phrase}"
        + (f": {said}" if said else "")
    )


@dataclass
class Answer:
    status: int
    reason: str
    url: str
    headers: dict[str, str]
    body: bytes
    encoding: str

    @property
    def text(self) -> str:
        return self.body.decode(self.encoding, "replace")

    def json(self) -> Any:
        """The body read as JSON, or None when it isn't JSON."""
        start = self.body[:64].lstrip()
        typed = "json" in self.headers.get("content-type", "")
        if not typed and not start.startswith((b"{", b"[")):
            return None
        try:
            return json.loads(self.text)
        except ValueError:
            return None


def header_values(res: httpx.Response) -> dict[str, str]:
    """A response's headers by lower-case name, a repeated one's values joined by commas."""
    return {k: ", ".join(res.headers.get_list(k)) for k in res.headers}


async def request(
    method: str,
    url: str,
    *,
    query: Any = None,
    headers: httpx.Headers | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 30.0,
    follow_redirects: bool = True,
    fail_on_error: bool = True,
    robots: bool = False,
    paced: bool = True,
    guarded: bool = False,
) -> Answer:
    """Send a request and read its answer, up to `MAX_BODY` bytes. `body` is `httpx`'s keyword
    for it (`json`, `data` or `content`). An error status (400 and up) is a `WebError` with
    `fail_on_error`. In a run it goes out as `going_out` lets it, robots.txt followed with
    `robots`; a body isn't carried to another site by a redirect (`kept_home`)."""
    url = address(url)
    max_body = MAX_BODY
    if query not in (None, "", {}) and not isinstance(query, Mapping):
        raise WebError("Query must be an object of names and values")
    async with (
        going_out(url, robots, paced) as going,
        failures(url, timeout, going),
        client(timeout, follow_redirects, guarded=guarded) as c,
    ):
        if body:
            c.event_hooks["response"].append(kept_home(url))
        async with c.stream(
            method, url, params=query or None, headers=headers, **(body or {})
        ) as res:
            going.answered(res.status_code, res.headers.get("retry-after"))
            data = await _read(res, url, max_body)
    if fail_on_error and res.status_code >= 400:
        raise status_error(method, res, bytes(data))
    return Answer(
        status=res.status_code,
        reason=res.reason_phrase,
        url=str(res.url),
        headers=header_values(res),
        body=bytes(data),
        encoding=res.encoding or "utf-8",
    )


def kept_home(url: str) -> Callable[[httpx.Response], Awaitable[None]]:
    """A hook that refuses any redirect to another site for a request with a body, so a send
    asked about for one site can't reach another: a 307 or 308 sends the body again, and
    `httpx` keeps it on a 301, 302 or 303 too for some methods (a GET's, and a PUT's on a 301)
    (docs/architecture/safeguards/what-goes-out.md#sending-through-reading)."""
    host = site_of(urlsplit(url).hostname or "")

    async def hook(res: httpx.Response) -> None:
        if not res.is_redirect or "location" not in res.headers:
            return
        to = urljoin(str(res.url), res.headers["location"])
        there = site_of(urlsplit(to).hostname or "")
        if there != host:
            raise WebError(
                "{shown} sent the request on to {there}, another site: it wasn't followed",
                shown=shown(url),
                there=there,
            )

    return hook


async def _read(res: httpx.Response, url: str, max_body: int) -> bytearray:
    data = bytearray()
    async for chunk in res.aiter_bytes():
        data += chunk
        if len(data) > max_body:
            raise WebError(
                "{shown} gave more than {max_body} MB: save it with Download File",
                shown=shown(url),
                max_body=f"{max_body / 1048576:g}",
            )
    return data


# The most pages followed to reach a file.
MAX_PAGES = 4


@asynccontextmanager
async def stream(
    url: str,
    sent: httpx.Headers | None = None,
    timeout: float = 30.0,
    file: bool = False,
    guarded: bool = False,
) -> AsyncIterator[httpx.Response]:
    """A GET whose answer is read as it comes (`aiter_bytes`), redirects followed; an error
    status is a `WebError`. With `file`, a web page that starts a download in a browser gives
    the file instead, as a browser would: a page's refresh is followed, and when the address
    names a file (blender.org's …/blender-5.2.2-linux-x64.tar.xz/, SourceForge's
    …/foo.zip/download) a link to a file by that name, and it's an error if the page leads to
    none. The node's headers aren't sent to another host on the way. In a run it goes out as
    `going_out` lets it, robots.txt followed for a `file` (Download File) inside a model's call,
    as an agent's reads are; the user's own downloads are theirs. `guarded`, as `client`'s."""
    url = address(url)
    host = httpx.URL(url).host
    wanted = wanted_file(url) if file else None
    seen = {url}
    async with (
        going_out(url, robots=file and CALLING.get() is not None) as going,
        failures(url, timeout, going),
        client(timeout, guarded=guarded) as c,
    ):
        for hop in range(MAX_PAGES + 1):
            async with c.stream("GET", url, headers=sent) as res:
                if hop == 0:
                    going.answered(res.status_code, res.headers.get("retry-after"))
                if res.status_code >= 400:
                    raise status_error("GET", res, await _start(res, 2000))
                attached = "attachment" in res.headers.get("content-disposition", "").lower()
                if not (file and content_type(res) in PAGE_TYPES and not attached):
                    yield res
                    return
                text = (await _start(res, MAX_PAGE)).decode(res.encoding or "utf-8", "replace")
                links = [page_link(text, str(res.url), wanted) if wanted else None]
                links.append(refresh_link(text, res))
                link = next((u for u in links if u and u not in seen), None)
                if link is None or hop == MAX_PAGES:
                    if wanted is None:
                        yield res
                        return
                    raise WebError(
                        "{shown} gave a web page, not {wanted}: open it in a browser to find the "
                        "file's own address",
                        shown=shown(str(res.url)),
                        wanted=wanted,
                    )
            if httpx.URL(link).host != host:
                sent = headers()
            seen.add(link)
            wanted = wanted or wanted_file(link)
            url = link


# The pieces a download is written in (`write`'s).
PIECE = 1024 * 1024


async def write(out: Any, chunk: bytes, digest: Any = None) -> None:
    """A downloaded piece written to the open file `out`, and added to `digest` (a `hashlib`
    hash) when there's one, in a thread so the event loop goes on: a download's pieces, read in
    `PIECE`s. Stopped meanwhile, the write in flight ends before `out` is closed, since closing
    a file waits for a write to it."""
    await asyncio.to_thread(_take, out, chunk, digest)


def _take(out: Any, chunk: bytes, digest: Any) -> None:
    out.write(chunk)
    if digest is not None:
        digest.update(chunk)


async def _start(res: httpx.Response, limit: int) -> bytes:
    """Up to `limit` bytes of an answer."""
    start = b""
    async for chunk in res.aiter_bytes():
        start += chunk
        if len(start) >= limit:
            break
    return start[:limit]
