"""LFS's batch API (`<repository>.git/info/lfs/objects/batch`) for models from a Git repository
(docs/ai/models/model-store.md#models-from-git), and the tokens sent to Git's hosts.

`GITHUB_TOKEN` goes to github.com alone and `GITLAB_TOKEN` to gitlab.com alone, the variables
their own tools read, checked for each request's address: Git gets one through
`git/running.py`'s credential helper, scoped to its host, and a batch API's links are sent only
the headers it gave with them, never the token."""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from .. import web
from ..git import running
from ..messages import Message
from . import hub

# The hosts a token is sent to, and the variable holding each one's.
TOKENS = {"github.com": "GITHUB_TOKEN", "gitlab.com": "GITLAB_TOKEN"}
# The batch API's media type.
LFS = "application/vnd.git-lfs+json"


def token(environ: Mapping[str, str], url: str) -> str:
    """The token for `url`'s host, `GITHUB_TOKEN` or `GITLAB_TOKEN`, over https only."""
    parts = urlsplit(url)
    name = TOKENS.get((parts.hostname or "").lower())
    if not name or parts.scheme != "https":
        return ""
    return (environ.get(name) or "").strip()


def token_headers(environ: Mapping[str, str], url: str) -> dict[str, str]:
    """The token for `url`'s host as a request's header, as Git sends it."""
    found = token(environ, url)
    if not found:
        return {}
    pair = base64.b64encode(f"{running.TOKEN_USER}:{found}".encode()).decode()
    return {"Authorization": f"Basic {pair}"}


def lfs_url(src: hub.Source) -> str:
    base = src.git if src.git.endswith(".git") else f"{src.git}.git"
    return f"{base}/info/lfs/objects/batch"


def private(src: hub.Source, environ: Mapping[str, str]) -> Message:
    """Why a repository wasn't there, in words: missing, private, or the token refused."""
    host = urlsplit(src.git).hostname or ""
    name = TOKENS.get(host.lower())
    if name and token(environ, src.git):
        return Message(
            "{shown} refused the token in {name}, or there's no such repository",
            shown=src.shown,
            name=name,
        )
    if name:
        return Message(
            "There's no repository {shown}, or it's private (set {name} under Preferences › "
            "Environment)",
            shown=src.shown,
            name=name,
        )
    return Message("There's no repository {shown}", shown=src.shown)


async def links(
    src: hub.Source, environ: Mapping[str, str], wanted: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Links to download files in LFS, each `{href, header}` by its SHA-256, from the batch
    API: they expire, so they're asked for as they're needed."""
    url = lfs_url(src)
    body = {
        "operation": "download",
        "transfers": ["basic"],
        "objects": [{"oid": f["sha256"], "size": f["size"]} for f in wanted],
        "hash_algo": "sha256",
    }
    sent = {"Accept": LFS, "Content-Type": LFS, **token_headers(environ, url)}
    try:
        res = await web.request(
            "POST",
            url,
            headers=web.headers(sent),
            body={"content": json.dumps(body).encode()},
            timeout=30.0,
            fail_on_error=False,
            guarded=hub.guarded(url),
        )
    except web.WebError as e:
        raise hub.SourceError(Message.taken(str(e), e.said())) from e
    said = res.json() if res.status < 500 else None
    if res.status in (401, 403, 404):
        raise hub.SourceError(private(src, environ))
    if res.status >= 400 or not isinstance(said, dict):
        raise hub.SourceError(
            "{shown}'s LFS answered {status} {reason}",
            shown=src.shown,
            status=res.status,
            reason=res.reason,
        )
    out: dict[str, dict[str, Any]] = {}
    objects = said.get("objects")
    for o in objects if isinstance(objects, list) else []:
        if isinstance(o, dict) and (got := _link(o)):
            out[str(o.get("oid"))] = got
            continue
        error = o.get("error") if isinstance(o, dict) else None
        error = error.get("message") if isinstance(error, dict) else error
        raise hub.SourceError(
            "{shown}'s LFS doesn't have a file it lists: {error}",
            shown=src.shown,
            error=str(error or "not there")[:200],
        )
    missing = [f["path"] for f in wanted if f["sha256"] not in out]
    if missing:
        raise hub.SourceError(
            "{shown}'s LFS gave no link to {path}", shown=src.shown, path=missing[0]
        )
    return out


def _link(o: dict[str, Any]) -> dict[str, Any] | None:
    """An object's link and its headers as the batch API gave them, checked: None when it gave
    an error or no link."""
    actions = o.get("actions")
    download = actions.get("download") if isinstance(actions, dict) else None
    href = download.get("href") if isinstance(download, dict) else None
    if o.get("error") or not isinstance(href, str) or not href:
        return None
    assert isinstance(download, dict)
    header = download.get("header")
    sent = {str(k): str(v) for k, v in header.items()} if isinstance(header, dict) else {}
    return {"href": href, "header": sent}
