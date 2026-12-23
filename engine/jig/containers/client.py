"""Docker's Engine API over its Unix socket, with `httpx2`
(docs/editors/containers/access.md#the-api): no Docker SDK and no docker program. Podman answers the
same API on its own socket. A connection pings, reads `/version`, tells Docker from Podman and
refuses an API older than `MIN_API`; requests go to the engine's own API version, unprefixed, since
an old prefix is refused by newer engines."""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from ..messages import Message, msg
from .discovery import DENIED, Socket, find
from .errors import Missing, Refused, Unreachable

# Tests swap in a stand-in API (`httpx.MockTransport`); otherwise the socket's own transport.
TRANSPORT: httpx.AsyncBaseTransport | None = None

# Docker 20.10 and Podman 4 speak 1.41: what JIG reads is all there.
MIN_API = (1, 41)
TIMEOUT = 10.0

NOT_ANSWERING = msg("{path} didn't answer as Docker's API does: {why}")
TOO_OLD = msg("{name} at {path} speaks API {version}, and JIG needs {needed} or newer: update it.")
REFUSED = msg("{name} refused {what}: {why}")
REFUSED_ACTION = msg("{name} refused: {why}")
# What isn't there, by its kind: a sentence each, as translated.
NO_SUCH = {
    "container": msg("There's no container {name}"),
    "image": msg("There's no image {name}"),
    "tag": msg("{name} isn't a tag an image can have"),
    "network": msg("There's no network {name}"),
    "volume": msg("There's no volume {name}"),
    "exec": msg("There's no exec instance {name}"),
}

# Ids and names as Docker takes them in a path: an image's may have / : @ (a registry, a tag, a
# digest), never a .. part.
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/@+-]*$")


@dataclass(frozen=True)
class Daemon:
    """What answers on the socket: `kind` is docker or podman, `name` as it calls itself."""

    socket: Socket
    kind: str
    name: str
    version: str
    api_version: str
    os: str
    arch: str


def api_tuple(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in version.strip().split("."))
    except ValueError:
        return ()


def kind_of(version: Mapping[str, Any]) -> tuple[str, str]:
    """docker or podman, and the name it gives itself, from `/version`: Podman names itself in
    its components or its platform."""
    platform = str((version.get("Platform") or {}).get("Name") or "")
    components = [str(c.get("Name") or "") for c in version.get("Components") or []]
    if any("podman" in n.lower() for n in [platform, *components]):
        return "podman", platform or "Podman"
    return "docker", platform or "Docker"


def no_such(what: str, name: str) -> Message:
    """That there's no `what` (a container, image, network, volume or exec instance) `name`."""
    return Message(NO_SUCH[what], name=name)


def checked(name: str, what: str) -> str:
    """An id or name to put in a path, refused when it isn't one."""
    name = name.strip()
    if not _NAME.match(name) or ".." in name.split("/"):
        raise Missing(no_such(what, name))
    return quote(name, safe="/:@+")


