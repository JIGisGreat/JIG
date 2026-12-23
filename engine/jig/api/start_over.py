"""Endpoint: Delete Everything (docs/library/sharing/defaults.md#delete-everything), the user's
alone: no node, and never a token. With sign-in on and an authenticator, it's confirmed by the
authenticator's code, checked here through the account's throttle, so wrong codes count with
sign-in's; otherwise by the words typed, which `Operations.delete_everything` checks. Registered
by `account.add`, whose throttle it shares."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from pydantic import BaseModel

from .account_changes import Attempt
from .common import Engine, aop, the_users_only


class DeleteEverything(BaseModel):
    # What the user typed to confirm it ("delete everything"), without an authenticator.
    confirm: str = ""
    # The authenticator's code, with one (`asks_code`).
    code: str = ""
    # Also put the environment variables back to the system's, and empty the files folder.
    variables: bool = False
    files: bool = False


def asks_code(e: Engine) -> bool:
    """Whether Delete Everything asks for the authenticator's code rather than the words: sign-in
    is on and the account has an authenticator."""
    return e.authentication and not e.account.needs_setup()


def add(app: FastAPI, e: Engine, attempt: Attempt) -> None:
    ops = e.ops

    @app.post("/api/delete-everything")
    async def delete_everything(body: DeleteEverything, request: Request) -> dict:
        """Start over with only the defaults. Only the user does this: it has no node, and a
        token or the print page's pass is refused."""
        the_users_only(request, "delete everything")
        confirm = body.confirm
        if asks_code(e):
            if not body.code.strip():
                raise APIError(
                    403,
                    {
                        "message": "Enter the code from the authenticator to confirm",
                        "code": "code_needed",
                    },
                )
            right = await attempt(
                request,
                "Confirming Delete Everything",
                lambda: asyncio.to_thread(e.account.confirms, body.code),
            )
            if not right:
                raise APIError(
                    403,
                    {
                        "message": "That code isn't right: check the app's clock, and try the "
                        "next code",
                        "code": "wrong_code",
                    },
                )
            confirm = ops.DELETE_EVERYTHING
        return await aop(ops.delete_everything, confirm, body.variables, body.files)
