"""Downloading a model (docs/ai/models/model-store.md): each file into `<name>.part` beside
where it goes, continued from where it stopped with a ranged request, checked against its SHA-256
when the hub gave one (its SHA-256 counted when it didn't, and a GGUF file checked to be one),
or a Git repository's file in Git itself against its blob's id (`git_downloads`), then moved into
place, over the one there when it's `replace`d (a file that changed since it was
downloaded). What a download is (where from, and its files) is kept beside its parts in
`<model>.download.json`, so one that was stopped, or that the engine's stopping ended, is listed
and resumed later."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from .. import counted, web
from ..messages import Message, Said
from . import civitai, gguf, git_downloads, hub

PART = ".part"
NOTE = ".download.json"

# What's done of how much, and the step: ("download", bytes, of bytes) or ("check", bytes
# checked, of bytes).
Progress = Callable[[str, int, int], None]


class DownloadError(Said, Exception):
    pass


def note_path(folder: Path, name: str) -> Path:
    return folder / f"{name}{NOTE}"


def write_note(folder: Path, name: str, note: dict[str, Any]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    note_path(folder, name).write_text(json.dumps(note, indent=2))


def notes(folder: Path, within: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """The downloads not finished, each its note with `done`, the bytes there so far: those in
    `folder`, or in its folders `within` (an image model's, named by its folder and file)."""
    found = []
    globs = [f"{w}/*{NOTE}" for w in within] if within else [f"*{NOTE}"]
    for p in sorted(p for g in globs for p in folder.glob(g)) if folder.is_dir() else []:
        try:
            note = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(note, dict) or not note.get("files"):
            continue
        note["done"] = sum(_have(folder, f) for f in note["files"])
        found.append(note)
    return found


def _have(folder: Path, f: dict[str, Any]) -> int:
    whole, part = folder / f["file"], folder / (f["file"] + PART)
    if whole.is_file() and not f.get("replace"):
        return whole.stat().st_size
    return part.stat().st_size if part.is_file() else 0


def _left(folder: Path, f: dict[str, Any], git: bool) -> int:
    """The bytes of a file still to download: all of one Git fetches, which starts again."""
    size = int(f.get("size") or 0)
    done = (folder / f["file"]).is_file() and not f.get("replace")
    if git and f.get("oid") and not done:
        return size
    return max(size - _have(folder, f), 0)


def discard(folder: Path, name: str) -> bool:
    """Remove a download's parts and its note; False when there was none. Only parts in
    `folder` are removed, whatever the note says."""
    p = note_path(folder, name)
    try:
        note = json.loads(p.read_text())
    except (OSError, ValueError):
        return False
    for f in note.get("files", []):
        file = PurePosixPath(str(f.get("file", "")))
        if file.parts and not file.is_absolute() and ".." not in file.parts:
            (folder / (str(file) + PART)).unlink(missing_ok=True)
    p.unlink(missing_ok=True)
    return True


def short_of(folder: Path, need: int) -> dict[str, Any] | None:
    """When `folder`'s disk has fewer than `need` bytes free, what its refusal says: `need` and
    `free` in GB and the `folder`; None when there's room. A download's check, and a
    conversion's (`ConvertOps`)."""
    free = shutil.disk_usage(folder).free
    if free >= need:
        return None
    return {"need": f"{need / 1e9:.1f}", "free": f"{free / 1e9:.1f}", "folder": folder}


async def download(
    folder: Path,
    note: dict[str, Any],
    environ: Mapping[str, str],
    on_progress: Progress,
    tmp: Path | None = None,
    after: int = 0,
) -> list[Path]:
    """Download the files of `note` (each `{file, url, size, sha256}`, and `replace` to download
    one that's there again) into `folder`, continuing any begun; the note is removed once
    they're all there, each file's `sha256` set. A Git repository's note has `git`, and its
    files no `url`: each is asked of LFS, or fetched by Git through a clone in `tmp`. The
    files downloaded. Refused before it's begun without room for them in `folder`, and `after`
    bytes more for what's made of them there (a conversion's files) while any is left to
    download. A disk's error (it's full, or can't be written) is a `DownloadError` too, so it's
    said."""
    try:
        return await _download(folder, note, environ, on_progress, tmp, after)
    except OSError as e:
        raise DownloadError(
            "Couldn't download {name}: {error}", name=note["name"], error=e.strerror or e
        ) from e
    except hub.SourceError as e:  # a Git repository's, asked for a link or a file
        raise DownloadError(Message.taken(str(e), e.said())) from e


async def _download(
    folder: Path,
    note: dict[str, Any],
    environ: Mapping[str, str],
    on_progress: Progress,
    tmp: Path | None,
    after: int,
) -> list[Path]:
    total = sum(int(f.get("size") or 0) for f in note["files"])
    git = bool(note.get("git"))
    need = sum(_left(folder, f, git) for f in note["files"])
    # A file Git fetches is in its clone too while it's copied out, one at a time.
    clone = max((_left(folder, f, git) for f in note["files"] if git and f.get("oid")), default=0)
    if clone and tmp is not None:
        tmp.mkdir(parents=True, exist_ok=True)
        if tmp.stat().st_dev == folder.stat().st_dev:
            need += clone
        elif said := short_of(tmp, clone):
            raise DownloadError(
                "Downloading {name} by Git needs {need} GB free in {folder} for its clone, and "
                "it has {free} GB.",
                name=note["name"],
                **said,
            )
    # All downloaded (a conversion gone on with), it's the conversion's own check, from headers.
    after = after if need else 0
    if (said := short_of(folder, need + after)) and after:
        raise DownloadError(
            "Downloading and converting {name} needs {need} GB more free in {folder}, and it "
            "has {free} GB.",
            name=note["name"],
            **said,
        )
    if said:
        raise DownloadError(
            "Downloading {name} needs {need} GB more free in {folder}, and it has {free} GB.",
            name=note["name"],
            **said,
        )
    done = 0
    out = []
    for f in note["files"]:
        target = folder / f["file"]
        if f.get("replace") or not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)  # a model's to convert, in its own
            on_bytes = lambda n, d=done: on_progress("download", d + n, total)  # noqa: E731
            if git and f.get("oid"):
                assert tmp is not None
                part = target.parent / (target.name + PART)
                await git_downloads.fetch(note, f, part, on_bytes, environ, tmp)
            else:
                await _one(f, target, on_bytes, environ, note)
            await _check(f, target, lambda n, d=done: on_progress("check", d + n, total))
            (target.parent / (target.name + PART)).rename(target)
            if f.pop("replace", None):  # so going on doesn't download it a third time
                write_note(folder, note["name"], note)
        done += target.stat().st_size
        out.append(target)
    note_path(folder, note["name"]).unlink(missing_ok=True)
    return out


