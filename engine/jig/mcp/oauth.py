"""MCP's own sign-in (docs/ai/mcp/signing-in.md): OAuth 2.1 for a server at an address that asks
for it, through the SDK's `OAuthClientProvider`, which finds the server's metadata (RFC 9728, then
its authorization server's, RFC 8414), registers JIG as a client (RFC 7591) unless the user gave
their own, and signs in with PKCE.

- **Signing in** (`SignIns`): Sign In sends the server a request without a token; its refusal
  starts the provider's flow in a task of its own, which stops at the consent page's address.
  That address goes back to the window, and the flow waits, by the `state` in it, for the
  browser to come back to `CALLBACK` with the code, for ten minutes. What it leaves is a
  `Grant`, kept only once it has tokens.
- **Kept** (`Grants`): each server's grant, its tokens, its client and the metadata found, sealed
  in `settings.json` under `mcp_tokens` as accounts' refresh tokens are.
- **Used** (`Held`): a session's requests carry the access token, renewed from the refresh token
  as it runs out; one the server refuses ends in `NeedsSignIn`, never a page to consent on."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
from mcp.client.auth import OAuthClientProvider, OAuthFlowError
from mcp.shared.auth import (
    AuthorizationCodeResult,
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthMetadata,
    OAuthToken,
    ProtectedResourceMetadata,
)
from mcp.shared.auth_utils import calculate_token_expiry
from pydantic import AnyUrl, BaseModel, ValidationError

from ..counted import Counted
from ..sealed import Sealed, Sealing
from ..version import VERSION
from . import sessions
from .servers import GRANTS
from .sessions import CONNECT, READ, McpError, NeedsSignIn

CALLBACK = "/api/mcp/oauth/callback"
# How long a sign-in waits for the user to agree.
PENDING_FOR = 600.0
FIELD = GRANTS


class Grant(BaseModel):
    """What signing in to a server leaves."""

    tokens: OAuthToken | None = None
    # When the access token runs out, in seconds since the epoch, which the SDK doesn't keep.
    expires_at: float | None = None
    client: OAuthClientInformationFull | None = None
    # Where the browser came back to, which a client registered here names.
    redirect: str = ""
    # The user's own client: its secret is filled in from its variable as it's used, never kept.
    own: bool = False
    metadata: OAuthMetadata | None = None
    resource: ProtectedResourceMetadata | None = None
    # The address signed in to, its variables filled in: the token goes nowhere else.
    url: str = ""


class Grants:
    def __init__(self, sealed: Sealed):
        self.sealed = sealed

    @classmethod
    def at(cls, file: Any, sealer: Sealing) -> Grants:
        return cls(Sealed(file, FIELD, "mcp", sealer))

    def get(self, id: str) -> Grant | None:
        text = self.sealed.get(id)
        if text is None:
            return None
        try:
            return Grant.model_validate_json(text)
        except ValidationError:
            return None  # written by a later JIG, or by hand

    def put(self, id: str, grant: Grant) -> None:
        self.sealed.set(id, grant.model_dump_json(exclude_none=True))

    def signed_in(self, id: str) -> bool:
        return self.sealed.has(id)

    def locked(self, id: str) -> bool:
        return self.sealed.locked(id)

    def drop(self, id: str) -> None:
        self.sealed.drop(id)

    def reseal(self, old: bytes, new: bytes) -> None:
        self.sealed.reseal(old, new)


def client_metadata(redirect: str) -> OAuthClientMetadata:
    """JIG as a client registers itself: a public one, with PKCE."""
    return OAuthClientMetadata(
        client_name="JIG",
        software_id="jig",
        software_version=VERSION,
        redirect_uris=[AnyUrl(redirect)],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
    )


def own_client(client_id: str, secret: str, redirect: str) -> OAuthClientInformationFull:
    """The user's own client, registered by them with this address among its redirects."""
    return OAuthClientInformationFull(
        client_id=client_id,
        client_secret=secret or None,
        redirect_uris=[AnyUrl(redirect)],
        token_endpoint_auth_method="client_secret_post" if secret else "none",
    )


