"""Where a model came from (docs/ai/models/model-store.md#where-a-model-came-from): a file beside
each model added, `<file>.origin.json`, saying how it was added (downloaded, imported, uploaded or
converted), from where, on what day, and each of its files with its SHA-256; and, for one
downloaded from a hub, a Git repository or Civitai, its model card's details (licence, base
model, a description, a LoRA's trigger words). The store shows it with a link back, and reads it
to offer a file that has changed since.

A record is `{how, source, name, link, revision, added, files, card}`: `source` the repository,
Civitai model or link it came from, as shown (`hf.co/owner/repo`, `civitai.com/models/123`),
which is how a later listing of it is known for the same; `name` what Civitai calls it; `link`
its page; `revision` the hub's or Git repository's commit; each file `{file, path, sha256,
size}`, `path` where it was in the repository, and `oid` its blob's id when it was in Git itself
(not LFS). `notes` are the user's own, written on its card in Preferences (none when empty); a
record of notes alone is kept for a model added before records were."""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import html
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from .. import web
from . import hub, licences

SUFFIX = ".origin.json"
# Hugging Face's field in a model card, as it spells it (with `_name` when it's "other").
HUB_LICENCE = "license"
# How long a description is kept, in characters.
DESCRIPTION = 500


def path(model_file: Path) -> Path:
    """Where a model's record is: beside its file (its first, when it's split)."""
    return model_file.with_name(model_file.name + SUFFIX)


def _kept(model_file: Path) -> dict[str, Any]:
    try:
        found = json.loads(path(model_file).read_text())
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def read(model_file: Path) -> dict[str, Any] | None:
    """A model's record, None when it has none (one added before they were kept, or with only
    notes) or it can't be read; with `terms`, what its card says of its licence
    (`licences.terms`)."""
    found = _kept(model_file)
    if not set(found) - {"notes"}:
        return None
    card = found.get("card")
    return {**found, "terms": licences.terms(card if isinstance(card, dict) else None)}


def notes(model_file: Path) -> str:
    """The user's notes on a model, empty when there are none."""
    found = _kept(model_file).get("notes")
    return found if isinstance(found, str) else ""


def set_notes(model_file: Path, text: str) -> str:
    """Keep the user's notes on a model in its record, written when it has none; empty takes
    them out."""
    record = _kept(model_file)
    record.pop("notes", None)
    if text := text.strip():
        record["notes"] = text
    if record:
        path(model_file).write_text(json.dumps(record, indent=2))
    else:
        remove(model_file)
    return text


def write(model_file: Path, record: dict[str, Any]) -> None:
    """Keep a model's record, its files joined with those of the one it had (a projector added
    later, or a file downloaded again)."""
    was = _kept(model_file)
    files = {f["file"]: f for f in [*(was.get("files") or []), *record["files"]]}
    path(model_file).write_text(json.dumps({**was, **record, "files": [*files.values()]}, indent=2))


def remove(model_file: Path) -> None:
    path(model_file).unlink(missing_ok=True)


def today() -> str:
    return datetime.date.today().isoformat()


def record(
    how: str,
    source: str,
    files: list[dict[str, Any]],
    *,
    name: str | None = None,
    link: str | None = None,
    revision: str | None = None,
    card: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "how": how,
        "source": source,
        "name": name,
        "link": link,
        "revision": revision,
        "added": today(),
        "files": files,
        "card": card,
    }


def digest(file: Path) -> str:
    """A file's SHA-256, read through once: for one added from a file, which no hub vouches for."""
    h = hashlib.sha256()
    with file.open("rb") as src:
        while block := src.read(8 * 1024 * 1024):
            h.update(block)
    return h.hexdigest()


def changed(
    origin: dict[str, Any] | None,
    source: str,
    file: str,
    sha256: str | None,
    oid: str | None = None,
) -> bool:
    """Whether the file at `file` (its path in the repository) in `source` isn't the one a model
    was downloaded as: its SHA-256 isn't the one kept, or for a file in Git itself, which has
    none listed, its blob's id (`oid`). False when either isn't known."""
    if not origin or origin.get("source") != source:
        return False
    kept = next((f for f in origin.get("files") or [] if f.get("path") == file), None)
    if kept is None:
        return False
    if sha256:
        return bool(kept.get("sha256")) and kept["sha256"] != sha256
    return bool(oid) and bool(kept.get("oid")) and kept["oid"] != oid


# ── Downloaded ──────────────────────────────────────────────────────────────


def from_source(src: hub.Source) -> dict[str, Any]:
    """What a download's note keeps of where it's from (its `origin`), until its record is
    written: a hub's repository is asked for its card then."""
    if src.url:
        return {"source": src.shown, "link": src.url}
    if src.git:
        parts = urlsplit(src.git)
        page = f"{parts.scheme}://{parts.netloc}/{src.repo}"
        return {"source": src.shown, "link": page, "git": src.git, "revision": src.revision}
    return {
        "source": src.shown,
        "link": f"{src.hub}/{src.repo}",
        "hub": src.hub,
        "repo": src.repo,
        "revision": src.revision,
    }


