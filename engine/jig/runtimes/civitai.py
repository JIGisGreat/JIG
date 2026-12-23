"""Civitai's models (docs/ai/models/image-runtime.md#image-model-files): a model's page, or a link
to one of its files, listed through Civitai's API (`/api/v1/models/{id}`,
`/api/v1/model-versions/{id}`), each version's files with their sizes and SHA-256s, downloaded from
their `downloadUrl`.

A page names a model (`civitai.com/models/{id}`), its latest version unless the page's
`modelVersionId` names another; a download's link (`/api/download/models/{version}`) names a
version. Civitai's other sites, civitai.red and civitai.green, show the same models: their links
are taken as civitai.com's, the API asked there and the source kept as civitai.com's, the page
linked on the site it was pasted from. A model its API flags as JIG never offers is refused,
whether listed or downloaded (`_refuse`). `CIVITAI_API_TOKEN` (Preferences › Environment), which
Civitai asks for some files, is sent to Civitai alone: checked for each request's address, and
dropped by `httpx` when a download is redirected to Civitai's storage, which is given a signed
link instead."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .. import web
from ..messages import Message, msg
from .hub import SourceError

API = "https://civitai.com/api/v1"
SITES = ("civitai.com", "civitai.red", "civitai.green")
HOSTS = {*SITES, *(f"www.{s}" for s in SITES)}
TOKEN = "CIVITAI_API_TOKEN"
# Civitai's NSFW levels, bits of `nsfwLevel`, that are sexual: X, XXX and Blocked.
SEXUAL_LEVELS = 8 | 16 | 32
UNCONFIRMED = msg(
    "JIG couldn't read this model's details from Civitai to confirm it can be offered, so it "
    "doesn't list or download it: try again later"
)


@dataclass
class Link:
    """A model (`model`), at a version (`version`) when the link names one, pasted from `site`."""

    model: int | None = None
    version: int | None = None
    site: str = "civitai.com"

    @property
    def shown(self) -> str:
        if self.model is not None:
            tail = f"?modelVersionId={self.version}" if self.version else ""
            return f"civitai.com/models/{self.model}{tail}"
        return f"civitai.com/api/download/models/{self.version}"


def is_link(text: str) -> bool:
    try:
        host = urlsplit(web.address(text.strip())).hostname or ""
    except web.WebError:
        return False
    return host.lower() in HOSTS


def parse(text: str) -> Link:
    """The model or version a Civitai link names."""
    parts = urlsplit(web.address(text.strip()))
    site = (parts.hostname or "").lower().removeprefix("www.")
    site = site if site in SITES else "civitai.com"
    version = parse_qs(parts.query).get("modelVersionId", [""])[0]
    if m := re.match(r"/models/(\d+)", parts.path):
        return Link(int(m[1]), int(version) if version.isdigit() else None, site)
    if m := re.match(r"/api/(?:download/models|v1/model-versions)/(\d+)", parts.path):
        return Link(version=int(m[1]), site=site)
    raise SourceError(
        "That Civitai address isn't a model's: paste its page (civitai.com/models/…) or a link "
        "to one of its files"
    )


def token_headers(environ: Mapping[str, str], url: str) -> dict[str, str]:
    """`CIVITAI_API_TOKEN` as a request's header, for an address on Civitai only."""
    token = (environ.get(TOKEN) or "").strip()
    host = (urlsplit(url).hostname or "").lower()
    if not token or urlsplit(url).scheme != "https" or host not in HOSTS:
        return {}
    return {"Authorization": f"Bearer {token}"}


def refused(name: str, status: int, environ: Mapping[str, str], url: str) -> Message | None:
    """Why Civitai refused a file (401 or 403), in words; None for another status or host."""
    if status not in (401, 403) or (urlsplit(url).hostname or "").lower() not in HOSTS:
        return None
    if not token_headers(environ, url):
        return Message(
            "Civitai gives {name} only to its members: set {token} under Preferences › "
            "Environment to an API key of yours (Civitai's account settings make one)",
            name=name,
            token=TOKEN,
        )
    return Message(
        "Civitai refused the key in {token} for {name}: is it still valid?", name=name, token=TOKEN
    )


