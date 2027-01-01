"""A site's Language (docs/library/sites/publishing-basics.md#language): a BCP 47 tag, which its
pages' `<html lang>` and its feeds say; and its other languages, each under a prefix of its tag
(docs/library/sites/languages.md)."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

from ..messages import Wrong

# A language tag as BCP 47 writes one: a language, then its script, region or variants.
LANGUAGE = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*")
LANGUAGE_MOST = 35


def language_of(text: object) -> str:
    """A site's Language as it's kept: a BCP 47 tag written as the standard has it, `en-CA`,
    `zh-Hant-TW`; '' for none. `Wrong` for what isn't one."""
    raw = str(text or "").strip().replace("_", "-")
    if not raw:
        return ""
    if len(raw) > LANGUAGE_MOST or not LANGUAGE.fullmatch(raw):
        raise Wrong("A site's Language is a language tag, en-CA or fr, not {tag}", tag=raw)
    first, *rest = raw.split("-")
    parts = [first.lower()]
    for p in rest:
        parts.append(p.upper() if len(p) == 2 else p.title() if len(p) == 4 else p.lower())
    return "-".join(parts)


# How many other languages a site can have beside its main one.
LANGUAGES_MOST = 50


def prefix(tag: str) -> str:
    """Where a language's pages are, its tag lowercased: `/fr/`, `/pt-br/`
    (docs/library/sites/languages.md#addresses)."""
    return f"/{tag.lower()}/"


class Translation(BaseModel):
    """A Page's or a post's language, '' for the site's main one, and the original it's a
    translation of, by target (`page:<key>`, `post:<id>`); '' for none, a page of its own
    (docs/library/sites/languages.md#translations)."""

    model_config = ConfigDict(frozen=True)

    language: str = ""
    of: str = ""
