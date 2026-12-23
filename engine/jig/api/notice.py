"""Endpoints: the first-start notice
(docs/architecture/safeguards/image-safety-check.md#the-notice), read without a session, and
answered without one only until the account is set up, as it shows before setup and signing in
(`account/gate.py`'s `OPEN` and `BEFORE_SETUP`); once set up, only signed in. The access checks
hold as for every request, so an answer sent from a web page is taken only from JIG's own; one
sent with an API token, or without the editor's client header (a script's), is refused."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError

from .. import notice
from ..operations import CLIENT
from .common import Engine, the_users_only


def add(app: FastAPI, e: Engine) -> None:
    paths = e.paths

    @app.get("/api/notice")
    def read_notice() -> dict:
        return {"understood": notice.understood(paths.notice)}

    @app.post("/api/notice")
    def answer_notice(request: Request) -> dict:
        the_users_only(request, "answer the first-start notice")
        if CLIENT.get() is None:
            raise APIError(400, "the first-start notice is answered in JIG's editor")
        return {"understood": notice.understand(paths.notice)}
