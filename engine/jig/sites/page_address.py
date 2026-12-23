"""A page's address in a site (docs/library/sites/publishing.md#addresses): its parts,
and the first parts that are the site's own files'. Re-exported by `store.py`."""

from __future__ import annotations

import re
from typing import Any

from ..messages import Wrong
from .post_types import FEEDS

# The first part of an address that's the site's own files'
# (docs/library/sites/publishing.md#addresses), the files beside its pages
# (#what-spans-pages), and where its forms are sent (#forms), which no address can be.
ASSETS = "assets"
FORM_PATH = "_form"
# What a missing address is answered with, at the site's top, as static hosts look for it
# (docs/library/sites/publishing-basics.md#a-missing-page).
MISSING = "404.html"
OWN_FILES = (
    ASSETS,
    "feed.xml",
    FEEDS,
    "search.json",
    FORM_PATH,
    "sitemap.xml",
    "robots.txt",
    MISSING,
)
# A part of an address: letters, digits and what an address keeps as it is; at most `PART_MOST`
# characters, as each part is a folder's name, which a disk keeps to 255 bytes.
PART = re.compile(r"^[A-Za-z0-9._~-]+$")
PART_MOST = 200


def address_of(text: Any) -> str:
    """An address in a site, kept with a `/` at each end (`/`, `/about/`); `Wrong`, saying
    what's wrong, for one that can't be."""
    raw = str(text or "").strip()
    if not raw:
        raise Wrong("No address was given: / is the site's home")
    parts = [p for p in raw.split("/") if p]
    for p in parts:
        if p in (".", "..") or not PART.fullmatch(p):
            raise Wrong("An address's parts are letters, digits and . _ ~ -, not {part}", part=p)
        if len(p) > PART_MOST:
            raise Wrong(
                "An address's part is at most {n} characters: {part}… has {length}",
                n=PART_MOST,
                part=p[:24],
                length=len(p),
            )
    if parts and parts[0].lower() in OWN_FILES:
        raise Wrong(
            "An address can't start with /{part}/: the site's own files are there",
            part=parts[0].lower(),
        )
    return "/" + "".join(f"{p}/" for p in parts)
