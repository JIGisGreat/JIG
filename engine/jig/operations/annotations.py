"""Images' annotation layers (docs/editors/annotations.md#on-an-image): read and written whole,
by the Image Viewer (`GET` and `PUT /api/annotations`) and by Read Annotations and Write
Annotations, and drawn into an image's pixels by Draw Annotations. A file's are kept by its path, a
reference's by its id (`AnnotationStore`). Each write is announced, `annotations` with
the image's key, so an Image Viewer showing it reads them again; a run's or an agent's is logged,
the user's strokes aren't, as a canvas's aren't."""

from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import image_edits, images, provenance
from ..annotations import AnnotationStore, checked, draw
from ..image_edits import Planes
from .base import Cause, Invalid, OperationsBase, by_run_or_agent, describe, user


class AnnotationOps(OperationsBase):
    # `ImageOps`' and `ImageEditOps`'.
    image_file: Callable[..., Path]
    keep_image: Callable[..., str]
    keep_planes: Callable[..., str]
    _off_loop: Callable[..., Any]

    @functools.cached_property
    def annotation_store(self) -> AnnotationStore:
        return AnnotationStore(self.paths.data / "annotations")

    def annotation_key(self, image: str, cause: Cause | None = None) -> str:
        """What an image's layers are kept by: a reference's own (`image:<id>`), or a file's
        whole path, which must be a file, and for a run or an agent not one of JIG's own."""
        value = (image or "").strip()
        found = images.image_id(value)
        if found is not None:
            return images.PREFIX + found
        return str(self.image_file(value, cause=cause))

    def read_annotations(self, image: str, cause: Cause | None = None) -> list[dict[str, Any]]:
        """An image's annotation layers, bottom first; none when it has none."""
        return self.annotation_store.read(self.annotation_key(image, cause))

    def write_annotations(self, image: str, layers: Any, cause: Cause | None = None) -> str:
        """Put an image's annotation layers, all of them (`checked`); an empty list
        removes them. The image as given, to link on."""
        key = self.annotation_key(image, cause)
        try:
            kept = checked(layers)
        except image_edits.Unworkable as e:
            raise Invalid(str(e)) from e
        self.annotation_store.write(key, kept)
        if by_run_or_agent(cause):
            self._done("Annotated the image {image}", cause, image=key)
        self._changed("annotations", key=key, by=describe(cause or user()))
        return image

    async def draw_annotations(
        self, image: str, layers: Any = "", cause: Cause | None = None
    ) -> str:
        """The image with annotation layers drawn into its pixels, kept as a new reference: the
        layers given, or with none given (empty text) the image's own, their shown ones."""
        if isinstance(layers, str) and not layers.strip():
            given = self.read_annotations(image, cause)
        else:
            try:
                given = checked(layers)
            except image_edits.Unworkable as e:
                raise Invalid(str(e)) from e
        path = self.image_file(image, cause=cause)

        def work() -> str:
            source: Planes = image_edits.read(path)
            made = draw(source, given)
            if made is source and images.image_id(image.strip()) is not None:
                return image.strip()
            # Strokes drawn on it: what a model made of it is still the picture's.
            return self.keep_planes(made, path.name, provenance.of_file(path))

        return await self._off_loop(work)
