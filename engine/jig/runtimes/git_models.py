"""Models from a Git repository with LFS (docs/ai/models/model-store.md#models-from-git): GitHub's,
GitLab's, Codeberg's, or any server's that answers Git over HTTP. Hugging Face's own repositories
stay on its Hub API (`hub.py`), which lists sizes and SHA-256s without cloning, `.git` or not.

A repository is listed from a shallow clone without its files' contents (`--depth 1
--filter=blob:limit=1k`), in the cache's `tmp/` (which start-up clears of what a crash left)
and removed after: its tree, and the LFS pointers among its small blobs, give each file's size
and SHA-256 without fetching a model. A file in LFS is read through a link LFS's batch API
gives, which expires, so one is asked for as it's needed; a file committed into Git itself is
fetched by Git, its blob read from the clone.

Tokens and LFS's batch API are `git_lfs.py`'s."""

from __future__ import annotations

import asyncio
import contextlib
import re
import shutil
import uuid
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from .. import web
from ..git import running
from ..git import settings as git_settings
from ..messages import Message
from . import gguf, git_lfs, hub

# The hosts whose addresses are Git repositories.
KNOWN = ("github.com", "gitlab.com", "codeberg.org")
# The blobs a clone for listing has, the rest left on the server: an LFS pointer is ~130 bytes.
SMALL = 1024
# A pointer as `cat-file --batch` gives it: its blob's id and size, then the pointer's lines,
# its keys in order (`version` first, any `ext-` ones, `oid`, `size`).
POINTER = re.compile(
    r"^([0-9a-f]{40,64}) \d+\nversion https://git-lfs\.github\.com/spec/v1\n"
    r"(?:ext-[^\n]*\n)*oid sha256:([0-9a-f]{64})\nsize (\d+)\n",
    re.M,
)
# What Git says of a repository that isn't there, or is private and needs a token.
GONE = (
    "not found",
    "does not appear to be a git repository",
    "could not read username",
    "authentication",
)
# How long fetching a repository's tree may take.
FETCH_TIMEOUT = 300.0


def parse(text: str, any_host: bool = False, endpoint: str = "") -> hub.Source | None:
    """The repository `text` names, when it's Git's: an address on GitHub, GitLab or Codeberg, or
    any ending in `.git`, with `any_host` any address shaped as a repository's. A page naming a
    revision and a path is read too: GitHub's `/tree/` and `/blob/`, GitLab's `/-/tree/`, and
    Codeberg's (Gitea's, Forgejo's) `/src/branch/`. None when it isn't one, or it's on Hugging
    Face or the hub `endpoint` names (`HF_ENDPOINT`'s), whose API lists it."""
    try:
        url = web.address(text.strip())
    except web.WebError:
        return None
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    if parts.scheme not in ("http", "https") or not host or host in hub.HUB_HOSTS:
        return None
    if endpoint and host == (urlsplit(endpoint).hostname or "").lower():
        return None
    # Each part read unquoted for what's shown, and kept as given for Git's address, so an
    # encoded `/`, `?` or `..` in a part names that part and never another repository.
    raw = [s for s in parts.path.strip("/").split("/") if s]
    segs = [unquote(s) for s in raw]
    dot_git = next((i for i, s in enumerate(segs) if s.lower().endswith(".git")), None)
    if dot_git is not None:
        repo, rest = segs[: dot_git + 1], segs[dot_git + 1 :]
    elif "-" in segs:  # GitLab's pages: the repository, then /-/
        at = segs.index("-")
        repo, rest = segs[:at], segs[at + 1 :]
    elif host == "gitlab.com":  # its groups nest: the whole path
        repo, rest = segs, []
    elif host in KNOWN or any_host:
        repo, rest = segs[:2], segs[2:]
    else:
        return None
    if len(repo) < 2 or (dot_git is None and host not in KNOWN and not any_host):
        return None
    src = hub.Source(git="", repo="/".join(repo).removesuffix(".git"), revision="")
    if rest:
        if rest[0] in ("tree", "blob") and len(rest) > 1:
            src.revision, src.path = rest[1], "/".join(rest[2:])
        elif rest[0] == "src" and len(rest) > 2 and rest[1] in ("branch", "tag", "commit"):
            src.revision, src.path = rest[2], "/".join(rest[3:])
        else:  # another page of the repository's, or a link to a file under it
            return None
    # A known host's own address, so its token goes with it and its records match.
    base = (
        f"https://{host}"
        if host in KNOWN
        else f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"
    )
    src.git = f"{base}/{'/'.join(raw[: len(repo)])}"
    return src


