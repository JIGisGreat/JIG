"""Endpoints: the account's changes, the password, the authenticator and recovery, each asking
for the password and a code again, and API tokens (docs/architecture/sign-in/README.md). Registered
by `account.add`, whose throttle they share: setup, sign-in, unlocking and these count wrong tries
together. Not adapters over `Operations`, as `account.py` says."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from pydantic import BaseModel

from ..account import AccountError, gate, key_file
from .common import Engine

T = TypeVar("T")


class Attempt(Protocol):
    """`account.add`'s `attempt`: a check through the throttle, a wrong try logged."""

    async def __call__(
        self, request: Request, what: str, check: Callable[[], Awaitable[T]]
    ) -> T: ...


class Confirm(BaseModel):
    password: str
    # From the authenticator, or a recovery code, asked for again.
    code: str


class Code(BaseModel):
    # From the authenticator app, confirming a new one was added.
    code: str


class NewPassword(Confirm):
    new_password: str
    # Whether the API tokens are revoked too, as after a session that was taken.
    revoke_tokens: bool = False


class NewToken(Confirm):
    name: str


class Confirmed(Protocol):
    """`add`'s `confirmed`: a change asking for the password and a code again."""

    async def __call__(self, request: Request, what: str, change: Callable[[], T | None]) -> T: ...


def add(app: FastAPI, e: Engine, attempt: Attempt) -> tuple[Callable[[int], None], Confirmed]:
    """Registers them; gives what logs the tokens revoked at once, for Sign Out Everywhere, and
    `confirmed`, for Sign Out Other Browsers."""
    account = e.account
    sessions = e.sessions
    tokens = e.tokens
    log = e.log
    security = e.ops.security

    async def confirmed(request: Request, what: str, change: Callable[[], T | None]) -> T:
        """A change to the account, asking for the password and a code again (`Changes`): `change`
        gives None when either is wrong, which counts as a wrong try."""
        if account.needs_setup():
            raise APIError(409, {"message": "Set up JIG's account first", "code": "setup"})
        try:
            done = await attempt(request, what, lambda: asyncio.to_thread(change))
        except AccountError as err:
            raise APIError(400, str(err)) from err
        if done is None or done is False:
            raise APIError(
                403, {"message": "The password or code is wrong.", "code": "wrong_password"}
            )
        return done

    @app.post("/api/account/password")
    async def change_password(body: NewPassword, request: Request) -> dict:
        """A new password, given the password and a code again: the data key is wrapped for it,
        which unlocks the secrets if they were locked, and every other session ends."""
        await confirmed(
            request,
            "Changing the password",
            lambda: account.change_password(body.password, body.code, body.new_password),
        )
        session = gate.session_of(request)
        sessions.end_all(keep=session.id if session else None)
        security.note(
            "password_changed", "Changed the password: every other browser signs in again"
        )
        if body.revoke_tokens:
            revoked(tokens.revoke_all())
        return {"ok": True, "locked": account.locked}

    @app.post("/api/account/authenticator")
    async def new_authenticator(body: Confirm, request: Request) -> dict:
        """A new authenticator's link and key, given the password and a code from the old one or
        a recovery code; `/authenticator/confirm` with the new app's code makes it the one."""
        return await confirmed(
            request,
            "A new authenticator",
            lambda: account.begin_authenticator(body.password, body.code),
        )

    @app.post("/api/account/authenticator/confirm")
    async def confirm_authenticator(body: Code, request: Request) -> dict:
        """A wrong code counts as a wrong try, as each code the account asks for does."""
        try:
            codes = await attempt(
                request,
                "Confirming a new authenticator",
                lambda: asyncio.to_thread(account.finish_authenticator, body.code),
            )
        except AccountError as err:
            raise APIError(400, str(err)) from err
        if codes is None:
            raise APIError(
                403,
                {
                    "message": "That code isn't right: check the app's clock, and try the "
                    "next code",
                    "code": "wrong_code",
                },
            )
        log.info("Set up a new authenticator, with new recovery codes", source="jig")
        return {"recovery_codes": codes}

    @app.post("/api/account/recovery-codes")
    async def new_recovery_codes(body: Confirm, request: Request) -> dict:
        codes = await confirmed(
            request,
            "New recovery codes",
            lambda: account.new_recovery_codes(body.password, body.code),
        )
        log.info("Made new recovery codes: the old ones no longer work", source="jig")
        return {"recovery_codes": codes}

    @app.post("/api/account/recovery-key")
    async def new_recovery_key(body: Confirm, request: Request) -> dict:
        """A new recovery key, shown once; a key file holding the old one needs the new one."""
        recovery_key = await confirmed(
            request,
            "A new recovery key",
            lambda: account.new_recovery_key(body.password, body.code),
        )
        named = key_file.named(e.ops.environment.inherited) is not None
        log.info(
            "Made a new recovery key: the old one no longer opens the secrets"
            + (", so put the new one in JIG_KEY_FILE's file" if named else ""),
            source="jig",
        )
        return {"recovery_key": recovery_key}

    # ── API tokens (docs/architecture/sign-in/sessions.md#api-tokens) ────────────────
    # Signed in only: the gate refuses a token here.

    @app.get("/api/account/tokens")
    def list_tokens() -> list[dict]:
        return tokens.list()

    @app.post("/api/account/tokens")
    async def make_token(body: NewToken, request: Request) -> dict:
        """A new token, shown this once, given the password and a code again: a browser left
        signed in, or a session taken, doesn't make lasting access. Not while sign-in is off,
        when anyone reaching JIG could make one to keep for after it's turned on."""
        if not e.authentication:
            raise APIError(
                409, "Sign-in is turned off (JIG_AUTHENTICATION=0): tokens are made only with it on"
            )
        try:
            tokens.check(body.name)  # before the code is used up
        except AccountError as err:
            raise APIError(400, str(err)) from err
        await confirmed(
            request, "Making an API token", lambda: account.confirm(body.password, body.code)
        )
        try:
            secret, made = tokens.make(body.name)
        except AccountError as err:
            raise APIError(409 if account.needs_setup() else 400, str(err)) from err
        security.note("token_made", f"Made the API token “{made['name']}”")
        return {**made, "token": secret}

    @app.delete("/api/account/tokens/{id}")
    async def revoke_token(id: str, request: Request, body: Confirm | None = None) -> dict:
        """Given the password and a code again: a session taken can't stop the owner's scripts."""
        found = next((t for t in tokens.list() if t["id"] == id), None)
        if found is None:
            raise APIError(404, "There's no such token")
        password, code = (body.password, body.code) if body else ("", "")
        await confirmed(request, "Revoking an API token", lambda: account.confirm(password, code))
        if not tokens.revoke(id):
            raise APIError(404, "There's no such token")
        security.note("token_revoked", f"Revoked the API token “{found['name']}”")
        return {"ok": True}

    def revoked(count: int) -> None:
        if count:
            security.note("token_revoked", f"Revoked every API token ({count})")

    return revoked, confirmed
