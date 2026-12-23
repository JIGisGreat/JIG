"""Endpoints: the account's state, setup, signing in and out, unlocking and sessions
(docs/architecture/sign-in/README.md); its changes and API tokens are `account_changes.py`'s,
sharing the throttle. Not adapters over `Operations`: the account is the user's alone, so no node or
`ctx.ops` reaches it (docs/architecture/operations/how-it-works.md#the-exceptions)."""

from __future__ import annotations

import asyncio
import math
import secrets
from collections.abc import Awaitable, Callable
from typing import Literal, TypeVar

from fastapi import FastAPI, Request, Response
from fastapi import HTTPException as APIError
from pydantic import BaseModel

from .. import access
from ..account import AccountError, Refused, Throttle, Wrong, gate, key_file
from ..account.browsers import browser_name
from ..visitors import WIDE, visitor
from . import account_changes, account_security, limits, start_over
from .common import Engine

# How long the browser keeps the cookie: browsers' longest. The session itself ends after 30
# days unused (sessions.py).
COOKIE_AGE = 400 * 24 * 3600

UNKNOWN_SETUP_CODE = "That isn't the setup code: it's in JIG's log, written when the engine started"

T = TypeVar("T")


class SetupCode(BaseModel):
    # The code from the engine's log.
    setup_code: str


class SetupAuthenticator(SetupCode):
    username: str
    password: str


class SetupFinish(SetupCode):
    # The code from the authenticator app, confirming it was added.
    code: str


class SignIn(BaseModel):
    username: str
    password: str
    # From the authenticator, or a recovery code.
    code: str


class Password(BaseModel):
    password: str


class Confirming(BaseModel):
    # The password and a code again, for what a session taken mustn't do with no more.
    password: str = ""
    code: str = ""


class Everywhere(Confirming):
    # Whether the API tokens are revoked too, as after a session that was taken.
    revoke_tokens: bool = False
    # Every other browser, this one staying signed in: confirmed by the password and a code,
    # as the account's other changes are, so a browser left signed in can't shut the user out.
    keep_this: bool = False


def address(request: Request) -> str:
    return request.client.host if request.client else ""


