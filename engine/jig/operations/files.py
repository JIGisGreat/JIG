"""Files and folders and downloads (docs/editors/file-browser/README.md); archives are
`archives.py`."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .. import (
    age,
    files,
    search,
    web,
)
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    Taken,
    Unavailable,
    WrongPassphrase,
    _os_message,
    describe,
    user,
)
from .errors import Changed


class FileOps(OperationsBase):
    # ── Files (docs/editors/file-browser/README.md) ─────────────────────────────────

    @contextmanager
    def _fs(self) -> Iterator[None]:
        """Filesystem errors as operation errors, with the message the user needs."""
        try:
            yield
        except FileNotFoundError as e:
            raise NotFound(_os_message(e)) from e
        except files.Taken as e:
            raise Taken(str(e), e.path) from e
        except age.WrongPassphrase as e:
            raise WrongPassphrase(str(e)) from e
        except (OSError, ValueError) as e:  # exists, is a folder, permission, not text, …
            raise Invalid(_os_message(e)) from e

    def _files_changed(
        self, message: str, cause: Cause | None, *changed: Path | None, made: Path | None = None
    ) -> None:
        """Log a change to files and announce the folders it touched, so browsers showing them
        refresh, and the paths, so open texts follow. `made`: what it added (`_made`), which
        joins the cause's project (docs/library/projects.md#being-in-a-project)."""
        self._done(message, cause)
        touched = [p for p in (*changed, made) if p is not None]
        # The watcher hears it too, a moment later: announced once
        # (docs/architecture/file-watching.md#how).
        self._wrote_files(cause, *touched)
        folders = sorted({str(p.parent) for p in touched} | {str(p) for p in touched})
        self._changed("files", paths=folders, by=describe(cause or user()))
        if made is not None:
            self._join_made(cause, paths=[made])

    def list_folder(
        self,
        folder: str | Path,
        cause: Cause | None = None,
        offset: int = 0,
        limit: int = 0,
        **filters: Any,
    ) -> dict[str, Any]:
        """A folder's metadata and a page of its entries (`files.list_page` for the filters and
        the order), from `offset`, at most `limit` (0: all), with how many there are in all
        (`total`). The files folder is made the first time it's looked at."""
        if (
            filters.get("exclude_types")
            and filters.get("show") != "folders"
            and files.names_every_type(filters.get("types") or "")
        ):
            # Leaving out every type would list no file, which reads as an empty folder (Show
            # Folders filters no file by type, so it lists as before).
            raise Invalid(
                "Exclude Types can't leave out every type: turn it off to keep every file, or "
                "set Show to Folders to list only folders"
            )
        path = self.path(folder)
        self._keep_out(cause, path, holding=bool(filters.get("recursive")), reading=True)
        with self._fs():
            if path == self.paths.files:
                path.mkdir(parents=True, exist_ok=True)
            entries, total = files.list_page(path, offset=offset, limit=limit, **filters)
            return {
                "folder": files.describe(path),
                "entries": entries,
                "offset": offset,
                "total": total,
            }

    def _reading(self, path: str | Path, cause: Cause | None) -> Path:
        target = self.path(path)
        self._keep_out(cause, target, reading=True)
        return target

    def file_info(self, path: str | Path, cause: Cause | None = None) -> dict[str, Any]:
        """Metadata for a path, with `exists`; nothing there isn't an error."""
        with self._fs():
            return files.info(self._reading(path, cause))

    def read_text_file(
        self, path: str | Path, encoding: str = "auto", cause: Cause | None = None
    ) -> files.Decoded:
        """A text file's contents and encoding: `auto` detects it (`files.decode`)."""
        with self._fs():
            return files.read_text(self._reading(path, cause), encoding)

    def read_file(self, path: str | Path, cause: Cause | None = None) -> bytes:
        with self._fs():
            return files.read_bytes(self._reading(path, cause))

    def file_to_send(self, path: str | Path, cause: Cause | None = None) -> Path:
        """A file to send as it is, read in pieces or byte ranges rather than whole (a video
        that seeks): checked as reading it is, and there, readable and not a folder."""
        target = self._reading(path, cause)
        with self._fs():
            if target.is_dir():
                raise IsADirectoryError(f"{target} is a folder, not a file")
            target.open("rb").close()  # there, and readable, before the answer starts
        return target

    def hash_file(
        self, path: str | Path, algorithm: str = "sha256", cause: Cause | None = None
    ) -> str:
        """A file's hash in hex (`files.HASHES`)."""
        with self._fs():
            return files.hash_file(self._reading(path, cause), algorithm)

    def write_file(
        self,
        path: str | Path,
        data: str | bytes,
        overwrite: bool = True,
        cause: Cause | None = None,
        if_exists: str | None = None,
        separator: str = "",
        padding: int = 3,
        delimiter: str = ".",
        encoding: str = "utf-8",
        expect: str | None = None,
    ) -> Path:
        """Write text (in `encoding`, `files.ENCODINGS`) or bytes to a file, atomically, making
        folders as needed. `if_exists` (`files.IF_EXISTS`, in place of `overwrite`) can also
        number the name, or add text to the end or the start of what's there, `separator`
        between (a new line when there's none), in the file's own encoding. Number puts
        `delimiter` before the number. With `expect`, the SHA-256 the file must still have,
        a file changed since (or gone) is left as it is (`Changed`): an editor's undo writing
        back what was there. Returns the file written, which Number may have renamed."""
        target = self.path(path)
        mode = if_exists or ("overwrite" if overwrite else "error")
        if mode not in files.IF_EXISTS:
            raise Invalid(
                "If Exists is one of {list}, not {mode}",
                list=", ".join(files.IF_EXISTS),
                mode=repr(mode),
            )
        self._keep_out(cause, target)
        if expect is not None:
            with self._fs():
                same = target.is_file() and files.hash_file(target) == expect.lower()
            if not same:
                raise Changed(
                    "“{name}” has been changed since, so it was left as it is",
                    target,
                    name=target.name,
                )
        with self._fs():
            if mode == "number":
                target = files.numbered(target, padding, delimiter)
            existed = target.exists()
            if existed and mode in ("append", "prepend"):
                if not isinstance(data, str):
                    raise ValueError("only text can be added to a file")
                old, encoding = files.read_text(target)
                first, last = (old, data) if mode == "append" else (data, old)
                data = files.joined(first, last, separator)
            if existed and mode == "error":
                if not if_exists:
                    raise files.Taken(target)
                raise FileExistsError(f"{target} exists and If Exists is Error")
        made = self._made(target)
        with self._fs():
            if isinstance(data, str):
                files.write_text(target, data, encoding=encoding)
            else:
                files.write_bytes(target, data)
        verb = "Added to" if existed and mode in ("append", "prepend") else "Saved"
        self._files_changed(f"{verb if existed else 'Made'} {target}", cause, target, made=made)
        return target

    def copy_file(
        self,
        source: str | Path,
        folder: str | Path | None = None,
        name: str = "",
        overwrite: bool = False,
        cause: Cause | None = None,
    ) -> Path:
        """Copy a file or folder into `folder` (default: where it is) as `name` (default: its
        own name)."""
        src = self.path(source)
        dest = files.destination(src, self._folder(folder), name)
        self._keep_out(cause, src, holding=True, reading=True)
        self._keep_out(cause, dest, holding=True)
        made = self._made(dest)
        with self._fs():
            target = files.copy(src, dest, overwrite)
        self._files_changed(f"Copied {src} to {target}", cause, target, made=made)
        return target

    def move_file(
        self,
        source: str | Path,
        folder: str | Path | None = None,
        name: str = "",
        overwrite: bool = False,
        cause: Cause | None = None,
    ) -> Path:
        """Move a file or folder into `folder`, or rename it (`name`), or both."""
        src = self.path(source)
        dest = files.destination(src, self._folder(folder), name)
        self._keep_out(cause, src, dest, holding=True)
        made = self._made(dest)
        with self._fs():
            target = files.move(src, dest, overwrite)
        verb = "Renamed" if target.parent == src.parent else "Moved"
        self._files_changed(f"{verb} {src} to {target}", cause, src, target, made)
        self._files_moved(src, target, cause)
        return target

    def delete_file(
        self,
        path: str | Path,
        contents: bool = False,
        cause: Cause | None = None,
        permanently: bool = False,
    ) -> Path:
        """Delete a file, or a folder (with `contents`, one that isn't empty): into JIG's trash
        (`trash_file`), or with `permanently` for good."""
        if not permanently:
            self.trash_file(path, contents, cause)
            return self.path(path)
        target = self.path(path)
        self._keep_out(cause, target, holding=True)
        with self._fs():
            files.delete(target, contents)
        self._files_changed(f"Deleted {target}", cause, target)
        self._files_gone(target, cause=cause)
        return target

    def make_folder(self, path: str | Path, cause: Cause | None = None) -> Path:
        target = self.path(path)
        self._keep_out(cause, target)
        made = self._made(target)
        with self._fs():
            existed = target.is_dir()
            files.make_folder(target)
        if not existed:
            self._files_changed(f"Made the folder {target}", cause, target, made=made)
        return target

    async def download(
        self,
        url: str,
        folder: str = "",
        name: str = "",
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        headers: Any = None,
        timeout: float = 30.0,
        on_progress: Callable[[int, int | None], None] | None = None,
        cause: Cause | None = None,
    ) -> tuple[Path, int, str]:
        """Download what a web address gives into `folder` as `name`, as the save nodes take
        them (default name: the server's, `web.file_name`), written beside it and renamed into
        place once it's all there. A page that starts the download in a browser gives the file it
        leads to (`web.stream`). `if_exists` is overwrite, number or error.
        `on_progress` gets the bytes received and how many are coming, when the server says.
        Returns the file, its size and its content type. The address is logged without its
        query, which can hold a key."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        try:
            async with web.stream(
                url, web.headers(headers), timeout, file=True, guarded=True
            ) as res:
                given = name if name.strip() else web.file_name(res)
                with self._fs():
                    target = files.join(self.paths.files, folder, given)
                    if if_exists == "number":
                        target = files.numbered(target, padding, delimiter)
                    self._keep_out(cause, target)
                    files.check_replace(target, if_exists)
                    made = self._made(target)
                    fd, tmp = files.temporary(target)
                total = int(res.headers.get("content-length") or 0) or None
                size = 0
                try:
                    with os.fdopen(fd, "wb") as f:
                        async for chunk in res.aiter_bytes(web.PIECE):
                            await web.write(f, chunk)
                            size += len(chunk)
                            if on_progress:
                                on_progress(res.num_bytes_downloaded, total)
                    with self._fs():
                        # Made meanwhile: still not over it when If Exists is Error.
                        files.check_replace(target, if_exists)
                        files.publish(tmp, target)
                finally:
                    tmp.unlink(missing_ok=True)
                kind = web.content_type(res)
        except web.WebError as e:
            raise Unavailable(str(e)) from e
        # Read later, it counts as read from outside (docs/architecture/safeguards/untrusted-
        # content.md#what-counts-as-outside).
        self.came_from_outside(target, {"url": web.shown(str(res.url))})
        self._files_changed(
            f"Downloaded {web.shown(str(res.url))} to {target}", cause, target, made=made
        )
        return target, size, kind

    async def search_web(
        self,
        query: str,
        count: int = 10,
        time_range: str = "any",
        language: str = "",
        safe_search: str = "moderate",
        timeout: float = 30.0,
    ) -> list[dict[str, str]]:
        """Search the web through the provider set up in Preferences (`JIG_SEARCH_PROVIDER`,
        `search.search`): a SearXNG server, Tavily, or DuckDuckGo's page when it's chosen.
        Tavily's, which are paid for, count against the day's limit
        (docs/architecture/safeguards/what-goes-out.md#spending)."""
        s = self.settings()
        paid = search.provider(s.search_provider, s.searxng_url, s.tavily_api_key) == "tavily"
        if paid and self.budget("searches").full():
            raise Unavailable(
                "Web Search has used today's limit of paid searches: raise it in Preferences › "
                "Account › Limits, or wait until tomorrow"
            )
        try:
            found = await search.search(
                query,
                count=count,
                time_range=time_range,
                language=language,
                safe_search=safe_search,
                timeout=timeout,
                chosen=s.search_provider,
                searxng=s.searxng_url,
                tavily_key=s.tavily_api_key,
            )
        except search.Invalid as e:
            raise Invalid(str(e)) from e
        except web.WebError as e:
            raise Unavailable(str(e)) from e
        if paid:
            self.budget("searches").spend(1)
        return found

    def search_service(self) -> str:
        """The name of the provider Web Search goes through now, empty for none."""
        s = self.settings()
        return search.service(search.provider(s.search_provider, s.searxng_url, s.tavily_api_key))

    def _made(self, target: Path) -> Path | None:
        """What a write to `target` adds where it lands, asked before it: the topmost of its
        folders that isn't there yet, below the files folder, or the target itself; None when
        it's there already."""
        top = target
        while not top.parent.exists() and top.parent not in (top.parent.parent, self.paths.files):
            top = top.parent
        return None if top.exists() else top
