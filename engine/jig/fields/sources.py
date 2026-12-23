"""The geometries a field samples (docs/graph/fields.md#sampling): a sampling node's field names
its Geometry by reference (`geometry:<id>`), and a node working the field out reads it from the
cache as it needs it, once a run, with what's made to search it (a nearest-element tree, a grid
of rays), kept beside it; and the pictures its images name
(docs/graph/fields.md#textures-on-geometry), read the same way. A geometry node sets them for
the work it does in a thread (`worked`)."""

from __future__ import annotations

import contextlib
import functools
import threading
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import Any

import numpy as np

from .. import stopping
from ..geometry.model import Geometry
from ..messages import Said

Read = Callable[[str], Geometry]
# The file an image value names (`ImageOps.image_file`).
Find = Callable[[str], Path]


class Unsampled(Said, ValueError):
    """A field that samples a geometry, worked out where none can be read."""


class Sources:
    """The geometries and pictures one node's work has read, and what it made of them."""

    def __init__(self, read: Read, find: Find | None = None) -> None:
        self.read = read
        self.find = find
        self.geometries: dict[str, Geometry] = {}
        self.made: dict[Any, Any] = {}
        self.lock = threading.RLock()  # what one makes may need another made

    def geometry(self, ref: str) -> Geometry:
        with self.lock:
            if ref not in self.geometries:
                self.geometries[ref] = self.read(ref)
            return self.geometries[ref]

    def image(self, value: str) -> np.ndarray:
        """The picture an image value names, from 0 to 1, its bottom row first
        (`image_eval.pixels`)."""
        from .image_eval import pixels  # its module reads through this one

        find = self.find
        if find is None:
            raise Unsampled("An image in a field can't be read here")
        return self.kept(("image", value), lambda: pixels(find(value)))

    def kept(self, key: Any, make: Callable[[], Any]) -> Any:
        """What `make` makes, made once for `key`."""
        with self.lock:
            if key not in self.made:
                self.made[key] = make()
            return self.made[key]


_SOURCES: ContextVar[Sources | None] = ContextVar("field_sources", default=None)


@contextlib.contextmanager
def reading(read: Read, find: Find | None = None) -> Iterator[Sources]:
    """The geometries fields sample are read with `read` in this block, its threads too, and
    the pictures they name found with `find`."""
    found = Sources(read, find)
    token = _SOURCES.set(found)
    try:
        yield found
    finally:
        _SOURCES.reset(token)


async def worked(ops: Any, work: Callable[..., Any], *args: Any, cause: Any = None) -> Any:
    """What `work` gives, done in a thread, the geometries its fields sample and the pictures
    they name read through `ops` (`read_geometry`, `image_file`), for `cause` (a run's, which
    isn't given JIG's own files). Cancelled, it stops at the work's next step
    (`stopping.threaded`)."""
    with reading(ops.read_geometry, functools.partial(ops.image_file, cause=cause)):
        return await stopping.threaded(work, *args)


def current() -> Sources:
    found = _SOURCES.get()
    if found is None:
        raise Unsampled("A field that samples a geometry can't be worked out here")
    return found
