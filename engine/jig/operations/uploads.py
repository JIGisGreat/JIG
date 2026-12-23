"""Opening a file to inspect or import (docs/library/sharing/importing.md), and files dropped on
the window to import: their bytes as they are, kept in the cache's `uploads/` until they're
imported or the Import dialog closes, and cleared after a day if neither happens (swept at
start-up and every ten minutes, and emptied by Delete Everything). A file imported from a path
is copied there too while it's open, so what's checked is what's imported."""

from __future__ import annotations

import contextlib
import json
import re
import time
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from .. import files, sharing
from .base import Cause, Invalid, NotFound, OperationsBase

UPLOAD_ID = re.compile(r"[0-9a-f]{32}")
# How long an upload nobody imported or closed is kept.
KEPT = 24 * 3600


class UploadOps(OperationsBase):
    @property
    def _uploads(self) -> Path:
        return self.paths.cache / "uploads"

    def _upload(self, upload: str) -> Path:
        """An upload's file: `<id>`, or `<id>.md` for a prompt's Markdown file."""
        if not UPLOAD_ID.fullmatch(upload):
            raise Invalid("no upload {upload}", upload=repr(upload))
        for path in (self._uploads / upload, self._uploads / f"{upload}.md"):
            if path.is_file():
                return path
        raise NotFound("that file is gone: drop it again")

    async def receive_upload(self, chunks: AsyncIterator[bytes], name: str = "") -> dict[str, str]:
        """Keep a dropped file's bytes to inspect and import. `name`, its file's: one ending in
        .md is a prompt. Returns its id."""
        self.sweep_uploads()
        upload = uuid.uuid4().hex
        target = self._uploads / (upload + (".md" if name.lower().endswith(".md") else ""))
        fd, tmp = files.temporary(target)
        size = 0
        try:
            with open(fd, "wb") as f:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > sharing.MAX_SIZE:
                        raise Invalid("it's too big to import")
                    f.write(chunk)
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
        return {"upload": upload}

    def open_upload(self, upload: str, name: str = "") -> sharing.Package:
        """A dropped file, opened to inspect or import, by the `name` it was dropped with: a
        prompt's Markdown file is named by it. Close it when done."""
        path = self._upload(upload)
        try:
            pkg = sharing.open_file(path, name)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        pkg.name = name  # not its id
        return pkg

    def forget_upload(self, upload: str) -> None:
        """Remove a dropped file: it was imported, or the Import dialog closed."""
        with contextlib.suppress(NotFound):
            self._upload(upload).unlink(missing_ok=True)

    def sweep_uploads(self, kept: float = KEPT) -> None:
        """Remove the uploads older than `kept` seconds: nobody imported them or closed the
        dialog (the engine stopped, say). With 0, all of them."""
        if not self._uploads.is_dir():
            return
        now = time.time()
        for f in self._uploads.iterdir():
            try:
                if f.is_file() and now - f.stat().st_mtime >= kept:
                    f.unlink()
            except OSError:
                continue

    # ── Opening a file to inspect or import ──────────────────────────────────────

    def open_package(self, path: str | Path, cause: Cause | None = None) -> sharing.Package:
        """A JIG file opened to inspect or import (`sharing.open_file`): a zip, a JSON package or
        document, or a prompt's Markdown file. Read once, into a copy of JIG's own beside the
        dropped files (`private_copy`), which is what's checked, imported and kept, and removed
        when it's closed. Close it when done."""
        target = self._reading(path, cause)
        with self._fs():
            copy = None
            try:
                copy, fingerprint = sharing.private_copy(target, self._uploads)
                pkg = sharing.open_file(copy, target.name, fingerprint)
            except BaseException as e:
                if copy is not None:
                    copy.unlink(missing_ok=True)
                if isinstance(e, sharing.PackageError):
                    raise Invalid("{name}: {error}", name=target.name, error=e) from e
                raise
            pkg.temporary = True
            return pkg

    async def import_file(
        self,
        path: str | Path,
        conflict: str = "ask",
        cause: Cause | None = None,
        *,
        backgrounds: bool = True,
        fingerprint: str = "",
        update: bool = False,
    ) -> dict[str, Any]:
        """Import a JIG file (`import_package`) from a path, as the Import File node does: only
        one a trusted signer signed, never with `allow_untrusted`, which only the user gives
        (docs/library/sharing/signing.md#checked-at-import); with `fingerprint`, only that file.
        With `update`, it updates what an earlier version brought (`update_package`)."""
        with self.open_package(path, cause) as pkg:
            if update:
                return await self.update_package(
                    pkg, conflict, cause, backgrounds=backgrounds, fingerprint=fingerprint
                )
            return await self.import_package(
                pkg, conflict, cause, backgrounds=backgrounds, fingerprint=fingerprint
            )

    @staticmethod
    def read_text_package(text: str, name: str = "") -> sharing.Package:
        """A file's text, given rather than read: JSON, or a prompt's Markdown (`name` ends in
        .md)."""
        fingerprint = sharing.file_fingerprint(text.encode())
        try:
            if name.lower().endswith(".md"):
                pkg = sharing.opened(sharing.prompt_file(text, name[:-3]), fingerprint)
            else:
                pkg = sharing.opened(json.loads(text), fingerprint)
        except json.JSONDecodeError as e:
            raise Invalid("it isn't JSON") from e
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        pkg.original = text.encode()
        return pkg

    @staticmethod
    def _opened(source: Any) -> sharing.Package:
        """What's imported or inspected: an opened file, or a file's contents as JSON."""
        if isinstance(source, sharing.Package):
            return source
        try:
            pkg = sharing.opened(source)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        pkg.original = json.dumps(source, indent=2).encode()
        return pkg