class Store:
    """The SDK's token storage over a grant, in memory, `saved` told of each change."""

    def __init__(self, grant: Grant, saved: Callable[[Grant], None] | None = None):
        self.grant = grant
        self.saved = saved

    def _set(self, **changes: Any) -> None:
        self.grant = self.grant.model_copy(update=changes)
        if self.saved is not None:
            self.saved(self.grant)

    async def get_tokens(self) -> OAuthToken | None:
        return self.grant.tokens

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._set(tokens=tokens, expires_at=calculate_token_expiry(tokens.expires_in))

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        return self.grant.client

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self._set(client=client_info)


def _filled(grant: Grant, secret: str) -> Grant:
    """The user's own client given its secret, for as long as it's used."""
    if not grant.own or grant.client is None:
        return grant
    client = grant.client.model_copy(update={"client_secret": secret or None})
    return grant.model_copy(update={"client": client})


def _kept(grant: Grant) -> Grant:
    """As it's saved: the user's own client without its secret."""
    if not grant.own or grant.client is None:
        return grant
    return grant.model_copy(
        update={"client": grant.client.model_copy(update={"client_secret": None})}
    )


def _seeded(provider: OAuthClientProvider, grant: Grant) -> None:
    """What was found as the user signed in, so a refresh goes to the right token endpoint."""
    provider.context.oauth_metadata = grant.metadata
    provider.context.protected_resource_metadata = grant.resource
    if grant.resource and grant.resource.authorization_servers:
        provider.context.auth_server_url = str(grant.resource.authorization_servers[0])


class Held(OAuthClientProvider):
    """A session's: the grant's token on every request, renewed as it runs out; never asks."""

    def __init__(self, url: str, grant: Grant, secret: str, saved: Callable[[Grant], None]):
        store = Store(_filled(grant, secret), lambda g: saved(_kept(g)))
        super().__init__(url, client_metadata(grant.redirect or url), store)
        _seeded(self, grant)
        self.renewing = False

    async def _initialize(self) -> None:
        await super()._initialize()
        assert isinstance(self.context.storage, Store)
        self.context.token_expiry_time = self.context.storage.grant.expires_at

    async def _perform_authorization(self) -> httpx.Request:
        """Refused: the refresh token tried once (the SDK would ask the user at once), then
        never a page to consent on."""
        if self.context.can_refresh_token() and not self.renewing:
            self.renewing = True
            return await self._refresh_token()
        raise NeedsSignIn(
            "The server asks JIG to sign in again: Sign In on its card in "
            "Preferences › Connections › MCP"
        )


# The protocol a sign-in's request speaks: the last whose `initialize` is a plain request, which
# every server answers (a later one's needs an envelope the SDK's client makes), and late enough
# that the SDK names the resource it signs in for (RFC 8707).
PROTOCOL = "2025-11-25"
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 0,
    "method": "initialize",
    "params": {
        "protocolVersion": PROTOCOL,
        "capabilities": {},
        "clientInfo": {"name": "JIG", "version": VERSION},
    },
}


async def _knock(url: str, headers: dict[str, str], auth: httpx.Auth) -> httpx.Response:
    """A request to the server, which signs in if it's refused: its answer, read no further. A
    session it opens is closed."""
    timeout = httpx.Timeout(CONNECT, read=READ)
    sent = {
        "accept": "application/json, text/event-stream",
        "mcp-protocol-version": PROTOCOL,
    }
    async with Counted(
        headers=sessions.marked(headers), timeout=timeout, transport=sessions.TRANSPORT, auth=auth
    ) as http:
        async with http.stream("POST", url, json=INITIALIZE, headers=sent) as res:
            session = res.headers.get("mcp-session-id")
        if session:
            with contextlib.suppress(httpx.HTTPError):
                await http.delete(url, headers={**sent, "mcp-session-id": session})
    if res.status_code in (401, 403):
        raise McpError(
            "The server still refused JIG: {status} {reason}",
            status=res.status_code,
            reason=res.reason_phrase,
        )
    return res


def _said(e: BaseException, url: str) -> McpError:
    if isinstance(e, McpError):
        return e
    if isinstance(e, OAuthFlowError):
        return McpError("Signing in failed: {error}", error=str(e))
    if isinstance(e, httpx.HTTPError | httpx.InvalidURL):
        return McpError("Can't reach {url} ({error})", url=url, error=type(e).__name__)
    if isinstance(e, TimeoutError):
        return McpError("Nobody came back from the sign-in page within ten minutes")
    return McpError("Signing in failed: {error}", error=str(e) or type(e).__name__)