async def _ask(url: str, environ: Mapping[str, str]) -> dict[str, Any]:
    try:
        res = await web.request(
            "GET",
            url,
            headers=web.headers(token_headers(environ, url)),
            timeout=30.0,
            fail_on_error=False,
        )
    except web.WebError as e:
        raise SourceError(str(e)) from e
    said = res.json() if res.status < 500 else None
    if res.status == 404:
        raise SourceError("Civitai has no such model: is the link whole?")
    if res.status >= 400 or not isinstance(said, dict):
        error = said.get("error") if isinstance(said, dict) else None
        said_why = f": {error}" if error else ""
        raise SourceError(
            "Civitai answered {status} {reason}{why}",
            status=res.status,
            reason=res.reason,
            why=said_why,
        )
    return said


async def version(link: Link, environ: Mapping[str, str]) -> dict[str, Any]:
    """The version a link names, as Civitai's API describes it, with `modelName` (and, for a
    model's page, `modelId` and `modelDescription`) and the model's `permissions` (its
    `allow…` fields): the model's latest version when the link names none."""
    if link.version is None:
        model = await _ask(f"{API}/models/{link.model}", environ)
        versions = model.get("modelVersions") or []
        if not versions:
            raise SourceError(
                "{name} has no versions on Civitai", name=model.get("name") or "That model"
            )
        _refuse(model, versions[0])
        return {
            **versions[0],
            "modelId": link.model,
            "modelName": model.get("name") or "",
            "modelDescription": model.get("description") or "",
            "permissions": _permissions(model),
        }
    found = await _ask(f"{API}/model-versions/{link.version}", environ)
    made = {**found, "modelName": (found.get("model") or {}).get("name") or ""}
    # The model's flags and permissions are on the model alone: one that can't be read can't be
    # confirmed, so it isn't offered.
    if not isinstance(found.get("modelId"), int):
        raise SourceError(UNCONFIRMED)
    try:
        model = await _ask(f"{API}/models/{found['modelId']}", environ)
    except SourceError as e:
        raise SourceError(UNCONFIRMED) from e
    made["permissions"] = _permissions(model)
    _refuse({**(found.get("model") or {}), **model}, found)
    return made


def _refuse(model: dict[str, Any], version: dict[str, Any]) -> None:
    """Refuse a model Civitai's API flags as JIG never offers
    (docs/architecture/safeguards/image-safety-check.md#models): made for minors (`minor`), or for
    a real person (`poi`) and sexual, by its `nsfw` or an NSFW level of X or above, the model's or
    the version's. Said vaguely, as the safety check says it."""
    levels = [v.get("nsfwLevel") for v in (model, version)]
    sexual = model.get("nsfw") is True or any(
        isinstance(n, int) and n & SEXUAL_LEVELS for n in levels
    )
    if model.get("minor") is True or (model.get("poi") is True and sexual):
        raise SourceError(
            "Civitai flags this model as one that may produce something illegal, so JIG doesn't "
            "list or download it"
        )


def _permissions(model: dict[str, Any]) -> dict[str, Any]:
    """What a model's page says may be done with it (`licences.civitai_permissions` reads it)."""
    return {k: v for k, v in model.items() if k.startswith("allow")}


def page(found: dict[str, Any], site: str = "civitai.com") -> str | None:
    """A version's page on Civitai's `site`, from what `version` gives."""
    model, at = found.get("modelId"), found.get("id")
    if not isinstance(model, int):
        return None
    return f"https://{site}/models/{model}" + (f"?modelVersionId={at}" if at else "")


def _safetensors(f: dict[str, Any]) -> bool:
    name = str(f.get("name") or "")
    fmt = str((f.get("metadata") or {}).get("format") or "")
    return (name.lower().endswith(".safetensors") or fmt == "SafeTensor") and "/" not in name


def others(found: dict[str, Any]) -> list[str]:
    """The names of a version's files that aren't safetensors (a workflow's `.json`, a
    `.zip`), to say what a version without a model has."""
    return [str(f.get("name") or "") for f in found.get("files") or [] if not _safetensors(f)]


def files(found: dict[str, Any]) -> list[dict[str, Any]]:
    """A version's safetensors files, each `{path, size, exact, sha256, url}`: `size` as Civitai
    says it, in kilobytes, so not `exact` until the download says it."""
    out = []
    for f in found.get("files") or []:
        if not _safetensors(f):
            continue
        name = str(f.get("name") or "")
        sha = (f.get("hashes") or {}).get("SHA256")
        out.append(
            {
                "path": name if name.lower().endswith(".safetensors") else f"{name}.safetensors",
                "size": round(float(f.get("sizeKB") or 0) * 1024),
                "exact": False,
                "sha256": sha.lower() if isinstance(sha, str) else None,
                "url": f.get("downloadUrl") or "",
            }
        )
    return out
