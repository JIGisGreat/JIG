"""The account's part of the security log (docs/architecture/safeguards/automated-attacks.md#the-
security-log): reading it, `GET /api/account/security-log`, which a token can't reach as it can't
any of the account's; and what a sign-in notes, a browser not seen before told of in the tray
too. Registered by `account.add`. No node or operation writes, changes or clears the log."""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from ..account import browsers
from ..account.browsers import Browsers, browser_name
from ..account.gate import secure
from .common import Engine

# How long the browser keeps its cookie: browsers' longest, as a session's.
COOKIE_AGE = 400 * 24 * 3600


def add(app: FastAPI, e: Engine) -> Callable[[Request, Response, bool], Awaitable[None]]:
    """Registers the log's endpoint; gives what a sign-in calls once it's let in: `True` for a
    sign-in, which is noted, `False` for setup's, whose browser is simply known from then on."""
    known = Browsers(e.paths.browsers)
    security = e.ops.security

    @app.get("/api/account/security-log")
    def security_log() -> dict:
        return {"entries": security.read()}

    async def signed_in(request: Request, response: Response, note: bool) -> None:
        name = browsers.cookie_name(request.scope)
        # Only a browser is kept: the page's sign-in, which comes with its tab's header
        # (`clientHeaders`) or a browser cookie. A script's, through the API, is no browser: kept,
        # it would be a new one each time and push real ones out. It's told of all the same, as
        # anything that signs in without a browser cookie JIG knows is: scripts use tokens, so
        # one signing in is someone with the password and a code.
        is_browser = "x-jig-client" in request.headers or name in request.cookies
        new = True
        if is_browser:
            cookie, new = known.signed_in(request.cookies.get(name, ""))
            response.set_cookie(
                name,
                cookie,
                max_age=COOKIE_AGE,
                path="/",
                secure=secure(request.scope),
                httponly=True,
                samesite="strict",
            )
        if not note:
            return
        where = request.client.host if request.client else ""
        browser = browser_name(request.headers.get("user-agent", ""))
        place = where or "an unknown address"
        security.note(
            "signed_in", f"Signed in, from {place}", address=where or None, browser=browser
        )
        if not new:
            return
        security.note(
            "new_browser",
            f"Signed in from a browser not seen before: {browser}, from {place}"
            if is_browser
            else f"Signed in from a script, without a browser: {browser}, from {place}",
            "warning",
            address=where or None,
            browser=browser,
        )
        # A notification can't stop a sign-in: one the tray can't take is in the log all the same.
        with contextlib.suppress(Exception):
            await e.ops.notify(
                "Signed in from a new browser",
                f"{browser}, from {place}. If it wasn't you, sign it out in Preferences › "
                "Account and change the password.",
                icon="lucide:shield-alert",
            )

    return signed_in