async def downloaded(
    note: dict[str, Any],
    folder: Path,
    model_file: Path,
    environ: Mapping[str, str],
    how: str = "downloaded",
) -> None:
    """Keep the record of a download finished, its files (named in `folder`) as `downloads`
    left them, with their SHA-256s: `how` "converted" for one downloaded to be converted, its
    files those it was converted from."""
    o: dict[str, Any] = note.get("origin") or {"source": note.get("source", "")}
    revision, card = o.get("revision"), o.get("card")
    if o.get("repo") and card is None:
        src = hub.Source(hub=o["hub"], repo=o["repo"], revision=revision or "main")
        sha, card = await hub_card(src, environ)
        revision = sha or revision
    files = [
        {
            "file": Path(f["file"]).name,
            "path": f.get("path") or Path(f["file"]).name,
            "sha256": f.get("sha256"),
            "size": (folder / f["file"]).stat().st_size,
            **({"oid": f["oid"]} if f.get("oid") else {}),
        }
        for f in note["files"]
    ]
    write(
        model_file,
        record(
            how,
            o["source"],
            files,
            name=o.get("name"),
            link=o.get("link"),
            revision=revision,
            card=card,
        ),
    )


# ── Model cards ─────────────────────────────────────────────────────────────


async def hub_card(
    src: hub.Source, environ: Mapping[str, str], with_readme: bool = True
) -> tuple[str | None, dict[str, Any] | None]:
    """A hub repository's commit and its model card's details, from the Hub's API and its
    README (not read without `with_readme`, as Add Model's listing asks only its licence); (None,
    None) when the hub doesn't say. Never raises: a card is a nicety."""
    base = f"{src.hub}/api/models/{src.repo}/revision/{quote(src.revision, safe='')}"
    try:
        res = await web.request(
            "GET",
            base,
            headers=web.headers(hub.token_headers(environ, base)),
            timeout=15.0,
            fail_on_error=False,
            guarded=hub.guarded(base),
        )
    except web.WebError:
        return None, None
    info = res.json() if res.status < 400 else None
    if not isinstance(info, dict):
        return None, None
    sha = info.get("sha") if isinstance(info.get("sha"), str) else None
    data: dict[str, Any] = info["cardData"] if isinstance(info.get("cardData"), dict) else {}
    licence = data.get(HUB_LICENCE)
    if licence == "other":
        licence = data.get(f"{HUB_LICENCE}_name") or licence
    readme = f"{src.hub}/{src.repo}/resolve/{quote(sha or src.revision, safe='')}/README.md"
    description = None
    with contextlib.suppress(web.WebError):
        got = None
        if with_readme:
            got = await web.request(
                "GET",
                readme,
                headers=web.headers(hub.token_headers(environ, readme)),
                timeout=15.0,
                fail_on_error=False,
                guarded=hub.guarded(readme),
            )
        if got is not None and got.status < 400:
            description = summary(got.text)
    card = {
        "licence": field_text(licence),
        "base_model": field_text(data.get("base_model")),
        "description": description,
        "trigger_words": [],
    }
    return sha, card if any(card.values()) else None


def civitai_card(found: dict[str, Any]) -> dict[str, Any] | None:
    """A Civitai version's details, as `civitai.version` gives them. Civitai names no licence:
    its permissions, which `version` gives with it, say what's allowed."""
    words = [str(w).strip() for w in found.get("trainedWords") or [] if str(w).strip()]
    text = found.get("description") or found.get("modelDescription") or ""
    card: dict[str, Any] = {
        "licence": None,
        "base_model": field_text(found.get("baseModel")),
        "description": summary(_from_html(str(text))) if text else None,
        "trigger_words": words,
    }
    # Its permissions in place of a licence (docs/architecture/safeguards/generated-media.md).
    if (permissions := licences.civitai_permissions(found.get("permissions") or {})) is not None:
        card["permissions"] = permissions
    return card if any(card.values()) else None


def field_text(value: Any) -> str | None:
    """A card's field as text: a list (several base models) joined."""
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value if v)
    return (str(value).strip() or None) if value else None


def _from_html(text: str) -> str:
    text = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>", "\n\n", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def summary(markdown: str) -> str | None:
    """A model card's first paragraph of prose, its markup taken out: past its front matter, and
    not a heading, a picture, a table, a list, a quote or a badge's link."""
    body = re.sub(r"\A---\n.*?\n---\n", "", markdown.replace("\r\n", "\n"), flags=re.S)
    body = re.sub(r"```.*?```", "", body, flags=re.S)
    for para in re.split(r"\n\s*\n", body):
        para = para.strip()
        if not para or para[0] in "#<!|>-*+[" or re.match(r"\d+\.\s", para):
            continue
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", para)
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"<[^>]+>|\*\*|__|`", "", text)
        text = " ".join(text.split())
        if len(text) < 40:
            continue
        if len(text) > DESCRIPTION:
            text = text[:DESCRIPTION].rsplit(" ", 1)[0].rstrip(",;:") + "…"
        return text
    return None
