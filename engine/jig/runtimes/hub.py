"""Where models come from (docs/ai/models/model-store.md): a repository on Hugging Face, or on
any hub that answers its API (a mirror, or one run privately), or a link to a GGUF or
safetensors file anywhere (Civitai's models are `civitai.py`'s).

A Hugging Face repository is a Git repository with its big files in LFS, but cloning one fetches
every quantization in it, tens of gigabytes; the Hub's API lists its files with their sizes and
SHA-256s, and each file is downloaded on its own from `/resolve/`, with ranged requests. So that
API is what JIG speaks, as Ollama, LM Studio and Hugging Face's own tools do, at `HF_ENDPOINT`
(huggingface.co unless set), with `HF_TOKEN` for gated repositories, the variables Hugging Face's
tools read. A pasted address on another host is asked as a hub first, then as a Git repository
(`git_models.py`, which GitHub's, GitLab's and Codeberg's addresses are at once), then taken as
a link.

The token goes to the hub `HF_ENDPOINT` names only, checked for each request's address: never to
another host a pasted address names, a hub or not, and `httpx` drops it when a download is
redirected to another host (the Hub's file storage)."""

from __future__ import annotations

import hashlib
import re
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

import httpx2 as httpx

from .. import counted, web
from ..messages import Message, Said
from . import gguf

HUB = "https://huggingface.co"
HUB_HOSTS = {"huggingface.co", "hf.co", "www.huggingface.co"}
# The most pages of a repository's files read (a thousand files a page).
MAX_PAGES = 10
# What a link to a model's file ends with: a GGUF model, or an image model's safetensors.
FILE_SUFFIXES = (".gguf", ".safetensors")


class SourceError(Said, Exception):
    pass


@dataclass
class Source:
    """What was pasted: a hub's repository (`hub`, `repo`, `revision`, and the `path` of a file
    or folder in it, or a quantization `tag` as `hf.co/owner/repo:Q4_K_M` gives one), a Git
    repository (`git`, its address, `git_models.py`'s, at `revision`, empty for its default
    branch), or a link to a file (`url`)."""

    hub: str = ""
    repo: str = ""
    revision: str = "main"
    path: str = ""
    tag: str = ""
    url: str = ""
    git: str = ""

    @property
    def shown(self) -> str:
        if self.url:
            return web.shown(self.url)
        if self.git:
            return f"{urlsplit(self.git).netloc}/{self.repo}"
        host = urlsplit(self.hub).netloc
        return f"{'hf.co' if host in HUB_HOSTS else host}/{self.repo}"

    def file_url(self, path: str) -> str:
        if self.url:
            return self.url
        return f"{self.hub}/{self.repo}/resolve/{quote(self.revision, safe='')}/{quote(path)}"


@dataclass
class Entry:
    """A model to download: one file, or the parts of one split in several."""

    name: str
    files: list[dict[str, Any]] = field(default_factory=list)
    # A vision model's projector (mmproj), downloaded with it so it can see.
    projector: dict[str, Any] | None = None

    @property
    def size(self) -> int:
        seeing = [self.projector] if self.projector else []
        return sum(int(f.get("size") or 0) for f in [*self.files, *seeing])


def guarded(url: str) -> bool:
    """Whether a request to `url` is checked as a Web node's is (`web_reach`): any address but
    the Hub's own and Civitai's. A repository, hub or link that was pasted can be anywhere."""
    from .civitai import HOSTS

    host = (urlsplit(url).hostname or "").lower()
    return host not in HUB_HOSTS and host not in HOSTS


def hub_address(environ: Mapping[str, str]) -> str:
    return (environ.get("HF_ENDPOINT") or "").strip().rstrip("/") or HUB


def token_headers(environ: Mapping[str, str], url: str) -> dict[str, str]:
    """`HF_TOKEN` as a request's header, for an address on the hub `HF_ENDPOINT` names only."""
    token = (environ.get("HF_TOKEN") or "").strip()
    if not token or not url.startswith(hub_address(environ) + "/"):
        return {}
    return {"Authorization": f"Bearer {token}"}


