"""Endpoints: Trusted Signers (docs/library/sharing/signing.md#trusted-signers). Thin adapters over
`Operations`, but for trusting a key, which is the user's alone: `trust_signer`, which only a
signed-in browser's request with the editor's client header and `"confirm": true`
reaches, never a token's
(docs/architecture/operations/how-it-works.md#the-exceptions)."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from pydantic import BaseModel

from ..operations import CLIENT, trust_signer
from .common import Engine, op, the_users_only


class NewSigner(BaseModel):
    # The key's public line, and the fingerprint the user confirmed with its owner.
    public_key: str = ""
    fingerprint: str = ""
    # Who it is; empty for the key's comment.
    name: str = ""
    # Sent by the editor once the user has confirmed the fingerprint.
    confirm: bool = False


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/ssh/signers")
    def list_trusted_signers() -> dict:
        return {"signers": ops.list_trusted_signers()}

    @app.post("/api/ssh/signers")
    def add_trusted_signer(body: NewSigner, request: Request) -> dict:
        """Only the editor's Trusted Signers, signed in, after the user confirms the
        fingerprint."""
        the_users_only(request, "trust a signer")
        if not body.confirm or CLIENT.get() is None:
            raise APIError(400, "trusting a signer needs the editor's confirmation")
        return op(trust_signer, ops, body.public_key, body.fingerprint, body.name)

    @app.delete("/api/ssh/signers")
    def remove_trusted_signer(fingerprint: str = "") -> dict:
        return op(ops.remove_trusted_signer, fingerprint)
