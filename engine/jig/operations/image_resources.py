"""Images kept as resources (docs/graph/images/image-values.md#images-as-resources): imported
cleaned up (`image_resources.clean`), listed with the Resource Manager's other kinds, renamed,
described, filed and deleted. An image isn't an asset. A workflow that names one is its user; what
picks one elsewhere copies it."""

from __future__ import annotations

import asyncio
import functools
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import image_resources, images
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user


class ImageResourceOps(OperationsBase):
    @functools.cached_property
    def image_resources(self) -> image_resources.ImageResources:
        """The folder of image resources; `Images` looks for references in it too."""
        return image_resources.ImageResources(self.paths.image_resources)

    def _resource_entry(self, found: str) -> dict[str, Any]:
        meta = self.image_resources.meta(found)
        return {
            "key": images.PREFIX + found,
            "type": "image",
            "name": meta["name"],
            "description": meta["description"],
            "catalogue": meta["catalogue"],
            "width": meta["width"],
            "height": meta["height"],
            "asset": False,
            "updated": datetime.fromtimestamp(meta["updated"], UTC).isoformat(),
        }

    def image_resource_list(self) -> list[dict[str, Any]]:
        """Every image resource, as the Resource Manager lists them."""
        return [self._resource_entry(found) for found in self.image_resources.ids()]

    def _image_resource(self, ref: str) -> str:
        found = images.image_id(ref.strip())
        if found is None or not self.image_resources.has(found):
            raise NotFound("There's no image resource {ref}", ref=repr(ref.strip()))
        return found

    def image_resource(self, ref: str) -> dict[str, Any]:
        return self._resource_entry(self._image_resource(ref))

    def _image_changed(self, key: str, action: str, cause: Cause | None) -> None:
        self._changed("images", key=key, action=action, by=describe(cause or user()))

    async def import_image(
        self,
        value: str,
        name: str = "",
        catalogue: str | None = None,
        description: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Keep an image (a reference or a file) as a resource, cleaned up. One that's there
        already is found, and renamed when a name is given. Its entry."""
        path = self.image_file(value, cause=cause)
        data = await asyncio.to_thread(path.read_bytes)
        return await self.import_image_bytes(
            data, name or Path(path.name).stem, catalogue, description, cause, named=bool(name)
        )

    async def import_image_bytes(
        self,
        data: bytes,
        name: str = "",
        catalogue: str | None = None,
        description: str = "",
        cause: Cause | None = None,
        *,
        named: bool = True,
    ) -> dict[str, Any]:
        """A picture's bytes (one dropped from this computer) kept as `import_image` keeps a
        file. `named`: whether `name` renames one that's there already."""
        name = name.strip() or "Image"
        try:
            clean = await asyncio.to_thread(image_resources.clean, data, name)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e
        found = await asyncio.to_thread(self.image_resources.add, clean)
        key = images.PREFIX + found
        if self.image_resources.meta_kept(found):
            if named and name != self.image_resources.meta(found)["name"]:
                return self.update_image(key, {"name": name}, cause)
            return self._resource_entry(found)
        info = await asyncio.to_thread(images.describe, self.image_resources.file(found))
        if catalogue:
            ref = catalogue
            catalogue = self._catalogues(lambda: self.library.catalogue(ref))["id"]
        meta = {"name": name, "description": description, "catalogue": catalogue or None}
        self.image_resources.set_meta(found, {**meta, **info})
        self._done(f"Imported the image “{name}”", cause, image={"key": key, "name": name})
        self._image_changed(key, "imported", cause)
        self._join_made(cause, keys=[key])
        return self._resource_entry(found)

    def update_image(
        self, ref: str, change: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change an image resource's name, description or catalogue."""
        found = self._image_resource(ref)
        unknown = set(change) - {"name", "description", "catalogue"}
        if unknown:
            raise Invalid("An image has no {list} to change", list=", ".join(sorted(unknown)))
        meta = self.image_resources.meta(found)
        was = meta["name"]
        if "name" in change:
            name = str(change["name"] or "").strip()
            if not name:
                raise Invalid("An image needs a name")
            meta["name"] = name
        if "description" in change:
            meta["description"] = str(change["description"] or "")
        if "catalogue" in change:
            catalogue = change["catalogue"] or None
            if catalogue is not None:
                ref_ = catalogue
                catalogue = self._catalogues(lambda: self.library.catalogue(ref_))["id"]
            meta["catalogue"] = catalogue
        self.image_resources.set_meta(found, meta)
        key = images.PREFIX + found
        self._done(f"Changed the image “{was}”", cause, image={"key": key, "name": meta["name"]})
        self._image_changed(key, "saved", cause)
        return self._resource_entry(found)

    def delete_image(self, ref: str, cause: Cause | None = None) -> str:
        """Delete an image resource. Its picture goes into the cache's images for as long as
        they're kept, so a reference to it still works a while, and undo can import it again."""
        found = self._image_resource(ref)
        name = self.image_resources.meta(found)["name"]
        self.image_resources.remove(found, self.images.folder)
        self.images.touch(self.images.folder / f"{found}.webp")
        key = images.PREFIX + found
        self._done(f"Deleted the image “{name}”", cause, image={"key": key, "name": name})
        self._image_changed(key, "deleted", cause)
        self._forget(key, cause=cause)
        return key

    def image_thumbnail(self, image_id: str) -> Path:
        """The small copy of an image resource for a tile."""
        found = self._image_resource(images.PREFIX + image_id)
        try:
            return self.image_resources.thumbnail(found)
        except (OSError, images.NotAnImage) as e:
            raise Invalid("The image's thumbnail can't be made: {error}", error=e) from e
