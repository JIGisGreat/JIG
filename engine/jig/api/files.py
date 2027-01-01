"""Endpoints: files and folders, archives and encryption (docs/editors/file-browser/README.md). Thin
adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from .. import archives, files
from ..files import trash
from .common import Engine, aop, op

# Shown in the page, where nothing they hold can run: anything else a page opening the address
# saves rather than shows, as an HTML or SVG file shown would run its script with the session.
SAFE_IMAGES = frozenset(
    {"image/png", "image/jpeg", "image/gif", "image/webp", "image/avif", "image/bmp"}
)


def raw_headers(path: str, mime: str) -> dict[str, str]:
    """What a file's bytes are sent with (docs/architecture/deployment/access.md#access): never read
    as another type, any script in it kept from running, and saved unless it's a safe image."""
    headers = {
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "content-security-policy": "sandbox",
    }
    if mime not in SAFE_IMAGES:
        headers["content-disposition"] = f"attachment; filename*=UTF-8''{quote(Path(path).name)}"
    return headers


class TextFile(BaseModel):
    path: str
    text: str
    overwrite: bool = True
    # In place of Overwrite, as the save nodes take it (files.IF_EXISTS).
    if_exists: str | None = None
    separator: str = ""
    padding: int = 3
    delimiter: str = "."
    encoding: str = "utf-8"


class FileMove(BaseModel):
    """Copy or move `path` into `folder` (default: where it is) as `name` (default: its name)."""

    path: str
    folder: str = ""
    name: str = ""
    overwrite: bool = False


class TrashItems(BaseModel):
    """Items in the trash, by their ids."""

    ids: list[str]


class Deletion(BaseModel):
    """Several files and folders to delete at once."""

    paths: list[str]
    contents: bool = False
    permanently: bool = False


class NewFolder(BaseModel):
    path: str


class Archive(BaseModel):
    """Extract, encrypt or decrypt `path` into `folder` (default: where it is) as `name`
    (default: the operation's). The passphrase is in the body, never the URL, so nothing logs it."""

    path: str
    passphrase: str = ""
    folder: str = ""
    name: str = ""
    overwrite: bool = False


