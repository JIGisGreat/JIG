"""Endpoints: packages and the default content
(docs/library/sharing/README.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md), but for signing an export, which is the user's alone:
`export_signed` and `download_signed`, which only the editor's request, signed in, reaches
(docs/architecture/operations/how-it-works.md#the-exceptions)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from ..operations import CLIENT, download_signed, export_signed
from .common import Engine, aop, op, the_users_only


class ExportRequest(BaseModel):
    workflows: list[str] = Field(default_factory=list)
    # Anything else by key (`agent:<id>`, a link key…); a shared package takes only these.
    items: list[str] = Field(default_factory=list)
    # "" or "share" (docs/library/sharing/exporting.md#backups-and-shared-packages).
    kind: str = ""
    # Workspaces as the window holds them: id, name, root.
    workspaces: list[dict[str, Any]] = Field(default_factory=list)
    include_links: bool = True
    local: bool = False
    name: str = ""
    description: str = ""
    # Carry background pictures (docs/library/sharing/packages.md#background-pictures).
    backgrounds: bool = True
    # Carry the workflows in the catalogues agents' and skills' tool entries name
    # (docs/library/sharing/exporting.md#links-and-dependencies).
    tool_catalogues: bool = False
    # Write it to this file and return where, instead of sending it.
    path: str = ""
    # Sign it with one of JIG's SSH keys, by id (docs/library/sharing/signing.md#signing): the
    # editor's alone, signed in (docs/architecture/operations/how-it-works.md#the-exceptions).
    sign_package_with: str = ""
    # The author's version, and the package's id, its name's when empty
    # (docs/library/sharing/versions.md).
    version: str = ""
    package_id: str = ""


class ImportRequest(BaseModel):
    # The file: a dropped one (`upload`, from /api/import/upload), the path of one the engine
    # can read, its text, or its contents as JSON.
    upload: str = ""
    path: str = ""
    text: str = ""
    # The file's name, for the Imports list: one ending in .md is a prompt.
    name: str = ""
    data: Any = None
    conflict: str = "ask"
    # Put a backup's window layout back (and load every window again).
    layout: bool = False
    # Take the background pictures it carries.
    backgrounds: bool = True
    # Trust at import (docs/library/sharing/importing.md#trust-at-import): automations arrive on,
    # and Never Ask stays, only when ticked. The Import File node has neither.
    keep_automations: bool = False
    keep_approvals: bool = False
    # Inspecting: a fingerprint the sender gave, compared with the file's.
    expected: str = ""
    # Importing: the fingerprint Inspect gave, so a file that changed since is refused.
    fingerprint: str = ""
    # Importing one unsigned or signed by a key JIG doesn't trust, which the user has looked at
    # (docs/library/sharing/signing.md#checked-at-import). The Import File node never does.
    allow_untrusted: bool = False
    # Importing: update what the earlier import of this package brought, when it's a newer
    # version (docs/library/sharing/versions.md#updating).
    update: bool = False


class CompareFingerprint(BaseModel):
    # The file's fingerprint, as inspecting gave it, and the one the sender gave, as pasted.
    fingerprint: str
    expected: str


class ResetImport(BaseModel):
    # Things by ref (`<kind>/<id>`, as the list gives them); none for all.
    things: list[str] = Field(default_factory=list)


class ExportPrompt(BaseModel):
    path: str


class BackupRequest(BaseModel):
    chats: bool = True
    database: bool = True
    layout: bool = True
    backgrounds: bool = True
    name: str = ""
    # Write it to this file and return where, instead of sending it.
    path: str = ""
    # Sign it with one of JIG's SSH keys, by id, as `ExportRequest`'s.
    sign_package_with: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    def signing(request: Request, sign_package_with: str) -> None:
        """An export signed only for the editor, signed in, never a token, since a signature
        lends the user's trust to everyone who trusts their key
        (docs/architecture/operations/how-it-works.md#the-exceptions). Asked before anything is
        exported."""
        if sign_package_with.strip():
            the_users_only(request, "sign a package")
            if CLIENT.get() is None:
                raise APIError(400, "signing a package needs JIG's editor")

    def written(data: Any, path: str, sign_package_with: str) -> Any:
        """An export written to `path`, or sent as a download, signed with `sign_package_with`."""
        if path:
            if sign_package_with.strip():
                return op(export_signed, ops, path, data, sign_package_with)
            return op(ops.export_file, path, data)
        if sign_package_with.strip():
            sent, name = op(download_signed, ops, data, sign_package_with)
        else:
            sent, name = op(ops.export_download, data)
        return FileResponse(
            sent,
            filename=name,
            media_type="application/zip",
            background=BackgroundTask(sent.unlink, missing_ok=True),
        )

    @app.post("/api/export")
    def export(req: ExportRequest, request: Request) -> Any:
        signing(request, req.sign_package_with)
        data = op(
            ops.export_package,
            req.workflows,
            items=req.items,
            kind=req.kind,
            include_links=req.include_links,
            local=req.local,
            workspaces=req.workspaces,
            name=req.name,
            description=req.description,
            backgrounds=req.backgrounds,
            tool_catalogues=req.tool_catalogues,
            version=req.version,
            package_id=req.package_id,
        )
        return written(data, req.path, req.sign_package_with)

    @app.post("/api/prompts/{prompt_id}/export")
    def export_prompt(prompt_id: str, req: ExportPrompt) -> dict:
        return op(ops.export_prompt, prompt_id, req.path)

    @app.post("/api/backup")
    async def backup(req: BackupRequest, request: Request) -> Any:
        signing(request, req.sign_package_with)
        data = await aop(
            ops.export_backup,
            chats=req.chats,
            database_=req.database,
            layout=req.layout,
            backgrounds=req.backgrounds,
            name=req.name,
        )
        return written(data, req.path, req.sign_package_with)

    @app.post("/api/import/upload")
    async def upload(request: Request, name: str = "") -> dict:
        """A dropped file's bytes as the body, kept to inspect and import: its id."""
        return await aop(ops.receive_upload, request.stream(), name)

    @app.delete("/api/import/upload/{upload}")
    def forget_upload(upload: str) -> dict:
        op(ops.forget_upload, upload)
        return {"ok": True}

    @contextmanager
    def package_source(req: ImportRequest) -> Iterator[Any]:
        """The file an import names, opened (closed after), or its contents as JSON."""
        if req.upload:
            pkg = op(ops.open_upload, req.upload, req.name)
        elif req.path:
            pkg = op(ops.open_package, req.path)
        elif req.text:
            pkg = op(ops.read_text_package, req.text, req.name)
        else:
            yield req.data
            return
        with pkg:
            yield pkg

    @app.post("/api/import/inspect")
    async def inspect_import(req: ImportRequest) -> dict:
        with package_source(req) as source:
            return await aop(ops.inspect_package, source, req.expected)

    @app.post("/api/import/compare")
    def compare_fingerprint(req: CompareFingerprint) -> dict:
        """The Import dialog's answer as a fingerprint is pasted, without reading the file
        again."""
        return {"compared": op(ops.compare_fingerprint, req.expected, req.fingerprint)}

    @app.post("/api/import")
    async def import_(req: ImportRequest, request: Request) -> dict:
        if req.allow_untrusted:  # the user's, signed in; a token imports only what's trusted
            the_users_only(request, "import what no trusted signer signed")
        with package_source(req) as source:
            if req.update:
                done = await aop(
                    ops.update_package, source, req.conflict,
                    backgrounds=req.backgrounds,
                    keep_automations=req.keep_automations,
                    keep_approvals=req.keep_approvals,
                    file_name=req.name,
                    fingerprint=req.fingerprint,
                    allow_untrusted=req.allow_untrusted,
                )  # fmt: skip
                if req.upload and not done["conflicts"]:
                    op(ops.forget_upload, req.upload)
                return done
            done = await aop(
                ops.import_package,
                source,
                req.conflict,
                layout=req.layout,
                backgrounds=req.backgrounds,
                keep_automations=req.keep_automations,
                keep_approvals=req.keep_approvals,
                file_name=req.name,
                fingerprint=req.fingerprint,
                allow_untrusted=req.allow_untrusted,
            )
        if req.upload and not done["conflicts"]:
            op(ops.forget_upload, req.upload)
        return done

    # ── The Imports list (docs/library/sharing/importing.md#the-imports-list) ─────────

    @app.get("/api/imports")
    def imports() -> dict:
        return {"imports": op(ops.list_imports)}

    @app.get("/api/imports/{import_id}")
    def get_import(import_id: str) -> dict:
        return op(ops.get_import, import_id)

    @app.post("/api/imports/{import_id}/reset")
    async def reset_import(import_id: str, req: ResetImport) -> dict:
        return await aop(ops.reset_import, import_id, req.things)

    @app.delete("/api/imports/{import_id}")
    async def remove_import(import_id: str) -> dict:
        return await aop(ops.remove_import, import_id)

    @app.post("/api/imports/{import_id}/forget")
    def forget_import(import_id: str) -> dict:
        return {"id": op(ops.forget_import, import_id)}

    @app.get("/api/defaults")
    def defaults() -> dict:
        return {"defaults": ops.list_defaults()}

    @app.post("/api/defaults/{ref}/restore")
    def restore_default(ref: str) -> dict:
        return op(ops.restore_default, ref)