class Api:
    """Requests to one socket, through one client while it's open (`session`)."""

    def __init__(self, socket: Socket, client: httpx.AsyncClient):
        self.socket = socket
        self.client = client
        self.name = "Docker"
        self.version: tuple[int, ...] = ()

    async def get(
        self, url: str, params: Mapping[str, Any] | None = None, what: str = "", name: str = ""
    ) -> Any:
        """The JSON at `url`; `Missing` for a 404 naming `what` and `name`, `Unreachable` for
        anything else that fails."""
        r = await self._request("GET", url, params)
        if r.status_code == 404 and what:
            raise Missing(no_such(what, name))
        if r.status_code >= 400:
            why = _said(r)
            raise Unreachable(Message(REFUSED, name=self.name, what=url, why=why))
        if url.endswith("/_ping"):
            return r.text
        return self._json(r)

    async def head(self, url: str, params: Mapping[str, Any] | None = None) -> int:
        """The status `url` answers a HEAD with."""
        return (await self._request("HEAD", url, params)).status_code

    async def send(
        self,
        method: str,
        url: str,
        params: Mapping[str, Any] | None = None,
        body: Any = None,
        *,
        what: str = "",
        name: str = "",
        missing: Message | None = None,
        conflict: Message | None = None,
        wait: float = 0.0,
    ) -> tuple[bool, Any]:
        """An action (docs/editors/containers/managing.md#errors): whether it changed anything (304,
        already started or stopped, is success that didn't) and the JSON answered, if any.
        `Missing` for a 404 naming `what` and `name`, or as `missing` says; `Refused` for a 409
        as `conflict` says it, and for any other refusal as Docker or Podman says it. `wait` is
        how long the action itself may take, beyond the usual timeout (a stop's grace)."""
        r = await self._request(method, url, params, body, TIMEOUT + wait)
        if r.status_code == 304:
            return False, None
        if r.status_code == 404 and missing is not None:
            raise Missing(missing)
        if r.status_code == 404 and what:
            raise Missing(no_such(what, name))
        if r.status_code == 409 and conflict is not None:
            raise Refused(conflict)
        if r.status_code >= 400:
            raise Refused(Message(REFUSED_ACTION, name=self.name, why=_said(r)))
        if not r.content.strip():
            return True, None
        return True, self._json(r)

    @asynccontextmanager
    async def lines(
        self, url: str, params: Mapping[str, Any], failed: Message, method: str = "POST"
    ) -> AsyncIterator[AsyncIterator[dict[str, Any]]]:
        """A request whose answer is JSON lines as they come (a pull's progress, the event
        stream, a container's stats), as `stream` gives them."""
        async with self.stream(url, params, failed, method) as r:
            yield _json_lines(r)

    @asynccontextmanager
    async def stream(
        self, url: str, params: Mapping[str, Any], failed: Message, method: str = "POST"
    ) -> AsyncIterator[httpx.Response]:
        """A request whose answer is read as it comes (JSON lines, a container's output), with
        no limit on how long it takes; `Refused` as `failed` says when it's refused."""
        path = self.socket.path
        timeout = httpx.Timeout(TIMEOUT, read=None)
        try:
            async with self.client.stream(method, url, params=dict(params), timeout=timeout) as r:
                if r.status_code >= 400:
                    await r.aread()
                    raise Refused(Message(failed.key, **failed.values, why=_said(r)))
                yield r
        except PermissionError as e:
            raise Unreachable(Message(DENIED, path=path)) from e
        except (httpx.HTTPError, OSError) as e:
            why = str(e) or type(e).__name__
            raise Unreachable(Message(NOT_ANSWERING, path=path, why=why)) from e

    @asynccontextmanager
    async def hijack(self, url: str, body: Any, failed: Message) -> AsyncIterator[Any]:
        """A request that takes the connection over, as an exec's start does: asked to upgrade,
        Docker answers 101 and the socket becomes its raw stream both ways, given here as
        httpcore's network stream (`read`, `write`), closed when the block ends. `Missing` for a
        404, `Refused` as `failed` says for any other answer."""
        path = self.socket.path
        headers = {"Connection": "Upgrade", "Upgrade": "tcp"}
        timeout = httpx.Timeout(TIMEOUT, read=None)
        async with AsyncExitStack() as stack:
            try:
                r = await stack.enter_async_context(
                    self.client.stream("POST", url, json=body, headers=headers, timeout=timeout)
                )
            except PermissionError as e:
                raise Unreachable(Message(DENIED, path=path)) from e
            except (httpx.HTTPError, OSError) as e:
                why = str(e) or type(e).__name__
                raise Unreachable(Message(NOT_ANSWERING, path=path, why=why)) from e
            stream = r.extensions.get("network_stream") if r.status_code == 101 else None
            if stream is None:
                await r.aread()
                if r.status_code == 404:
                    raise Missing(Message(failed.key, **failed.values, why=_said(r)))
                raise Refused(Message(failed.key, **failed.values, why=_said(r)))
            stack.push_async_callback(_closed, stream)
            yield stream

    async def _request(
        self,
        method: str,
        url: str,
        params: Mapping[str, Any] | None = None,
        body: Any = None,
        timeout: float = TIMEOUT,
    ) -> httpx.Response:
        path = self.socket.path
        try:
            return await self.client.request(
                method, url, params=dict(params or {}), json=body, timeout=timeout
            )
        except PermissionError as e:
            raise Unreachable(Message(DENIED, path=path)) from e
        except (httpx.HTTPError, OSError) as e:
            why = str(e) or type(e).__name__
            raise Unreachable(Message(NOT_ANSWERING, path=path, why=why)) from e

    def _json(self, r: httpx.Response) -> Any:
        try:
            return r.json()
        except ValueError as e:
            raise Unreachable(Message(NOT_ANSWERING, path=self.socket.path, why="not JSON")) from e


async def _json_lines(r: httpx.Response) -> AsyncIterator[dict[str, Any]]:
    """Each line of JSON an answer streams; a line that isn't an object is passed over."""
    async for line in r.aiter_lines():
        try:
            doc = json.loads(line)
        except ValueError:
            continue
        if isinstance(doc, dict):
            yield doc


async def _closed(stream: Any) -> None:
    with suppress(Exception):  # gone already: the daemon closed it
        await stream.aclose()


def _said(r: httpx.Response) -> str:
    try:
        return str(r.json().get("message") or r.status_code)
    except (ValueError, AttributeError):
        return r.text.strip()[:200] or str(r.status_code)


@asynccontextmanager
async def session(environ: Mapping[str, str]) -> AsyncIterator[tuple[Api, Daemon]]:
    """The socket found, pinged and its version checked, and an `Api` over it for the block."""
    socket = find(environ)
    transport = TRANSPORT or httpx.AsyncHTTPTransport(uds=socket.path)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://docker", timeout=TIMEOUT
    ) as client:
        api = Api(socket, client)
        await api.get("/_ping")
        version = await api.get("/version")
        if not isinstance(version, dict):
            raise Unreachable(Message(NOT_ANSWERING, path=socket.path, why="no version"))
        kind, name = kind_of(version)
        api.name = name
        daemon = Daemon(
            socket,
            kind,
            name,
            str(version.get("Version") or ""),
            str(version.get("ApiVersion") or ""),
            str(version.get("Os") or ""),
            str(version.get("Arch") or ""),
        )
        api.version = api_tuple(daemon.api_version)
        if api.version < MIN_API:
            raise Unreachable(
                Message(
                    TOO_OLD,
                    name=name,
                    path=socket.path,
                    version=daemon.api_version or "?",
                    needed=".".join(map(str, MIN_API)),
                )
            )
        yield api, daemon
