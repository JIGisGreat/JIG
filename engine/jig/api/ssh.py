"""Endpoints: SSH keys (docs/architecture/ssh-keys/keys.md#operations-and-nodes), known hosts
(docs/architecture/ssh-keys/hosts.md#known-hosts) and host nicknames (…#host-nicknames). Thin
adapters over `Operations`. None gives a key's private half: there's no endpoint for it."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop, op


class NewKey(BaseModel):
    name: str = ""
    type: str = "ed25519"
    comment: str = ""
    hosts: list[str] = []
    rotate_after: int | None = None


class ImportedKey(BaseModel):
    # The private key's text, or its file (relative to the files folder); the passphrase is
    # used once to open it and never kept.
    text: str = ""
    path: str = ""
    passphrase: str = ""
    name: str = ""
    comment: str = ""
    hosts: list[str] = []
    rotate_after: int | None = None


class OnHost(BaseModel):
    # The host and the user whose ~/.ssh/authorized_keys is changed, and the key to sign in
    # with: one of JIG's by id, or empty for any key its agent lends.
    host: str = ""
    port: int = 22
    user: str = ""
    sign_with: str = ""
    timeout: float = 30.0


class ScannedHost(BaseModel):
    host: str
    port: int = 22
    timeout: float = 10.0


class TrustedHost(ScannedHost):
    # The SHA256 fingerprints of the keys to trust, checked with the host's owner.
    fingerprints: list[str] = []


class KnownHostLines(BaseModel):
    text: str = ""


class NewNickname(BaseModel):
    # What to type after ssh, and the known host, port and user it stands for.
    nickname: str = ""
    host: str = ""
    port: int = 22
    user: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/ssh/keys")
    def list_ssh_keys() -> dict:
        return {"keys": ops.list_ssh_keys(), "agent": ops.ssh_agent_status()}

    @app.post("/api/ssh/keys")
    def create_ssh_key(body: NewKey) -> dict:
        return op(
            ops.create_ssh_key, body.name, body.type, body.comment, body.hosts, body.rotate_after
        )

    @app.post("/api/ssh/keys/import")
    def import_ssh_key(body: ImportedKey) -> dict:
        return op(
            ops.import_ssh_key,
            body.text,
            body.path,
            body.passphrase,
            body.name,
            body.comment,
            body.hosts,
            body.rotate_after,
        )

    @app.get("/api/ssh/keys/{key_id}/public")
    def ssh_public_key(key_id: str) -> dict:
        return op(ops.ssh_public_key, key_id)

    @app.patch("/api/ssh/keys/{key_id}")
    def edit_ssh_key(key_id: str, changes: dict[str, Any]) -> dict:
        return op(ops.edit_ssh_key, key_id, changes)

    @app.delete("/api/ssh/keys/{key_id}")
    def delete_ssh_key(key_id: str) -> dict:
        return op(ops.delete_ssh_key, key_id)

    @app.post("/api/ssh/keys/{key_id}/rotate")
    def rotate_ssh_key(key_id: str) -> dict:
        return op(ops.rotate_ssh_key, key_id)

    @app.post("/api/ssh/keys/{key_id}/install")
    async def install_public_key(key_id: str, body: OnHost) -> dict:
        return await aop(
            ops.install_public_key,
            key_id,
            body.host,
            body.port,
            body.user,
            body.sign_with,
            body.timeout,
        )

    @app.post("/api/ssh/keys/{key_id}/uninstall")
    async def remove_public_key(key_id: str, body: OnHost) -> dict:
        return await aop(
            ops.remove_public_key,
            key_id,
            body.host,
            body.port,
            body.user,
            body.sign_with,
            body.timeout,
        )

    @app.get("/api/ssh/hosts")
    def list_known_hosts() -> dict:
        return {"hosts": ops.list_known_hosts()}

    @app.post("/api/ssh/hosts/scan")
    async def scan_ssh_host(body: ScannedHost) -> dict:
        return await aop(ops.scan_ssh_host, body.host, body.port, body.timeout)

    @app.post("/api/ssh/hosts")
    async def add_known_host(body: TrustedHost) -> dict:
        return await aop(ops.add_known_host, body.host, body.port, body.fingerprints, body.timeout)

    @app.post("/api/ssh/hosts/import")
    def import_known_hosts(body: KnownHostLines) -> dict:
        return op(ops.import_known_hosts, body.text)

    @app.delete("/api/ssh/hosts/{host}")
    def remove_known_host(host: str, port: int = 22, fingerprint: str = "") -> dict:
        return op(ops.remove_known_host, host, port, fingerprint)

    @app.get("/api/ssh/nicknames")
    def list_host_nicknames() -> dict:
        return {"nicknames": ops.list_host_nicknames()}

    @app.post("/api/ssh/nicknames")
    def add_host_nickname(body: NewNickname) -> dict:
        return op(ops.add_host_nickname, body.nickname, body.host, body.port, body.user)

    @app.delete("/api/ssh/nicknames/{nickname}")
    def remove_host_nickname(nickname: str) -> dict:
        return op(ops.remove_host_nickname, nickname)