@dataclass
class Flow:
    """A sign-in waiting for the browser to come back."""

    server: str
    url: str
    store: Store
    provider: OAuthClientProvider
    code: asyncio.Future[AuthorizationCodeResult]
    task: asyncio.Task[httpx.Response] | None = None
    made: float = 0.0
    secret: str = ""


class SignIns:
    """The sign-ins waiting for the user's consent, by `state`."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.pending: dict[str, Flow] = {}

    async def begin(
        self, server: str, url: str, headers: dict[str, str], seed: Grant, secret: str = ""
    ) -> str | None:
        """The consent page's address for `server` at `url`, coming back to `seed.redirect`;
        None when the server lets JIG in without signing in."""
        self._expire()
        self.cancel(server)
        loop = asyncio.get_running_loop()
        address: asyncio.Future[str] = loop.create_future()
        code: asyncio.Future[AuthorizationCodeResult] = loop.create_future()
        store = Store(_filled(seed, secret))

        async def redirected(to: str) -> None:
            state = (parse_qs(urlsplit(to).query).get("state") or [""])[0]
            self.pending[state] = flow
            address.set_result(to)

        async def came_back() -> AuthorizationCodeResult:
            return await asyncio.wait_for(asyncio.shield(code), PENDING_FOR)

        provider = OAuthClientProvider(
            url, client_metadata(seed.redirect), store, redirected, came_back
        )
        flow = Flow(server, url, store, provider, code, made=self.clock(), secret=secret)
        flow.task = asyncio.create_task(_knock(url, headers, provider))
        # Read, so one nobody finished isn't reported as never retrieved.
        flow.task.add_done_callback(lambda t: t.cancelled() or t.exception())
        await asyncio.wait(
            {address, flow.task}, timeout=CONNECT, return_when=asyncio.FIRST_COMPLETED
        )
        if address.done():
            return address.result()
        if flow.task.done():
            if e := flow.task.exception():
                raise _said(e, url) from e
            res = flow.task.result()
            if res.is_error or res.is_redirect:
                raise McpError(
                    "The server answered {status} {reason}",
                    status=res.status_code,
                    reason=res.reason_phrase,
                )
            return None
        flow.task.cancel()
        raise McpError("The server didn't answer within {seconds} seconds", seconds=int(CONNECT))

    def take(self, state: str) -> Flow | None:
        """The sign-in `state` names, once: None when it's unknown or too old."""
        self._expire()
        return self.pending.pop(state, None) if state else None

    async def finish(
        self, flow: Flow, code: str, state: str, iss: str = "", error: str = ""
    ) -> Grant:
        """The code the browser brought back turned into tokens: the grant to keep."""
        if error:
            flow.code.set_exception(McpError("The server said: {error}", error=error))
        else:
            flow.code.set_result(AuthorizationCodeResult(code=code, state=state, iss=iss or None))
        assert flow.task is not None
        try:
            await asyncio.wait_for(asyncio.shield(flow.task), CONNECT + READ)
        except Exception as e:
            raise _said(e, flow.url) from e
        grant = flow.store.grant
        if grant.tokens is None:
            raise McpError("The server gave JIG no token")
        context = flow.provider.context
        found = {
            "metadata": context.oauth_metadata,
            "resource": context.protected_resource_metadata,
        }
        return _kept(grant.model_copy(update={**found, "url": flow.url}))

    def cancel(self, server: str) -> None:
        """The server's sign-ins waiting, dropped: its address or client changed, or it's gone,
        so what the browser brings back isn't for it."""
        for state, flow in list(self.pending.items()):
            if flow.server == server:
                self._drop(state)

    def clear(self) -> None:
        for state in list(self.pending):
            self._drop(state)

    def _drop(self, state: str) -> None:
        flow = self.pending.pop(state, None)
        if flow is not None and flow.task is not None:
            flow.task.cancel()

    def _expire(self) -> None:
        now = self.clock()
        for state, flow in list(self.pending.items()):
            if now - flow.made > PENDING_FOR:
                self._drop(state)
