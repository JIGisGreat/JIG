"""Image resources in packages (docs/library/sharing/packages.md#image-resources): an export carries
each image resource its documents name, a backup every one, each as its WebP and its record under
`images/`; an import keeps each under its id, which is its content's, so one never clashes with
another, and one that's here already is left as it is."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import image_resources, images, references, sharing
from .base import OperationsBase

# Larger than any image resource kept (its longer side at most `image_resources.SIDE`), so a
# file past it isn't one.
MOST = 64 * 2**20


def _read(found: Mapping[str, Any], path: str) -> bytes:
    src = found[path]
    return src.read_bytes() if isinstance(src, Path) else bytes(src)


class ImagePackageOps(OperationsBase):
    def _package_images(
        self, c: dict[str, Any], found: dict[str, sharing.Source], everything: bool = False
    ) -> dict[str, sharing.Source]:
        """A package's files with the image resources its documents name, or (`everything`, a
        backup) all of them, and the catalogues they're filed in among its catalogues."""
        here = self.image_resources
        ids = here.ids() if everything else sorted(sharing.image_ids(json.dumps(c)))
        cats: set[str] = set()
        for found_id in ids:
            if not here.has(found_id):
                continue  # One in the cache, from a run, or gone: it goes without.
            found[f"{sharing.IMAGES}{found_id}.webp"] = here.file(found_id)
            if here.meta_kept(found_id):
                found[f"{sharing.IMAGES}{found_id}.json"] = here.folder / f"{found_id}.json"
                if catalogue := here.meta(found_id)["catalogue"]:
                    cats.add(str(catalogue))
        listed = {cat["id"] for cat in c["catalogues"]}
        if cats - listed:
            more = sharing.catalogues_for(self.library, cats | listed)
            c["catalogues"] = sorted(
                {cat["id"]: cat for cat in [*c["catalogues"], *more]}.values(),
                key=lambda cat: cat["path"],
            )
        return found

    def _import_images(self, found: Mapping[str, Any], catalogues: dict[str, str]) -> int:
        """Keep the image resources a package carries that aren't here, each only if it is what
        its id says and a picture as JIG keeps one (`image_resources.clean` leaves it as it is),
        with its record, its catalogue as it's here (`catalogues`, Keep Both's renames) or none.
        How many were kept."""
        here = self.image_resources
        known = {cat["id"] for cat in self.library.catalogues()}
        kept = 0
        for path in found:
            name = path.removeprefix(sharing.IMAGES)
            found_id = name.removesuffix(".webp")
            if (
                not path.startswith(sharing.IMAGES)
                or not name.endswith(".webp")
                or not references.ID.fullmatch(found_id)
                or here.has(found_id)
                or sharing.file_size(found, path) > MOST
            ):
                continue
            data = _read(found, path)
            if references.content_id(data) != found_id:
                continue
            try:
                # Not as an image resource is kept: too large, animated, with its metadata.
                if image_resources.clean(data, name) != data:
                    continue
            except images.NotAnImage:
                continue
            here.add(data)
            record = f"{sharing.IMAGES}{found_id}.json"
            meta: dict[str, Any] = {}
            if record in found and sharing.file_size(found, record) <= MOST:
                try:
                    got = json.loads(_read(found, record))
                except ValueError:
                    got = None
                meta = got if isinstance(got, dict) else {}
            catalogue = meta.get("catalogue")
            catalogue = catalogues.get(catalogue, catalogue) if isinstance(catalogue, str) else None
            info = images.describe(here.file(found_id))
            here.set_meta(
                found_id,
                {
                    "name": str(meta.get("name") or "").strip() or found_id,
                    "description": str(meta.get("description") or ""),
                    "catalogue": catalogue if catalogue in known else None,
                    **info,
                },
            )
            kept += 1
        if kept:
            self._changed("images")
        return kept
