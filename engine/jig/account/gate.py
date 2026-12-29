"""The check that a request or WebSocket comes from a browser signed in, or a script with a
token, in the middleware after `access.py`'s (docs/architecture/sign-in/sessions.md#sessions). The
editor's pages, the account's state, setup, sign-in, health and the sign-in screen's background
are open; every other `/api` path needs a session or a token, or setup first while there's no
account, and the account's own a session; `/mcp`, JIG's MCP server, a token. A session is its
cookie and its page's key together (`page_key.py`); the cookie alone reads only pictures. A
session's WebSockets close, with code 4401, when it ends, and a token's when it's revoked."""

from __future__ import annotations

import asyncio
import json
import math
import re
from collections.abc import Callable, Mapping
from functools import partial
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import Any

from starlette.requests import HTTPConnection

from .. import access
from ..context import HELD
from ..rendering.passes import Pass, Passes
from . import page_key
from .account import Account
from .sessions import Session, Sessions
from .throttle import OpenAsks, TokenTries
from .tokens import Token, Tokens

# Open without a session: (method, path).
OPEN = frozenset(
    {
        ("GET", "/api/account"),
        ("GET", "/api/health"),
        # The sign-in screen's background, which shows before signing in, and only it
        # (`sign_in_screen.py`).
        ("GET", "/api/sign-in/background"),
        ("GET", "/api/sign-in/background/picture"),
        # The first-start notice, which shows before setup and signing in (`notice.py`).
        ("GET", "/api/notice"),
        ("POST", "/api/account/sign-in"),
        ("POST", "/api/account/setup/code"),
        ("POST", "/api/account/setup/authenticator"),
        ("POST", "/api/account/setup"),
        # OAuth's callback, let in by the `state` it carries (`api/accounts.py`).
        ("GET", "/api/accounts/oauth/callback"),
        # An MCP server's, likewise (`api/mcp.py`).
        ("GET", "/api/mcp/oauth/callback"),
    }
)
# Open without a session only until the account is set up: answering the notice, which shows
# before setup, and after it is answered only signed in.
BEFORE_SETUP = frozenset({("POST", "/api/notice")})
SIGNED_OUT = 4401
# What a WebSocket closes with when it's refused for a while (`TRY_LATER` is the standard's own
# "try again later"), which the editor retries rather than signing out.
TRY_LATER = 1013
# A session's cookie, by port (`cookie_name`).
COOKIE_PREFIX = "jig_session_"
# The account's own paths, which a token doesn't reach (but `OPEN`'s).
ACCOUNT = "/api/account/"
# JIG's MCP server (`mcp/offer.py`), which only a token reaches, not a session.
MCP = "/mcp"
# What the print page's pass reads: only what a page draws, its job, the layouts, themes and
# fonts, and its pictures, by reference, from a file or a site's published ones; a file
# `own_files.py` keeps out of JIG's own (`HELD`)
# (docs/editors/layout-editor/running-and-rendering.md#rendering).
PRINTS = tuple(
    re.compile(p)
    for p in (
        r"/api/print",
        r"/api/layouts(?:/[^/]+)?",
        r"/api/themes",
        r"/api/fonts(?:/[^/]+/files/[^/]+)?",
        r"/api/images/[0-9a-f]{16}",
        r"/api/files/raw",
        r"/api/site-assets/[0-9a-f]{16}\.[a-z]+",
    )
)


def printed(path: str) -> bool:
    """Whether the print page's pass may read `path`."""
    return any(p.fullmatch(path) for p in PRINTS)


def turned_on(environ: Mapping[str, str]) -> bool:
    """Sign-in is on unless `JIG_AUTHENTICATION` is 0, read at start from the system's
    environment alone (docs/architecture/sign-in/account.md#turning-it-off)."""
    return environ.get("JIG_AUTHENTICATION", "").strip().lower() not in ("0", "false", "no", "off")


def cookie_name(scope: Any) -> str:
    """Per port, as cookies don't tell ports apart: two engines on one machine don't sign each
    other out."""
    server = scope.get("server") or ("", 0)
    return f"{COOKIE_PREFIX}{server[1] or 0}"


def secure(scope: Any) -> bool:
    """Whether the browser reached JIG over HTTPS, a trusted proxy in front of it included
    (`access.proxied` sets the scheme from its `X-Forwarded-Proto`)."""
    return scope.get("scheme") in ("https", "wss")


