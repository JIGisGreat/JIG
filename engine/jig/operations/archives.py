"""Archives and encryption (docs/editors/file-browser/nodes.md#archives-and-encryption): compressing
and extracting, and encrypting with a passphrase, as age does."""

from __future__ import annotations

from pathlib import Path

from .. import archives, encrypting, files
from .base import Cause, Invalid, OperationsBase


class ArchiveOps(OperationsBase):
    # The nodes' If Exists (`files.REPLACE`) is in place of `overwrite`, as Write File's is.

    @staticmethod
    def _replacing(
        target: Path, overwrite: bool, if_exists: str | None, padding: int, delimiter: str
    ) -> tuple[Path, bool]:
        """Where a whole new file or folder goes, numbered for If Exists Number, and whether it
        may replace what's there."""
        if if_exists is None:
            return target, overwrite
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        if if_exists == "number":
            target = files.numbered(target, padding, delimiter)
        if if_exists == "error" and (target.exists() or target.is_symlink()):
            raise FileExistsError(f"{target} exists and If Exists is Error")
        return target, if_exists == "overwrite"

    def compress(
        self,
        source: str | Path | list[str] | list[Path],
        format: str = "zip",
        folder: str | Path | None = None,
        name: str = "",
        overwrite: bool = False,
        cause: Cause | None = None,
        if_exists: str | None = None,
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """Compress a file or folder, or a list of several, into an archive
        (`archives.FORMATS`) in `folder` (default: where the first is) named `name` (default:
        one's own name and the format's extension, several's "Archive" and it)."""
        given = source if isinstance(source, list) else [source]
        srcs = archives.outermost([self.path(x) for x in given])
        if not srcs:
            raise Invalid("Nothing to compress")
        ext = "." + format if format in dict(archives.FORMATS) else ""
        default = srcs[0].name if len(srcs) == 1 else "Archive"
        dest = files.destination(srcs[0], self._folder(folder), name or default + ext)
        with self._fs():
            dest, overwrite = self._replacing(dest, overwrite, if_exists, padding, delimiter)
            self._keep_out(cause, *srcs, dest, holding=True)
            made = self._made(dest)
            target = archives.compress(srcs[0] if len(srcs) == 1 else srcs, dest, format, overwrite)
        what = str(srcs[0]) if len(srcs) == 1 else f"{len(srcs)} files and folders"
        self._files_changed(f"Compressed {what} into {target}", cause, target, made=made)
        return target

    def extract(
        self,
        archive: str | Path,
        folder: str | Path | None = None,
        overwrite: bool = False,
        cause: Cause | None = None,
    ) -> tuple[Path, list[Path]]:
        """Extract an archive into `folder`, or beside it (`archives.extract`): where its
        contents went, and what's at their top."""
        src = self.path(archive)
        into = self._folder(folder)
        beside = src.parent / archives.stem(src.name)
        self._keep_out(cause, src, into or beside, holding=True)
        made = self._made(into or beside)
        with self._fs():
            # What's at its top too: an archive holding `.jig-trash` would write the trash.
            where, contents = archives.extract(
                src, into, overwrite, lambda p: self._keep_out(cause, p)
            )
        self._files_changed(f"Extracted {src} into {where}", cause, where, *contents, made=made)
        return where, contents

    def encrypt_file(
        self,
        path: str | Path,
        passphrase: str,
        folder: str | Path | None = None,
        name: str = "",
        overwrite: bool = False,
        cause: Cause | None = None,
        if_exists: str | None = None,
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """Encrypt a file or folder with a passphrase, as age does, into `folder` (default: where
        it is) as `name` (default: `encrypting.encrypted_name`). The passphrase is never logged."""
        src = self.path(path)
        with self._fs():
            dest = files.destination(
                src, self._folder(folder), name or encrypting.encrypted_name(src)
            )
            dest, overwrite = self._replacing(dest, overwrite, if_exists, padding, delimiter)
            self._keep_out(cause, src, dest, holding=True)
            made = self._made(dest)
            target = encrypting.encrypt(src, dest, passphrase, overwrite)
        self._files_changed(f"Encrypted {src} into {target}", cause, target, made=made)
        return target

    def decrypt_file(
        self,
        path: str | Path,
        passphrase: str,
        folder: str | Path | None = None,
        name: str = "",
        overwrite: bool = False,
        cause: Cause | None = None,
        if_exists: str | None = None,
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """Decrypt a file encrypted with a passphrase into `folder` (default: where it is) as
        `name` (default: `encrypting.decrypted_name`); a `.tar.age` comes back as a folder."""
        src = self.path(path)
        with self._fs():
            dest = files.destination(
                src, self._folder(folder), name or encrypting.decrypted_name(src)
            )
            dest, overwrite = self._replacing(dest, overwrite, if_exists, padding, delimiter)
            self._keep_out(cause, src, dest, holding=True)
            made = self._made(dest)
            target = encrypting.decrypt(src, dest, passphrase, overwrite)
        self._files_changed(f"Decrypted {src} into {target}", cause, target, made=made)
        return target
