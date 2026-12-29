"""The pictures among the fields a post's list item gives (docs/library/sites/posts.md#what-spans-
pages): a record names one by a path on this machine or an image resource, which a list mustn't
publish, so each is copied into the site's `assets/` as the post's own page copies it, and the
item gives that file (`sites/field_pictures.py`). What's a file's path and no picture is left
out."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from .. import images, sites
from ..coercion import to_list
from ..layout_interface import Parameter
from ..sites import field_pictures
from .base import Invalid, OperationsBase
from .post_keys import listed_fields

# A picture to be written into `assets/`: its type and bytes.
Picture = tuple[str, bytes]
# Text that's a web or email address, or data of its own, and so no file's path.
ELSEWHERE = re.compile(r"(?:https?:|data:|mailto:)", re.IGNORECASE)
# The start of a path from home, another disk or a file's address.
FROM_HOME = re.compile(r"(?:~|\\|file:|[a-z]:[\\/])", re.IGNORECASE)
# The longest text taken for a path.
MAX_PATH = 4096


def _from_top(s: str, addresses: set[str]) -> bool:
    """Whether text is a path from the top of a disk or from home: from `/`, only one into a
    folder there is (`/home/…`), so a site's address (`/about/`) isn't one."""
    if FROM_HOME.match(s):
        return True
    if not s.startswith("/") or s.startswith("//") or s in addresses:
        return False
    first = s.strip("/").split("/", 1)[0]
    return bool(first) and Path("/", first).exists()


class PostPictureOps(OperationsBase):
    async def _listed_of(
        self,
        s: sites.Site,
        record: dict[str, Any],
        params: list[Parameter],
    ) -> tuple[dict[str, Any], list[Picture]]:
        """What a post's list item gives of its record (`listed_fields`), each picture in it
        copied into the site's `assets/`: the fields to keep with its page, and the pictures, to
        be written again with the page, as `assets/` may be swept before it is."""
        fields = listed_fields(record, params)
        lists = {p.name for p in params if p.type == "list"}
        pictures: list[Picture] = []
        addresses = {p.address for p in s.pages} | set(s.redirects) | {d.address for d in s.drafts}
        folder = self.sites.files(s.id)

        def publish(text: str) -> str | None:
            got = self._published_path(text, addresses)
            if isinstance(got, str) or got is None:
                return got
            pictures.append(got)
            name = sites.write_asset(folder, *got)
            return f"{sites.ASSETS}/{name}"

        def all_of() -> dict[str, Any]:
            out: dict[str, Any] = {}
            for name, value in fields.items():
                given = value
                # JSON as text, and a List parameter's lines, are read as the page reads them.
                if isinstance(value, str) and value.lstrip().startswith(("[", "{")):
                    try:
                        given = json.loads(value)
                    except ValueError:
                        given = value
                if name in lists and isinstance(given, str):
                    given = to_list(given)
                got = field_pictures.walked(given, publish)
                if got is not None:
                    # Text with no file in it is kept as it's written.
                    out[name] = value if got == given else got
            return out

        return await asyncio.to_thread(all_of), pictures

    def _published_path(self, text: str, addresses: set[str]) -> str | Picture | None:
        """Text of a post's field as a list may give it: itself; a picture to copy, for a
        picture's file or image resource; or None, for another file's path."""
        s = text.strip()
        if not s or "\n" in s or len(s) > MAX_PATH or ELSEWHERE.match(s):
            return text
        try:
            top = _from_top(s, addresses)
            if s.startswith(images.PREFIX):
                path = self.image_resources.file(self._image_resource(s))
            else:
                kind = field_pictures.PICTURE_TYPES.get(Path(s).suffix.lower())
                if kind is None:
                    return None if top else text
                path = self.path(s)
                if not path.is_file():
                    return None if top else text
            kind = field_pictures.PICTURE_TYPES.get(path.suffix.lower())
            if kind is None:
                return None
            # Never one of JIG's own files (docs/architecture/sign-in/account.md#operations).
            self._keep_out({"kind": "run"}, path, reading=True)
            return kind, path.read_bytes()
        except (Invalid, OSError, ValueError) as e:
            self.log.warning(f"A post's picture {s} isn't given to lists: {e}", source="jig")
            return None

    def site_asset(self, name: str) -> Path:
        """A picture in a site's `assets/` by its name, its contents' hash, for what draws a list
        that shows one; refused when no site has it."""
        kept = f"{sites.ASSETS}/{name}"
        if field_pictures.KEPT.fullmatch(kept):
            for s in self.sites.list():
                path = self.sites.files(s.id) / sites.ASSETS / name
                if path.is_file():
                    return path
        raise Invalid("There's no picture at {path}", path=kept)