def token(scope: Any) -> str:
    headers = dict(scope.get("headers") or [])
    cookies = SimpleCookie()
    try:
        cookies.load(headers.get(b"cookie", b"").decode("latin-1"))
    except CookieError:
        return ""
    morsel = cookies.get(cookie_name(scope))
    return morsel.value if morsel else ""


def bearer(scope: Any) -> str:
    """The token in `Authorization: Bearer …`, or empty."""
    headers = dict(scope.get("headers") or [])
    scheme, _, value = headers.get(b"authorization", b"").decode("latin-1").strip().partition(" ")
    return value.strip() if scheme.lower() == "bearer" else ""


def session_of(conn: HTTPConnection) -> Session | None:
    return conn.scope.get("state", {}).get("session")


def cookie_session_of(conn: HTTPConnection) -> Session | None:
    """The session a request's cookie names, with its page's key or without: the one a sign-in
    from that browser ends."""
    return conn.scope.get("state", {}).get("cookie_session")


def token_of(conn: HTTPConnection) -> Token | None:
    return conn.scope.get("state", {}).get("token")


def print_pass_of(conn: HTTPConnection) -> Pass | None:
    """The print page's one-time pass the request came with (docs/editors/layout-editor/README.md#
    rendering), when it came with one rather than a session."""
    return conn.scope.get("state", {}).get("print_pass")


def signed_in(conn: HTTPConnection) -> bool:
    """Signed in, or sign-in turned off."""
    return bool(conn.scope.get("state", {}).get("signed_in"))