class Compress(BaseModel):
    """Compress `path`, and `more` beside it, into one archive of `format` in `folder` (default:
    where `path` is) as `name` (default: its name, or "Archive" for several)."""

    path: str
    more: list[str] = []
    format: str = "zip"
    folder: str = ""
    name: str = ""
    overwrite: bool = False


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops
    paths = e.paths

    # ── Files (docs/editors/file-browser/README.md) ─────────────────────────────────

    @app.get("/api/files")
    def list_folder(
        path: str = "",
        show: str = "all",
        types: str = "",
        exclude_types: bool = False,
        hidden: bool = False,
        recursive: bool = False,
        offset: int = 0,
        limit: int = files.LIST_LIMIT,
    ) -> dict:
        """A page of the folder's entries, from `offset`, at most `limit` (0: all), with the
        `total`, as Load Folder lists them (docs/editors/file-browser/api.md)."""
        return op(
            ops.list_folder,
            path,
            show=show,
            types=types,
            exclude_types=exclude_types,
            hidden=hidden,
            recursive=recursive,
            offset=offset,
            limit=limit,
        )

    @app.get("/api/files/info")
    def file_info(path: str, count: bool = False) -> dict:
        found = op(ops.file_info, path)
        if count and found.get("kind") == "folder":  # for asking before deleting it
            found["inside"] = files.count(ops.path(path))
        return found

    @app.get("/api/files/places")
    def places() -> dict:
        return {"places": files.places(paths.files, paths.app), "files": str(paths.files)}

    @app.get("/api/files/archives")
    def archive_formats() -> dict:
        """What Compress makes and what Extract opens (docs/editors/file-browser/README.md)."""
        return {
            "formats": [{"id": i, "label": label} for i, label in archives.FORMATS],
            "extensions": list(archives.EXTENSIONS),
        }

    @app.get("/api/files/encodings")
    def encodings() -> dict:
        return {"encodings": [{"id": e.id, "label": e.label} for e in files.ENCODINGS]}

    @app.get("/api/files/text")
    def read_text(path: str, encoding: str = "auto") -> dict:
        text, found = op(ops.read_text_file, path, encoding)
        return {"text": text, "encoding": found, "info": op(ops.file_info, path)}

    @app.put("/api/files/text")
    def write_text(body: TextFile) -> dict:
        target = op(
            ops.write_file,
            body.path,
            body.text,
            body.overwrite,
            None,
            body.if_exists,
            body.separator,
            body.padding,
            body.delimiter,
            body.encoding,
        )
        return {"path": str(target), "info": op(ops.file_info, target)}

    @app.get("/api/files/raw")
    def read_raw(path: str, sha256: bool = False) -> Response:
        """A file's bytes, for previews and downloads; sent in pieces, and in the byte ranges
        asked for, so a long video or recording plays as it loads and seeks. With `sha256`, read
        whole and sent with the hash of those very bytes (`x-sha256`): what an editor's undo
        keeps and `expect`s, never a newer file's (docs/editors/sequencer.md#editing)."""
        if sha256:
            data = op(ops.read_file, path)
            mime = op(ops.file_info, path).get("mime") or "application/octet-stream"
            headers = raw_headers(path, mime) | {"x-sha256": hashlib.sha256(data).hexdigest()}
            return Response(data, media_type=mime, headers=headers)
        target = op(ops.file_to_send, path)
        mime = op(ops.file_info, path).get("mime") or "application/octet-stream"
        return FileResponse(target, media_type=mime, headers=raw_headers(path, mime))

    @app.get("/api/files/pdf")
    async def pdf_info(path: str) -> dict:
        """What a PDF is, for the sidebar (docs/editors/file-browser/previews.md#pdfs)."""
        return await aop(ops.pdf_info, path)

    @app.get("/api/files/pdf/page")
    async def pdf_page(path: str, page: int = 1, size: int = 256) -> Response:
        """A PDF's page as a small PNG: thumbnails and the sidebar's preview. The editor adds
        the file's time and size to the address, so a copy kept for good is never stale."""
        data = await aop(ops.pdf_picture, path, page, size)
        headers = {"cache-control": "private, max-age=31536000, immutable"}
        return Response(data, media_type="image/png", headers=headers)

    @app.put("/api/files/raw")
    async def write_raw(
        request: Request,
        path: str,
        overwrite: bool = False,
        number: bool = False,
        expect: str | None = None,
    ) -> dict:
        """Upload: the body is the file's bytes (files dropped onto the File Browser, a widget's
        Image and File Fields). `number` numbers the name when it's taken. `expect`, the SHA-256
        the file must still have, refuses with 409 `changed` when it doesn't: an editor's undo
        (docs/editors/sequencer.md#editing). Gives the SHA-256 of what was written."""
        data = await request.body()
        mode = "number" if number else None
        target = await asyncio.to_thread(
            op, ops.write_file, path, data, overwrite, if_exists=mode, expect=expect
        )
        return {"path": str(target), "sha256": hashlib.sha256(data).hexdigest()}

    @app.get("/api/files/hash")
    def hash_file(path: str, algorithm: str = "sha256") -> dict:
        """A file's hash in hex, as Hash File gives it: what an editor's undo `expect`s."""
        return {"hash": op(ops.hash_file, path, algorithm)}

    @app.post("/api/files/copy")
    def copy_file(body: FileMove) -> dict:
        target = op(ops.copy_file, body.path, body.folder, body.name, body.overwrite)
        return {"path": str(target)}

    @app.post("/api/files/move")
    def move_file(body: FileMove) -> dict:
        target = op(ops.move_file, body.path, body.folder, body.name, body.overwrite)
        return {"path": str(target)}

    @app.post("/api/files/folder")
    def make_folder(body: NewFolder) -> dict:
        return {"path": str(op(ops.make_folder, body.path))}

    @app.post("/api/files/compress")
    def compress(body: Compress) -> dict:
        source = [body.path, *body.more] if body.more else body.path
        target = op(ops.compress, source, body.format, body.folder, body.name, body.overwrite)
        return {"path": str(target)}

    @app.post("/api/files/extract")
    def extract(body: Archive) -> dict:
        where, contents = op(ops.extract, body.path, body.folder, body.overwrite)
        return {"path": str(where), "contents": [str(p) for p in contents]}

    @app.post("/api/files/encrypt")
    def encrypt(body: Archive) -> dict:
        target = op(
            ops.encrypt_file, body.path, body.passphrase, body.folder, body.name, body.overwrite
        )
        return {"path": str(target)}

    @app.post("/api/files/decrypt")
    def decrypt(body: Archive) -> dict:
        target = op(
            ops.decrypt_file, body.path, body.passphrase, body.folder, body.name, body.overwrite
        )
        return {"path": str(target)}

    @app.delete("/api/files")
    def delete_file(path: str, contents: bool = False, permanently: bool = False) -> dict:
        """Into JIG's trash, giving its item there (`trash`), or with `permanently` for good."""
        if permanently:
            return {"path": str(op(ops.delete_file, path, contents, permanently=True))}
        item = op(ops.trash_file, path, contents)
        return {"path": item["from"], "trash": item}

    @app.post("/api/files/delete")
    def delete_files(body: Deletion) -> dict:
        """Several at once, as one DELETE does each: what can be goes, and the rest is said."""
        return op(ops.delete_files, body.paths, body.contents, permanently=body.permanently)

    # ── The trash (docs/editors/file-browser/trash.md) ─────────────────────────

    @app.get("/api/files/trash")
    def list_trash() -> dict:
        return {"items": op(ops.list_trash), "kept_days": trash.KEPT_DAYS}

    @app.post("/api/files/trash/restore")
    def restore_from_trash(body: TrashItems) -> dict:
        return {"paths": [str(p) for p in op(ops.restore_from_trash, body.ids)]}

    @app.post("/api/files/trash/delete")
    def delete_from_trash(body: TrashItems) -> dict:
        return {"deleted": op(ops.delete_from_trash, body.ids)}

    @app.delete("/api/files/trash")
    def empty_trash() -> dict:
        return {"deleted": op(ops.empty_trash)}
