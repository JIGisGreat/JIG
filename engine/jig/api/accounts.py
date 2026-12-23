"""Endpoints: accounts on other services (docs/communication/accounts.md), and OAuth's callback,
which the service's consent page sends the browser back to. Thin adapters over `Operations`."""

from __future__ import annotations

import html
from typing import Any

from fastapi import FastAPI
from fastapi import HTTPException as APIError
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..accounts.oauth import CALLBACK
from ..operations import Invalid, NotFound
from .common import Engine, aop, op


class NewAccount(BaseModel):
    kind: str
    email: str = ""
    name: str = ""


class SignIn(BaseModel):
    # The address the window is on, which the service sends the browser back to.
    address: str = ""


def page(title: str, said: str, status: int = 200) -> HTMLResponse:
    """What the tab the consent page was in shows once it comes back."""
    t, s = html.escape(title), html.escape(said)
    return HTMLResponse(
        "<!doctype html><html lang=en><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width'>"
        f"<title>{t}</title>"
        "<body style='font:16px system-ui,sans-serif;max-width:32em;margin:4em auto;padding:0 1em'>"
        f"<h1 style='font-size:1.25em'>{t}</h1><p>{s}</p></body></html>",
        status_code=status,
        headers={"cache-control": "no-store", "referrer-policy": "no-referrer"},
    )


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # Before `/api/accounts/{account_id}`'s patterns. Open without a session (`account/gate.py`):
    # the browser comes back from another site, so the session's cookie isn't sent (it's
    # SameSite=Strict); the `state` it carries, made for one sign-in and used once, is what
    # lets it in.
    @app.get(CALLBACK, response_class=HTMLResponse)
    async def oauth_callback(state: str = "", code: str = "", error: str = "") -> HTMLResponse:
        try:
            done = await ops.finish_sign_in(state, code, error)
        except (Invalid, NotFound) as err:
            return page("Not signed in", str(err), 400)
        return page(
            f"Signed in to {done['name']}",
            "JIG can reach this account now. You can close this tab.",
        )

    @app.get("/api/accounts")
    def list_accounts() -> dict:
        return {"accounts": ops.list_accounts(), "kinds": ops.account_kinds()}

    @app.post("/api/accounts")
    async def add_account(body: NewAccount) -> dict:
        return await aop(ops.add_account, body.kind, body.email, body.name)

    @app.patch("/api/accounts/{account_id}")
    def change_account(account_id: str, changes: dict[str, Any]) -> dict:
        return op(ops.change_account, account_id, changes)

    @app.delete("/api/accounts/{account_id}")
    def remove_account(account_id: str) -> dict:
        return op(ops.remove_account, account_id)

    @app.post("/api/accounts/{account_id}/test")
    async def test_account(account_id: str) -> dict:
        return await aop(ops.test_account, account_id)

    @app.post("/api/accounts/{account_id}/sign-in")
    def sign_in_account(account_id: str, body: SignIn) -> dict:
        if not body.address.strip():
            raise APIError(400, "the window's address is needed, to come back to")
        return op(ops.sign_in_account, account_id, body.address)
