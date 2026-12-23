"""A package's pictures named by their content (docs/library/sharing/packages.md): the window's
backgrounds and the assets' previews, `<slot>-<id>.<ext>`, the id the start of their bytes'
SHA-256. Kept only when the name isn't here, so a package never writes over a picture of the
user's, and only when the bytes are what the name says and a picture JIG shows."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import storage
from ..files.writing import write_bytes
from .packages import file_size

# The formats a picture named by its content may be, by its extension.
FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".gif": "GIF", ".webp": "WEBP"}
# What Pillow calls a file that is another format's for this purpose: a camera's JPEG that holds
# more than one picture, which a `.jpg` may be.
SAME = {"MPO": "JPEG"}
# What `save_picture` did with one.
WRITTEN, HERE, REFUSED = "written", "here", "refused"


def save_picture(
    found: Mapping[str, Any],
    path: str,
    target: Path,
    skipped: list[dict[str, Any]] | None = None,
) -> str:
    """Write a package's picture at `path` to `target`, named `<slot>-<id>.<ext>`, unless
    `target` is there already (`HERE`), or its bytes don't hash to its id, or they aren't a
    picture of the kind its extension says (`REFUSED`, noted in `skipped`). `WRITTEN` when it
    was."""
    done = _save(found, path, target)
    if done == REFUSED and skipped is not None:
        why = "it isn't the picture its name says"
        skipped.append({"id": target.name, "name": target.name, "why": why})
    return done


def _save(found: Mapping[str, Any], path: str, target: Path) -> str:
    from .. import images  # Pillow, only when there's a picture

    stem, ext = target.stem, target.suffix.lower()
    found_id = stem.rpartition("-")[2]
    if target.exists():
        return HERE
    if ext not in FORMATS or len(found_id) < 12 or file_size(found, path) > storage.PICTURE_LIMIT:
        return REFUSED
    data = found[path]
    if isinstance(data, Path):
        data = data.read_bytes()
    if not hashlib.sha256(data).hexdigest().startswith(found_id):
        return REFUSED
    try:
        if images.identify(data, target.name, SAME) != FORMATS[ext]:
            return REFUSED
    except images.NotAnImage:
        return REFUSED
    target.parent.mkdir(parents=True, exist_ok=True)
    write_bytes(target, data)
    return WRITTEN
