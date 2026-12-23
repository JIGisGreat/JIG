"""Downloading a model from a Git repository (docs/ai/models/model-store.md#models-from-git), at the
commit it was listed at. A file in LFS is downloaded as a hub's is, through a link its batch API
gives, asked for each time the file starts or goes on, since those links expire; a file committed
into Git itself is fetched by Git into a clone without contents in the cache's `tmp/`, removed
after, its progress what Git has received, stopped with everything Git started, and given up when
nothing comes for `STALL` seconds; then it's checked against Git's own id for it, as Git can't
continue one.

A download's note keeps the repository as `git` (`{url, repo, commit}`), and each file in Git
itself its blob's `oid`; its record of where it came from keeps the commit, and the card read
from the repository's README (its first paragraph, and the licence and base model its front
matter names, as Hugging Face's cards have them). The README is the repository's, so it's read
warily: its start alone, front matter without YAML's aliases, and each field short."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import yaml

from ..git import running
from . import git_lfs, git_models, hub, origins

README = "README.md"
# How much of a README is read for its card, the most of it that's front matter, and the most
# kept of a field.
README_READ = 256 * 1024
FRONT_MATTER = 64 * 1024
FIELD = 300
# How long a fetch by Git may receive nothing before it's given up, and how often it's watched.
STALL = 120.0
WATCH = 0.5


def noted(found: git_models.Listing) -> dict[str, Any]:
    """What a download's note keeps of the repository, to download from it later."""
    return {"url": found.src.git, "repo": found.src.repo, "commit": found.commit}


def source(note: dict[str, Any]) -> hub.Source:
    g = note["git"]
    return hub.Source(git=g["url"], repo=g["repo"], revision=g["commit"])


def in_git(f: dict[str, Any]) -> dict[str, Any]:
    """What a note keeps of a listed file to fetch it from Git: its blob's id, when it's in Git
    itself rather than in LFS."""
    return {"oid": f["oid"]} if f.get("oid") and not f.get("sha256") else {}


async def origin(found: git_models.Listing) -> dict[str, Any]:
    """The record's commit and card, read while the listing's clone is there."""
    return {"revision": found.commit, "card": await card(found)}


async def card(found: git_models.Listing) -> dict[str, Any] | None:
    """The README's details: None when there's none, or nothing in it to keep. Never raises: a
    card is a nicety."""
    try:
        text = await git_models.read_text(found, f"{found.commit}:{README}")
    except hub.SourceError:
        return None
    return await asyncio.to_thread(details, text)


def details(text: str) -> dict[str, Any] | None:
    """A README's card, from its start: None when there's nothing in it to keep."""
    text = text[:README_READ]
    data = _front_matter(text)
    licence = _field(data.get(origins.HUB_LICENCE))
    if licence == "other":
        licence = _field(data.get(f"{origins.HUB_LICENCE}_name")) or licence
    found = {
        "licence": licence,
        "base_model": _field(data.get("base_model")),
        "description": origins.summary(text),
        "trigger_words": [],
    }
    return found if any(found.values()) else None


class _NoAliases(yaml.SafeLoader):
    """YAML without aliases, which let a few lines stand for more than memory holds."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("a README's front matter can't use aliases")
        return super().compose_node(parent, index)


def _front_matter(text: str) -> dict[str, Any]:
    if not text.startswith("---\n"):
        return {}
    front = text[4:].split("\n---\n", 1)[0]
    if len(front) > FRONT_MATTER:
        return {}
    try:
        got = yaml.load(front, Loader=_NoAliases)  # noqa: S506 (a SafeLoader, without aliases)
    except yaml.YAMLError:
        return {}
    return got if isinstance(got, dict) else {}


def _field(value: Any) -> str | None:
    """A front matter's field as text, when it's text or a list of it, cut short."""
    plain = (str, int, float)
    if isinstance(value, list):
        value = [v for v in value[:20] if isinstance(v, plain)]
    elif not isinstance(value, plain):
        return None
    text = origins.field_text(value)
    return text[:FIELD] if text else None


async def link(
    note: dict[str, Any], f: dict[str, Any], environ: Mapping[str, str]
) -> tuple[str, dict[str, str]]:
    """A file in LFS's link and the headers to send with it, asked for afresh."""
    got = (await git_lfs.links(source(note), environ, [f]))[f["sha256"]]
    return got["href"], got["header"]


async def fetch(
    note: dict[str, Any],
    f: dict[str, Any],
    part: Path,
    on_bytes: Callable[[int], None],
    environ: Mapping[str, str],
    tmp: Path,
) -> None:
    """Fetch a file in Git itself into `part`, from the start, through a clone in `tmp`."""
    async with git_models.listing(source(note), environ, tmp, files=False) as found:
        await _fetched(found, f, on_bytes)
        got = 0
        with part.open("wb") as out:
            async with git_models.blob(found, f) as chunks:
                async for chunk in chunks:
                    out.write(chunk)
                    got += len(chunk)
        on_bytes(got)


async def _fetched(found: git_models.Listing, f: dict[str, Any], on_bytes: Callable[[int], None]):
    """Have Git fetch a blob into the clone, its progress the pack it writes (kept as a pack, not
    unpacked in memory), stopped when cancelled or when it stalls."""
    packs = found.folder / ".git" / "objects" / "pack"
    before = _received(packs)
    size = int(f.get("size") or 0)
    args = ["-c", "fetch.unpackLimit=1", "fetch", "-q", "--no-tags", "--no-write-fetch-head"]
    args += ["--filter=blob:none", "--end-of-options", found.src.git, f["oid"]]
    task = asyncio.ensure_future(running.git(args, found.folder, found.env))
    last, still = -1, 0.0
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=WATCH)
            now = _received(packs) - before
            if now != last:
                last, still = now, 0.0
                on_bytes(min(now, size) if size else now)
            elif (still := still + WATCH) >= STALL:
                raise hub.SourceError(
                    "Git received nothing of {path} for {seconds} s, so it was stopped",
                    path=f["path"],
                    seconds=f"{STALL:g}",
                )
        task.result()
    except running.GitError as e:
        raise hub.SourceError("Git couldn't fetch {path}: {error}", path=f["path"], error=e) from e
    finally:
        if not task.done():  # stopped: the fetch and what it started end with it
            task.cancel()
            with contextlib.suppress(BaseException):
                await task


def _received(packs: Path) -> int:
    """The bytes of the packs in a clone, the one being received too."""
    n = 0
    for p in packs.glob("*pack*") if packs.is_dir() else []:
        if p.suffix == ".pack" or p.name.startswith("tmp_pack_"):
            with contextlib.suppress(OSError):
                n += p.stat().st_size
    return n


def object_id(oid: str, size: int) -> Any:
    """Git's id of a blob of `size` bytes, counted as its bytes are given to `update`: SHA-1, or
    SHA-256 for a repository that uses it."""
    h = hashlib.sha256() if len(oid) == 64 else hashlib.sha1()
    h.update(f"blob {size}\0".encode())
    return h