def _duration(seconds: int) -> str:
    if seconds >= 3600:
        hours = math.ceil(seconds / 3600)
        return f"{hours} hour{'s' if hours != 1 else ''}"
    if seconds >= 60:
        minutes = math.ceil(seconds / 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    return f"{seconds} second{'s' if seconds != 1 else ''}"


def add(app: FastAPI, e: Engine) -> None:
    account = e.account
    setup_code = e.setup_code
    sessions = e.sessions
    log = e.log
    security = e.ops.security

    def blocked(where: str) -> None:
        security.note(
            "blocked",
            f"Too many wrong tries from {where}: refused for six hours, or until JIG restarts",
            "warning",
            event="account.blocked",
            address=where,
        )

    def wrong(where: str, count: int) -> None:
        security.note(
            "wrong_tries",
            f"{count} wrong tries from {where} within an hour: each next one waits longer",
            "warning",
            address=where,
        )

    def flood(count: int, day: bool) -> None:
        within = "a day" if day else "an hour"
        security.note(
            "many_wrong_tries",
            f"{count} wrong tries from every address together within {within}: addresses that "
            "haven't signed in before take turns",
            "warning",
        )

    # Setup, sign-in, unlocking and the account's changes (`account_changes`) share their wrong
    # tries. An address a session was made from has signed in before, so doesn't take turns
    # while a flood's tries are waited on.
    def known(where: str) -> bool:
        return any(visitor(s["address"], WIDE) == where for s in sessions.list())

    tries = Throttle(on_block=blocked, known=known, on_wrong=wrong, on_flood=flood)
    browser_known = account_security.add(app, e)
    # An id for this start: after a new one, the editor shows the locked bar put off (Later).
    start = secrets.token_hex(8)

    @app.get("/api/account")
    def state(request: Request) -> dict:
        signed_in = gate.signed_in(request)
        return {
            "setup": account.needs_setup(),
            # Setup is for a new authenticator only: `jig reset-password --authenticator` removed
            # the account's, so its page asks for that rather than for a new account.
            "authenticator_removed": account.exists and account.needs_setup(),
            "signed_in": signed_in,
            "username": account.username if signed_in else None,
            # Whether the secrets are open now, and a proxy JIG doesn't believe that sent its
            # headers (docs/architecture/sign-in/signing-in.md#wrong-tries): signed in only.
            "locked": account.locked if signed_in else None,
            "untrusted_proxy": getattr(request.app.state, "untrusted_proxy", None)
            if signed_in
            else None,
            "authentication": e.authentication,
            "start": start,
            # Whether the key file unlocks the secrets at start, for Preferences to say what
            # that trades; signed in only.
            "key_file": signed_in and key_file.named(e.ops.environment.inherited) is not None,
            # Whether Delete Everything asks for the authenticator's code, not the words typed.
            "confirm_with_code": start_over.asks_code(e),
            # Reached from another machine over plain HTTP: the sign-in page and the window say so
            # (docs/architecture/safeguards/automated-attacks.md#https).
            "plain_http": access.unencrypted(request.scope),
        }

    def start_session(request: Request, response: Response) -> str:
        """Sign this browser in: a new session, its token in the cookie, and its page's key, which
        the page keeps and sends (`page_key.py`). One it had ends."""
        if old := gate.cookie_session_of(request):
            sessions.end(old.id)
        token, key, _ = sessions.start(request.headers.get("user-agent", ""), address(request))
        response.set_cookie(
            gate.cookie_name(request.scope),
            token,
            max_age=COOKIE_AGE,
            path="/",
            secure=gate.secure(request.scope),
            httponly=True,
            samesite="strict",
        )
        return key

    def end_cookie(request: Request, response: Response) -> None:
        response.delete_cookie(
            gate.cookie_name(request.scope),
            path="/",
            secure=gate.secure(request.scope),
            httponly=True,
            samesite="strict",
        )

    async def attempt(request: Request, what: str, check: Callable[[], Awaitable[T]]) -> T:
        """`check` through the throttle: refused unchecked when too soon, and a wrong try logged
        with where it came from, never what was typed."""
        where = address(request)
        # Setting up an account isn't unlocking one.
        was_locked = account.locked and not account.needs_setup()
        try:
            result = await tries.attempt(where, check)
        except Refused as refused:
            seconds = math.ceil(refused.retry_after)
            raise APIError(
                429,
                {
                    "message": f"Too many wrong tries from here: refused for {_duration(seconds)}"
                    if refused.blocked
                    else f"Too many wrong tries: try again in {_duration(seconds)}",
                    "code": "blocked" if refused.blocked else "too_many_tries",
                    "retry_after": seconds,
                },
                headers={"Retry-After": str(seconds)},
            ) from None
        if result and was_locked and not account.locked:
            # Whichever way it came: signing in, unlocking, or a change that asks for the password.
            place = where or "an unknown address"
            security.note("secrets_unlocked", f"Unlocked the secrets, from {place}")
        if not result:
            log.warning(
                f"{what} failed, from {where or 'an unknown address'}",
                source="jig",
                event="account.failed",
                address=where,
            )
        return result

    async def setting_up(request: Request, code: str, step: Callable[[], T]) -> T:
        """A setup step, only while there's no account and only with the log's code. The code and
        what the step checks (`Wrong`) are one try, so a right code doesn't clear the wrong
        passwords and authenticator codes before it."""
        if not account.needs_setup():
            raise APIError(409, "The account is set up already")
        wrong = {"message": UNKNOWN_SETUP_CODE, "code": "wrong_setup_code"}

        async def check() -> T | None:
            if not setup_code.check(code, visitor(address(request), WIDE)):
                return None
            try:
                # scrypt takes a moment: off the event loop.
                return await asyncio.to_thread(step)
            except Wrong as err:
                wrong.update(message=str(err), code="wrong_setup")
                return None

        try:
            done = await attempt(request, "A setup step", check)
        except AccountError as err:
            raise APIError(400, str(err)) from err
        if done is None:
            raise APIError(403, wrong)
        return done

    @app.post("/api/account/setup/code")
    async def check_setup_code(body: SetupCode, request: Request) -> dict:
        return await setting_up(request, body.setup_code, lambda: {"ok": True})

    @app.post("/api/account/setup/authenticator")
    async def setup_authenticator(body: SetupAuthenticator, request: Request) -> dict:
        return await setting_up(
            request, body.setup_code, lambda: account.begin_setup(body.username, body.password)
        )

    @app.post("/api/account/setup")
    async def setup(body: SetupFinish, request: Request, response: Response) -> dict:
        done = await setting_up(request, body.setup_code, lambda: account.finish_setup(body.code))
        setup_code.used()
        log.info("The account was set up", source="jig")
        if e.authentication:
            done = {**done, "session_key": start_session(request, response)}
            await browser_known(request, response, False)
        return done

    # ── Signing in and out (docs/architecture/sign-in/signing-in.md#signing-in) ────────

    @app.post("/api/account/sign-in")
    async def sign_in(body: SignIn, request: Request, response: Response) -> dict:
        if not e.authentication:
            raise APIError(409, "Sign-in is turned off (JIG_AUTHENTICATION=0)")
        if account.needs_setup():
            raise APIError(409, {"message": "Set up JIG's account first", "code": "setup"})
        # scrypt takes a moment: off the event loop.
        checked = await attempt(
            request,
            "A sign-in",
            lambda: asyncio.to_thread(account.check, body.username, body.password, body.code),
        )
        if checked is None:
            raise APIError(
                403,
                {"message": "The username, password or code is wrong.", "code": "wrong_sign_in"},
            )
        key = start_session(request, response)
        await browser_known(request, response, True)
        return {
            "signed_in": True,
            "session_key": key,
            "username": account.username,
            "recovery_codes_left": checked.recovery_codes_left,
        }

    @app.post("/api/account/unlock")
    async def unlock(body: Password, request: Request) -> dict:
        """The password alone, for a browser still signed in from before a restart, or with
        sign-in off: unlocks the secrets until the engine stops."""
        if not await attempt(
            request, "Unlocking", lambda: asyncio.to_thread(account.verify_password, body.password)
        ):
            raise APIError(403, {"message": "That password isn't right.", "code": "wrong_password"})
        return {"locked": account.locked}

    # ── Sessions (docs/architecture/sign-in/sessions.md#sessions) ────────────────────

    @app.get("/api/account/sessions")
    def list_sessions(request: Request) -> list[dict]:
        this = gate.session_of(request)
        return [
            {
                **s,
                "name": browser_name(s["browser"]),
                "current": this is not None and s["id"] == this.id,
            }
            for s in sessions.list()
        ]

    @app.post("/api/account/sign-out")
    async def sign_out(request: Request, response: Response) -> dict:
        """This browser's session ends, and its WebSockets close. The secrets stay unlocked."""
        if session := gate.session_of(request):
            sessions.end(session.id)
        end_cookie(request, response)
        return {"signed_in": False}

    revoked, confirmed = account_changes.add(app, e, attempt)
    limits.add(app, e, confirmed)

    def described(session: dict | None) -> str:
        if session is None:
            return "a request without a session"
        return (
            f"{browser_name(session['browser'])}, from {session['address'] or 'an unknown address'}"
        )

    def ended(what: str, by: dict | None, level: Literal["info", "warning"] = "warning") -> None:
        """Sessions ended by another, in the security log, naming the one that ended them."""
        security.note("session_ended", f"{what}: by {described(by)}", level)

    def this_row(request: Request) -> dict | None:
        this = gate.session_of(request)
        return next((s for s in sessions.list() if this and s["id"] == this.id), None)

    @app.delete("/api/account/sessions/{id}")
    async def end_session(
        id: str, request: Request, response: Response, body: Confirming | None = None
    ) -> dict:
        """Signs that browser out, and its WebSockets close; this one's, it signs out here.
        Another's asks for the password and a code again, as Sign Out Other Browsers does, so a
        session taken can't sign the owner out, and is noted in the security log."""
        this = gate.session_of(request)
        row = next((s for s in sessions.list() if s["id"] == id), None)
        if row is None:
            raise APIError(404, "There's no such session")
        own = this is not None and this.id == id
        if not own:
            password, code = (body.password, body.code) if body else ("", "")
            await confirmed(
                request, "Signing a browser out", lambda: account.confirm(password, code)
            )
        by = this_row(request)
        if not sessions.end(id):
            raise APIError(404, "There's no such session")
        if own:
            end_cookie(request, response)
        else:
            ended(f"Signed out {described(row)}", by)
        return {"ok": True}

    @app.post("/api/account/sign-out-everywhere")
    async def sign_out_everywhere(
        request: Request, response: Response, body: Everywhere | None = None
    ) -> dict:
        """Every browser's session ends, or with `keep_this` every other one's, given the password
        and a code again, as revoking the API tokens is too: a session taken can't shut the owner
        out, or their scripts. Everywhere alone needs neither, as it signs out whoever asks too.
        A request without a session (sign-in turned off) keeps none."""
        keep = None
        others = body is not None and body.keep_this
        if body is not None and (others or body.revoke_tokens):
            password, code = body.password, body.code
            await confirmed(
                request,
                "Signing out every other browser" if others else "Revoking the API tokens",
                lambda: account.confirm(password, code),
            )
        if others:
            keep = gate.session_of(request)
        by = this_row(request)
        sessions.end_all(keep=keep.id if keep else None)
        ended("Signed out every other browser" if keep else "Signed out everywhere", by, "info")
        if keep is None:
            end_cookie(request, response)
        if body is not None and body.revoke_tokens:
            revoked(e.tokens.revoke_all())
        return {"signed_in": keep is not None}

    start_over.add(app, e, attempt)