def parse(text: str, hub: str = HUB) -> Source:
    """What `text` names: `owner/repo`, `hf.co/owner/repo[:tag]`, a repository's or file's page
    on a hub (…/blob/main/file.gguf, …/tree/main/folder), or a link to a file."""
    text = text.strip()
    if not text:
        raise SourceError("Paste a repository (hf.co/owner/name) or a link to a model's file")
    if re.fullmatch(r"[\w.-]+/[\w.-]+(:[\w.-]+)?", text) and not text.lower().endswith(
        FILE_SUFFIXES
    ):
        repo, _, tag = text.partition(":")
        return Source(hub=hub, repo=repo, tag=tag)
    try:
        url = web.address(text)
    except web.WebError as e:
        raise SourceError(str(e)) from e
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    base = f"{parts.scheme}://{parts.netloc}"
    on_hub = host in HUB_HOSTS or base == hub or host == (urlsplit(hub).hostname or "")
    if host in HUB_HOSTS:  # through the hub set, a mirror when HF_ENDPOINT names one
        base = hub
    segs = [unquote(s) for s in parts.path.strip("/").split("/") if s]
    if on_hub and len(segs) >= 2:  # its repositories' addresses for Git, read as the hub's
        segs[1] = segs[1].removesuffix(".git")
    if len(segs) >= 2 and not (len(segs) == 2 and segs[1].lower().endswith(FILE_SUFFIXES)):
        repo, _, tag = f"{segs[0]}/{segs[1]}".partition(":")
        src = Source(hub=base, repo=repo, tag=tag)
        if len(segs) >= 4 and segs[2] in ("blob", "resolve", "tree"):
            src.revision, src.path = segs[3], "/".join(segs[4:])
            if segs[2] == "resolve" and not on_hub:
                return Source(url=url)
        elif len(segs) > 2 and not on_hub:
            return Source(url=url)
        return src
    if not on_hub:
        return Source(url=url)
    raise SourceError("“{text}” isn't a repository: it's named owner/name", text=text)


async def _get(url: str, headers: httpx.Headers, timeout: float = 30.0) -> web.Answer:
    return await web.request(
        "GET", url, headers=headers, timeout=timeout, fail_on_error=False, guarded=guarded(url)
    )