async def _one(
    f: dict[str, Any],
    target: Path,
    on_bytes: Callable[[int], None],
    environ: Mapping[str, str],
    note: dict[str, Any],
) -> None:
    part = target.parent / (target.name + PART)
    size = int(f.get("size") or 0)
    have = part.stat().st_size if part.is_file() else 0
    if size and have >= size:
        return
    if note.get("git"):  # LFS's link, which expires, asked for as it starts or goes on
        url, sent = await git_downloads.link(note, f, environ)
    else:
        url = f["url"]
        sent = {**hub.token_headers(environ, url), **civitai.token_headers(environ, url)}
    headers = web.headers(sent, {"Range": f"bytes={have}-"} if have else None)
    try:
        async with (
            web.failures(url, 60.0),
            counted.client(60.0, guarded=hub.guarded(url)) as c,
            c.stream("GET", url, headers=headers) as res,
        ):
            if res.status_code == 416 and have:
                return
            if res.status_code >= 400:
                refused = hub.gated if note.get("hub") else civitai.refused
                said = refused(target.name, res.status_code, environ, url)
                raise DownloadError(
                    said
                    or Message(
                        "{url} answered {status} {reason}",
                        url=web.shown(url),
                        status=str(res.status_code),
                        reason=res.reason_phrase,
                    )
                )
            if res.status_code != 206:  # the server started over
                have = 0
            got = have
            with part.open("ab" if have else "wb") as out:
                async for chunk in res.aiter_bytes(web.PIECE):
                    await web.write(out, chunk)
                    got += len(chunk)
                    on_bytes(got)
    except web.WebError as e:
        raise DownloadError("Couldn't download {name}: {error}", name=target.name, error=e) from e
    if size and got != size:
        raise DownloadError(
            "{name} stopped at {got} of {size} bytes: add it again to go on",
            name=target.name,
            got=f"{got:,}",
            size=f"{size:,}",
        )


async def _check(f: dict[str, Any], target: Path, on_bytes: Callable[[int], None]) -> None:
    """Check a file against its SHA-256, or count it when there's none to check (a link's), a
    GGUF file's then checked to be one: a link can answer with a page rather than the model."""
    part = target.parent / (target.name + PART)
    loop = asyncio.get_running_loop()
    if not f.get("sha256") and target.name.lower().endswith(".gguf"):
        with part.open("rb") as src:
            start = src.read(len(gguf.MAGIC))
        if start != gguf.MAGIC:
            part.unlink(missing_ok=True)
            raise DownloadError(
                "{name} isn't a GGUF file (the link gave something else), so it was discarded",
                name=target.name,
            )

    oid = f.get("oid")
    git = git_downloads.object_id(oid, part.stat().st_size) if oid else None

    def digest() -> str:
        h = hashlib.sha256()
        n = 0
        with part.open("rb") as src:
            while block := src.read(8 * 1024 * 1024):
                h.update(block)
                if git is not None:
                    git.update(block)
                n += len(block)
                loop.call_soon_threadsafe(on_bytes, n)
        return h.hexdigest()

    got = await asyncio.to_thread(digest)
    if git is not None and git.hexdigest() != oid:
        part.unlink(missing_ok=True)
        raise DownloadError(
            "{name} isn't what the repository has (Git's id for it doesn't match), so it was "
            "discarded: add it again to download it afresh",
            name=target.name,
        )
    if not f.get("sha256"):
        f["sha256"] = got
    elif got != f["sha256"]:
        with contextlib.suppress(OSError):
            part.unlink()
        raise DownloadError(
            "{name} isn't what the hub has (its checksum doesn't match), so it was discarded: add "
            "it again to download it afresh",
            name=target.name,
        )
