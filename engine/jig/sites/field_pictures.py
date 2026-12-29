"""The pictures a post's list item gives (docs/library/sites/posts.md#what-spans-pages): each
kept with its page as the file's name in `assets/` (`assets/<hash>.png`), given to a list as the
way there from the page it's on. A record's field may name a file on this machine, which is never
published as text (`operations/post_pictures.py` copies it)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from .store import ASSETS

# A picture a list item gives, by its type: the files copied into `assets/`.
PICTURE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}
KEPT = re.compile(ASSETS + r"/[0-9a-f]{16}\.(?:png|jpg|gif|webp|avif|svg|ico)")


def walked(value: Any, change: Callable[[str], Any]) -> Any:
    """A value with each text in it, however deep in its lists and objects, as `change` gives it;
    None takes it out of an object, and leaves empty text in a list."""
    if isinstance(value, str):
        return change(value)
    if isinstance(value, list):
        return ["" if (got := walked(v, change)) is None else got for v in value]
    if isinstance(value, dict):
        out = {k: walked(v, change) for k, v in value.items()}
        return {k: v for k, v in out.items() if v is not None}
    return value


def asset_names(fields: dict[str, Any]) -> list[str]:
    """The files in `assets/` a list item's fields name, which its post's page keeps."""
    found: list[str] = []

    def look(text: str) -> str:
        if KEPT.fullmatch(text):
            found.append(text.removeprefix(f"{ASSETS}/"))
        return text

    walked(fields, look)
    return found


def linked(fields: dict[str, Any], way: str) -> dict[str, Any]:
    """A list item's fields with each kept picture's address from the page it's on, `way` the way
    to the site's top."""
    return walked(fields, lambda t: way + t if KEPT.fullmatch(t) else t)