async def answers(src: hub.Source, environ: Mapping[str, str]) -> bool:
    """Whether a server answers Git over HTTP at `src`'s address, for a host that isn't known."""
    url = f"{src.git}/info/refs?service=git-upload-pack"
    try:
        res = await web.request(
            "GET",
            url,
            headers=web.headers(git_lfs.token_headers(environ, url)),
            timeout=15.0,
            fail_on_error=False,
            guarded=hub.guarded(url),
        )
    except web.WebError:
        return False
    return res.status == 200 and "git-upload-pack" in res.headers.get("content-type", "")


@dataclass
class Listing:
    """A repository's files at a commit, each `{path, size, sha256, oid}` (`sha256` a file's in
    LFS, None for one in Git itself), read from a clone that's kept until the listing's closed."""

    src: hub.Source
    folder: Path
    env: dict[str, str]
    environ: Mapping[str, str]
    commit: str = ""
    files: list[dict[str, Any]] = field(default_factory=list)

    async def links(self, wanted: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """Links to files in LFS, each `{href, header}` by SHA-256, from the batch API."""
        return await git_lfs.links(self.src, self.environ, wanted)

    async def peek(self, f: dict[str, Any], read: hub.Reader) -> tuple[dict[str, Any], int | None]:
        """A file's header, read by `read` from its start, and its size."""
        if f["sha256"]:
            link = (await self.links([f]))[f["sha256"]]
            refused: hub.Refusal = lambda *_: None  # noqa: E731
            return await hub.peek(link["href"], read, link["header"], refused, self.environ)
        return await _peek_blob(self, f, read), f["size"]


async def _git(listing: Listing, *args: str, stdin: str = "", lazy: bool = False) -> str:
    extra = {} if lazy else {"GIT_NO_LAZY_FETCH": "1"}
    try:
        result = await running.git(
            list(args), listing.folder, listing.env, stdin=stdin, timeout=FETCH_TIMEOUT, extra=extra
        )
    except running.GitError as e:
        raise hub.SourceError(Message.taken(str(e), e.said())) from e
    if "stdout" in result.cut:  # a tree too big to read whole
        raise hub.SourceError(
            "{shown} has more files than JIG can list: name a folder of it", shown=listing.src.shown
        )
    return result.stdout


@contextlib.asynccontextmanager
async def listing(
    src: hub.Source, environ: Mapping[str, str], tmp: Path, files: bool = True
) -> AsyncIterator[Listing]:
    """List a repository's files from a shallow clone without their contents, in `tmp` (the
    cache's scratch folder, cleared at start-up of what a crash left), removed when the
    listing's closed; without `files`, only the clone and its commit, without even its small
    blobs (`blob:none`), for fetching a blob into it."""
    folder = tmp / f"git-models-{uuid.uuid4().hex}"
    folder.mkdir(parents=True)
    env = {**environ, **running.credentials(src.git, git_lfs.token(environ, src.git))}
    found = Listing(src, folder, env, environ)
    try:
        await _git(found, "init", "-q")
        await _fetch(found, f"blob:limit={SMALL}" if files else "blob:none")
        found.commit = (await _git(found, "rev-parse", "FETCH_HEAD")).strip()
        if files:
            found.files = await _files(found)
        yield found
    finally:
        await asyncio.to_thread(shutil.rmtree, folder, True)


async def _fetch(found: Listing, blobs: str) -> None:
    src = found.src
    try:
        want = running.name(src.revision, "Revision") or "HEAD"
    except running.GitError as e:
        raise hub.SourceError(Message.taken(str(e), e.said())) from e
    args = ["fetch", "-q", "--depth", "1", f"--filter={blobs}", "--no-tags"]
    try:
        await running.git(
            [*args, "--end-of-options", src.git, want],
            found.folder,
            found.env,
            timeout=FETCH_TIMEOUT,
        )
    except running.GitError as e:
        said = str(e).lower()
        if "couldn't find remote ref" in said or "not our ref" in said:
            raise hub.SourceError(
                "{shown} has no branch, tag or commit {revision}",
                shown=src.shown,
                revision=src.revision,
            ) from e
        if any(w in said for w in GONE):
            raise hub.SourceError(git_lfs.private(src, found.environ)) from e
        raise hub.SourceError("Git couldn't list {shown}: {error}", shown=src.shown, error=e) from e


# A model's config, or a LoRA adapter's, beside its safetensors.
CONFIGS = ("config.json", "adapter_config.json")


def _parent(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


async def _files(found: Listing) -> list[dict[str, Any]]:
    """The tree's files, those that may be models with their sizes, and the settings of one to
    convert: an LFS pointer's, or a blob's in Git itself, which is fetched (Git doesn't say a
    blob's size without it). Only those under
    the page's path are fetched, and projectors, which a model there may take from elsewhere."""
    from . import hub_convert  # which imports this

    tree = await _git(found, "ls-tree", "-r", "-z", "FETCH_HEAD")
    under = found.src.path.rstrip("/")
    blobs = []
    for line in filter(None, tree.split("\0")):
        meta, _, path = line.partition("\t")
        mode, kind, oid = (meta.split() + ["", "", ""])[:3]
        if kind == "blob" and mode != "120000":
            blobs.append((path, oid))
    # A folder of a model in safetensors to convert (its config beside them) has its settings
    # and tokenizer listed too, and its own code, as a hub lists them.
    configs = {_parent(p) for p, _ in blobs if p.rsplit("/", 1)[-1] in CONFIGS}
    weights = {_parent(p) for p, _ in blobs if p.lower().endswith(".safetensors")}
    settings = (*hub_convert.KEPT, ".py")
    entries = []
    for path, oid in blobs:
        wanted = path.lower().endswith(hub.FILE_SUFFIXES) or (
            _parent(path) in configs & weights and path.lower().endswith(settings)
        )
        if not wanted:
            continue
        if not under or path == under or path.startswith(f"{under}/") or gguf.is_projector(path):
            entries.append((path, oid))
    present = await _sizes(found, [oid for _, oid in entries], lazy=False)
    small = sorted({oid for oid in present if present[oid] <= SMALL})
    pointers = await _pointers(found, small) if small else {}
    fetched = [oid for _, oid in entries if oid not in present]
    if fetched:
        present |= await _sizes(found, fetched, lazy=True)
    out = []
    for path, oid in entries:
        sha, size = pointers.get(oid, (None, present.get(oid, 0)))
        out.append({"path": path, "size": size, "sha256": sha, "oid": oid})
    return out


async def _sizes(found: Listing, oids: list[str], lazy: bool) -> dict[str, int]:
    """The sizes of the blobs the clone has (`lazy`: fetching those it hasn't)."""
    if not oids:
        return {}
    said = await _git(
        found,
        "cat-file",
        "--batch-check=%(objectname) %(objectsize)",
        stdin="".join(f"{o}\n" for o in oids),
        lazy=lazy,
    )
    sizes = {}
    for line in said.splitlines():
        oid, _, size = line.partition(" ")
        if size.isdigit():
            sizes[oid] = int(size)
    return sizes


async def _pointers(found: Listing, oids: list[str]) -> dict[str, tuple[str, int]]:
    """Of small blobs, the LFS pointers: each one's SHA-256 and size by its blob's id."""
    said = await _git(
        found,
        "cat-file",
        "--batch=%(objectname) %(objectsize)",
        stdin="".join(f"{o}\n" for o in oids),
    )
    return {m[1]: (m[2], int(m[3])) for m in POINTER.finditer(said)}


async def read_text(found: Listing, spec: str) -> str:
    """A small file's text at `spec` (`<commit>:<path>`), fetched from the server if need be."""
    return await _git(found, "cat-file", "blob", spec, lazy=True)


async def _peek_blob(found: Listing, f: dict[str, Any], read: hub.Reader) -> dict[str, Any]:
    """A header read from a blob in Git itself, from the clone, which has it once listed."""
    name = f["path"].rsplit("/", 1)[-1]
    try:
        async with blob(found, f) as chunks:
            return await read(chunks)
    except ValueError as e:  # not the file it should be
        raise hub.SourceError("{name}: {error}", name=name, error=e) from e


@contextlib.asynccontextmanager
async def blob(found: Listing, f: dict[str, Any]) -> AsyncIterator[AsyncIterator[bytes]]:
    """A blob's contents as Git reads them from the clone, which has it (never fetched here,
    where nothing would show its progress or stop it), its error once read a `SourceError`."""
    argv = [running.program(found.env), "cat-file", "blob", f["oid"]]
    proc = await asyncio.create_subprocess_exec(
        *argv,
        cwd=found.folder,
        env=git_settings.environment(
            {**found.env, **running.QUIET, "GIT_NO_LAZY_FETCH": "1"}, [], proxy=False
        ),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    assert proc.stdout is not None and proc.stderr is not None
    out, errors = proc.stdout, asyncio.ensure_future(proc.stderr.read())

    async def chunks() -> AsyncIterator[bytes]:
        while chunk := await out.read(1024 * 1024):
            yield chunk
        if await proc.wait():
            said = (await errors).decode(errors="replace").strip()
            raise hub.SourceError(
                "Git couldn't read {path}: {error}", path=f["path"], error=said or proc.returncode
            )

    try:
        yield chunks()
    finally:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        errors.cancel()