async def pinned(
    environ: Mapping[str, str], repo: str, revision: str, path: str, sha256: str, target: Path
) -> None:
    """File `path` of hub repository `repo` at commit `revision`, from the hub `HF_ENDPOINT`
    sets, saved as `target` once it's checked against its SHA-256: Speak Text's voices and the
    preprocessors' models. It's read as it comes into a part of its own beside `target`, so a
    file of hundreds of megabytes (DWPose's) isn't held, and two downloads of it don't meet; each
    piece is written and hashed in a thread, off the event loop. A WebError when it can't be
    downloaded, a ValueError when it isn't the file pinned."""
    src = Source(hub=hub_address(environ), repo=repo, revision=revision)
    url = src.file_url(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(f"{target.name}.{uuid.uuid4().hex[:8]}.part")
    digest = hashlib.sha256()
    try:
        async with web.stream(url, web.headers(token_headers(environ, url)), 120.0) as res:
            with part.open("wb") as out:
                async for chunk in res.aiter_bytes(web.PIECE):
                    await web.write(out, chunk, digest)
        if digest.hexdigest() != sha256:
            raise ValueError(f"{path} isn't the file pinned")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


async def files(src: Source, environ: Mapping[str, str]) -> list[dict[str, Any]]:
    """A repository's files, each `{path, size, sha256}` (the SHA-256 of a file kept in LFS,
    else None), from the Hub's API; a link's one file, its size as the server says."""
    if src.url:
        sent = web.headers(token_headers(environ, src.url))
        return [
            {"path": web.last_part(src.url), "size": await _length(src.url, sent), "sha256": None}
        ]
    found: list[dict[str, Any]] = []
    url: str | None = (
        f"{src.hub}/api/models/{src.repo}/tree/{quote(src.revision, safe='')}?recursive=true"
    )
    for _ in range(MAX_PAGES):
        if url is None:
            break
        try:
            res = await _get(url, web.headers(token_headers(environ, url)))
        except web.WebError as e:
            raise SourceError(str(e)) from e
        if res.status >= 400 or not isinstance(res.json(), list):
            raise SourceError(_refusal(src, res, environ))
        for f in res.json():
            if f.get("type") != "file":
                continue
            lfs = f.get("lfs") or {}
            found.append(
                {"path": f["path"], "size": int(f.get("size") or 0), "sha256": lfs.get("oid")}
            )
        url = _next(res)
    return found


def _next(res: web.Answer) -> str | None:
    m = re.search(r'<([^>]+)>;\s*rel="next"', res.headers.get("link", ""))
    return m[1] if m else None


def _refusal(src: Source, res: web.Answer, environ: Mapping[str, str]) -> str:
    """Why a hub didn't list a repository, in words."""
    where = src.shown
    token = bool(token_headers(environ, f"{src.hub}/"))
    said = res.json()
    said = said.get("error") if isinstance(said, dict) else None
    if said is None and urlsplit(src.hub).hostname not in HUB_HOSTS:
        return (
            f"{urlsplit(src.hub).netloc} isn't a model hub JIG can list (one that answers Hugging "
            "Face's API) or a Git repository, and the address isn't a link to a model's file"
        )
    if res.status == 401 and not token and "gated" in str(said or "").lower() + res.text.lower():
        return (
            f"{where} is gated: accept its terms on its page, then set HF_TOKEN under "
            "Preferences › Environment to an access token of yours"
        )
    if res.status in (401, 403) and token:
        return (
            f"{where} refused the token in HF_TOKEN: {said or res.reason}. Has it been granted "
            "access?"
        )
    if res.status in (401, 404):
        tail = "" if token else ", or is private (set HF_TOKEN under Preferences › Environment)"
        return f"There's no repository {where}{tail}"
    return f"{where} answered {res.status} {res.reason}" + (f": {said}" if said else "")


def gated(name: str, status: int, environ: Mapping[str, str], url: str) -> Message | None:
    """Why a hub refused a file at `url` (401 or 403), in words: a gated repository lists its
    files to anyone, and gives them only to a token whose owner accepted its terms. None for
    another status."""
    if status not in (401, 403):
        return None
    if not token_headers(environ, url):
        return Message(
            "{name} is gated: accept its terms on its page, then set HF_TOKEN under "
            "Preferences › Environment to an access token of yours",
            name=name,
        )
    return Message(
        "{name} refused the token in HF_TOKEN: has its owner accepted the repository's terms?",
        name=name,
    )


async def _length(url: str, sent: httpx.Headers) -> int:
    """A file's size, from a HEAD request; 0 when the server doesn't say."""
    try:
        async with web.failures(url, 30.0), counted.client(30.0, guarded=guarded(url)) as c:
            res = await c.head(url, headers=sent)
    except web.WebError as e:
        raise SourceError(str(e)) from e
    if res.status_code >= 400:
        raise SourceError(
            "{shown} answered {status_code} {reason}",
            shown=web.shown(url),
            status_code=res.status_code,
            reason=res.reason_phrase,
        )
    return int(res.headers.get("content-length") or 0)


def models(src: Source, listed: list[dict[str, Any]]) -> list[Entry]:
    """The GGUF models among a repository's files, a split one's parts as one: those within the
    folder or file pasted, and of the tag. A vision model's projector (mmproj) isn't one, but
    goes with each in its folder or the repository's top (`projector`). A name in more than one
    folder is listed once in each, named by its folder too (`Q4-model`), as it's saved."""
    by_name: dict[tuple[str, str], Entry] = {}
    seeing: dict[str, list[dict[str, Any]]] = {}
    for f in listed:
        path = f["path"]
        if not path.lower().endswith(".gguf"):
            continue
        if gguf.is_projector(path):
            seeing.setdefault(path.rsplit("/", 1)[0] if "/" in path else "", []).append(f)
            continue
        if src.path and not (path == src.path or path.startswith(src.path.rstrip("/") + "/")):
            continue
        if src.tag and gguf.quantization(path) != src.tag.upper():
            continue
        m = gguf.SHARD.search(path)
        if m and src.path == path and m[1] != "00001":
            continue
        folder = path.rsplit("/", 1)[0] if "/" in path else ""
        key = (folder, gguf.model_name(path))
        by_name.setdefault(key, Entry(key[1])).files.append(f)
    named: dict[str, int] = {}
    for _, name in by_name:
        named[name] = named.get(name, 0) + 1
    for (folder, name), e in by_name.items():
        e.files.sort(key=lambda f: f["path"])
        e.projector = projector(seeing.get(folder) or seeing.get("") or [])
        if named[name] > 1 and folder:  # the same name in two folders: each named by its own
            e.name = f"{folder.replace('/', '-')}-{name}"
    return sorted(by_name.values(), key=lambda e: e.size)


def chosen(found: list[Entry], want: str) -> list[Entry]:
    """The models `want` names, by their name, a file's path or their quantization (Q4_K_M);
    every one when it's empty."""
    return [
        e
        for e in found
        if not want
        or want in (e.name, *(f["path"] for f in e.files))
        or gguf.quantization(e.files[0]["path"]) == want.upper()
    ]


def saved_as(e: Entry, path: str) -> str:
    """The name a model's file is saved as: its own, or with its folder's before it when the
    model is named by its folder too (`models()`), so the models folder lists it by that name."""
    base = path.rsplit("/", 1)[-1]
    return e.name + base[len(gguf.model_name(base)) :]


# The projector a model is given when its repository has several, best first.
PROJECTOR_PRECISIONS = ("F16", "BF16", "Q8_0", "F32")


def projector(found: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Of a folder's projectors, the one a model downloads: by `PROJECTOR_PRECISIONS`, else the
    first."""

    def rank(f: dict[str, Any]) -> tuple[int, str]:
        words = re.split(r"[-.]", f["path"].rsplit("/", 1)[-1].upper())
        at = [i for i, p in enumerate(PROJECTOR_PRECISIONS) if p in words]
        return (at[0] if at else len(PROJECTOR_PRECISIONS), f["path"])

    return min(found, key=rank, default=None)


Reader = Callable[[AsyncIterator[bytes]], Awaitable[dict[str, Any]]]
# Why a host refused a file (401 or 403), in words; None to say its status.
Refusal = Callable[[str, int, Mapping[str, str], str], Message | None]
# A listed file's header, read by a `Reader` from its start, and its whole size when known.
Peek = Callable[[dict[str, Any], Reader], Awaitable[tuple[dict[str, Any], int | None]]]


async def peek(
    url: str,
    read: Reader,
    sent: Mapping[str, str],
    refused: Refusal,
    environ: Mapping[str, str],
) -> tuple[dict[str, Any], int | None]:
    """A file's header, read by `read` from the start of its download, which is then stopped (a
    few megabytes at most, not the model), and its whole size as the server said it."""
    name = web.last_part(url)
    try:
        async with (
            web.failures(url, 60.0),
            counted.client(60.0, guarded=guarded(url)) as c,
            c.stream("GET", url, headers=web.headers(dict(sent))) as res,
        ):
            if res.status_code >= 400:
                status, reason = str(res.status_code), res.reason_phrase
                said = refused(name, res.status_code, environ, url)
                said = said or Message(
                    "{name}: {status} {reason}", name=name, status=status, reason=reason
                )
                raise SourceError(said)
            length = res.headers.get("content-length")
            return await read(res.aiter_bytes()), int(length) if length else None
    except web.WebError as e:
        raise SourceError(str(e)) from e
    except ValueError as e:  # not the file it should be
        raise SourceError("{name}: {error}", name=name, error=e) from e


def peeker(src: Source, environ: Mapping[str, str]) -> Peek:
    """How a hub's or a link's listed files are peeked at: from the start of their downloads."""
    refused: Refusal = gated if not src.url else (lambda *_: None)

    async def peek_file(f: dict[str, Any], read: Reader) -> tuple[dict[str, Any], int | None]:
        url = src.file_url(f["path"])
        return await peek(url, read, token_headers(environ, url), refused, environ)

    return peek_file
