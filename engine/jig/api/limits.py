"""Endpoints: the limits on what goes out
(docs/architecture/safeguards/what-goes-out.md#the-limits), read and changed from Preferences ›
Account › Limits only. Under `/api/account/`, which the gate keeps tokens out of; the print
page's pass is refused too. Raising any asks for the password and a code again
(`account_changes`' `confirmed`, sharing sign-in's throttle), or with sign-in off, the editor's
confirmation. No node, agent or automation reaches them
(docs/architecture/operations/how-it-works.md#the-exceptions). Registered by `account.add`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from pydantic import BaseModel, Field

from .. import limits
from ..operations import CLIENT, set_limits
from .account_changes import Confirmed
from .common import Engine, the_users_only


class NewLimits(BaseModel):
    limits: dict[str, Any] = Field(default_factory=dict)
    # Asked for again when any is raised, with sign-in on.
    password: str = ""
    code: str = ""
    # Sent by the editor once the user has confirmed, when sign-in is off.
    confirm: bool = False


def add(app: FastAPI, e: Engine, confirmed: Confirmed) -> None:
    ops = e.ops

    def asks_password() -> bool:
        """Whether raising one asks for the password and a code: sign-in is on and there's an
        account. Otherwise the editor asks the user to confirm."""
        return e.authentication and not e.account.needs_setup()

    def shown() -> dict[str, Any]:
        return {
            **limits.described(ops.limits()),
            "today": ops.used_today(),
            "asks_password": asks_password(),
        }

    @app.get("/api/account/limits")
    def get_limits(request: Request) -> dict:
        the_users_only(request, "read the limits on what goes out")
        return shown()

    @app.put("/api/account/limits")
    async def put_limits(body: NewLimits, request: Request) -> dict:
        """New limits, never past their ceilings. Lowering them needs nothing more; raising any
        needs the password and a code again, or with sign-in off the editor's confirmation."""
        the_users_only(request, "change the limits on what goes out")
        if CLIENT.get() is None:
            raise APIError(400, "the limits are changed in Preferences, from JIG's editor")
        old = ops.limits()
        try:
            new = limits.checked(body.limits, old)
        except limits.LimitError as err:
            raise APIError(400, str(err)) from err
        if limits.raised(old, new):
            if asks_password():
                password, code = body.password, body.code
                await confirmed(
                    request,
                    "Raising the limits on what goes out",
                    lambda: e.account.confirm(password, code),
                )
            elif not body.confirm:
                raise APIError(
                    403,
                    {"message": "Raising the limits needs confirming", "code": "confirm_needed"},
                )
        set_limits(ops, new)
        return shown()