class Gate:
    def __init__(
        self,
        account: Account,
        sessions: Sessions,
        tokens: Tokens,
        on: bool,
        passes: Passes | None = None,
        token_tries: TokenTries | None = None,
        plain: Callable[[str], None] = lambda _: None,
        open_asks: OpenAsks | None = None,
        files: Path | None = None,
    ):
        self.account = account
        self.sessions = sessions
        self.tokens = tokens
        self.on = on
        # The files folder, the only one the cookie alone reads pictures from.
        self.files = files
        # The print page's passes, which let in what reads, for one render.
        self.passes = passes or Passes()
        # Wrong API tokens, by address (docs/architecture/safeguards/automated-attacks.md#sign-in).
        self.token_tries = token_tries or TokenTries()
        # Signed-out requests to `OPEN`, by address (#open-without-a-session).
        self.open_asks = open_asks or OpenAsks()
        # Told, once, of the first request from another machine over plain HTTP (#https).
        self.plain = plain
        self.told_plain = False

    def middleware(self, inner):
        async def asgi(scope, receive, send):
            if scope["type"] not in ("http", "websocket"):
                return await inner(scope, receive, send)
            path = scope.get("path", "")
            if path != "/api" and not path.startswith("/api/") and path != MCP:
                return await inner(scope, receive, send)  # the editor's pages hold no data
            if scope["type"] == "websocket":
                send = page_key.accepting(scope, send)
            state = scope.setdefault("state", {})
            client = (scope.get("client") or ("", 0))[0] or ""
            if not self.told_plain and access.unencrypted(scope):
                self.told_plain = True
                self.plain(client)
            # First, so a reset on disk (`jig reset-password`) has ended the sessions before
            # this one is looked for.
            setup = self.on and self.account.needs_setup()
            cookie = token(scope)
            found = self.sessions.find(cookie) if self.on else None
            # The cookie and the page's key together: the cookie alone reads only pictures.
            whole = found is not None and self.sessions.paired(found, page_key.key_of(scope))
            session = found if whole else None
            # `/mcp` goes by its token alone, whatever cookie comes with it.
            sent = bearer(scope) if self.on and (session is None or path == MCP) else ""
            # A wrong token from an address that sent too many is refused before it's counted, so
            # a scan stops there; a right one is let in from it all the same.
            api_token = self.tokens.find(sent) if sent else None
            if sent and api_token is None:
                if wait := self.token_tries.refusal(client):
                    why = "Too many wrong API tokens from here: try again later"
                    return await _refuse(scope, receive, send, 429, why, False, math.ceil(wait))
                self.token_tries.failed(client)
            method = scope.get("method", "GET") if scope["type"] == "http" else "WEBSOCKET"
            # The print page's pass, in place of a session: for what reads, and only while its
            # render lasts.
            printing = self.passes.find(cookie) if found is None and not sent else None
            state["session"] = session
            state["cookie_session"] = found
            state["token"] = api_token
            state["print_pass"] = printing
            reads = printing is not None and method in ("GET", "HEAD") and printed(path)
            query = scope.get("query_string", b"")
            alone = found is not None and not whole
            shown = alone and page_key.picture(method, path, query, self.files)
            signed = session is not None or api_token is not None or reads or shown
            state["signed_in"] = not self.on or signed
            if (method, path) in OPEN or (setup and (method, path) in BEFORE_SETUP):
                asked = self.on and not signed and method in ("GET", "HEAD")
                if asked and (wait := self.open_asks.refusal(client)):
                    why = "Too many requests from here: try again in a minute"
                    return await _refuse(scope, receive, send, 429, why, False, math.ceil(wait))
                return await inner(scope, receive, send)
            if not self.on:
                return await inner(scope, receive, send)
            if shown and api_token is None and not setup:
                return await _held("picture", inner, scope, receive, send)
            if printing is not None and session is None and api_token is None and not setup:
                if not reads:
                    why = "The print page only reads what it draws"
                    return await _refuse(scope, receive, send, 403, why, False)
                return await _held("print", inner, scope, receive, send)
            if (session is None and api_token is None) or setup:
                why = (
                    "Set up JIG's account first"
                    if setup
                    else "That token isn't one of JIG's, or was revoked"
                    if sent
                    else "Sign in to JIG"
                )
                return await _refuse(scope, receive, send, 401, why, setup)
            if path == MCP and api_token is None:
                why = "JIG's MCP server takes an API token, sent as Authorization: Bearer"
                return await _refuse(scope, receive, send, 401, why, False)
            if api_token is not None and path.startswith(ACCOUNT):
                why = "A token can't change the account: sign in to JIG"
                return await _refuse(scope, receive, send, 403, why, False)
            if scope["type"] == "websocket":
                if session is not None:
                    watch = partial(self.sessions.watch, session.id)
                else:
                    assert api_token is not None  # one or the other, above
                    watch = partial(self.tokens.watch, api_token.id)
                socket = partial(self._socket, watch, inner)
                if session is None:
                    return await _held("token", socket, scope, receive, send)
                return await socket(scope, receive, send)
            if session is None:
                return await _held("token", inner, scope, receive, send)
            return await inner(scope, receive, send)

        return asgi

    async def _socket(
        self, watch: Callable[[Callable[[], None]], Callable[[], None]], inner, scope, receive, send
    ):
        """A WebSocket that closes when its session ends, or its token is revoked."""
        loop = asyncio.get_running_loop()
        ended = asyncio.Event()
        closed = False

        def end() -> None:
            loop.call_soon_threadsafe(ended.set)

        stop = watch(end)

        async def close() -> dict:
            nonlocal closed
            if not closed:
                closed = True
                await send({"type": "websocket.close", "code": SIGNED_OUT, "reason": "signed out"})
            return {"type": "websocket.disconnect", "code": SIGNED_OUT}

        async def receiving() -> dict:
            if ended.is_set():
                return await close()
            message = asyncio.ensure_future(receive())
            end = asyncio.ensure_future(ended.wait())
            try:
                done, _ = await asyncio.wait({message, end}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                # Cancelled too when the handler stops listening (a socket whose sending side
                # ended): left running, the two would be destroyed pending.
                for waiting in (message, end):
                    if not waiting.done():
                        waiting.cancel()
            if message in done:
                return message.result()
            return await close()

        async def sending(message: dict) -> None:
            if not closed:  # after it closed, the handler is on its way out
                await send(message)

        try:
            await inner(scope, receiving, sending)
        finally:
            stop()


async def _held(who: str, inner, *args) -> None:
    """A request answered as one kept out of JIG's own files: a token's or the print page's
    (`context.HELD`, docs/architecture/sign-in/account.md#operations)."""
    held = HELD.set(who)
    try:
        return await inner(*args)
    finally:
        HELD.reset(held)


async def _refuse(
    scope, receive, send, status: int, why: str, setup: bool, retry_after: int = 0
) -> None:
    if scope["type"] == "websocket":
        await receive()  # websocket.connect
        # Accepted first: closed before, a browser sees only a failed handshake, not the code
        # that sends the editor to sign-in.
        await send({"type": "websocket.accept"})
        code = TRY_LATER if status == 429 else SIGNED_OUT
        await send({"type": "websocket.close", "code": code, "reason": why})
        return
    answer = {"detail": why, "signed_in": status != 401, "setup": setup}
    body = json.dumps(answer).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                *([(b"retry-after", str(retry_after).encode())] if retry_after else []),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
