"""Image model parts on JIG's own connection (docs/ai/models/image-runtime.md): each made ready
on the GPU for an image node's step, room made for it first
(docs/ai/models/runtime.md#loading-by-demand), and moved into system memory when another needs its
room, or unloaded where the GPU's memory is the system's (Apple's chips), one pool in which moving
it frees nothing."""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, Any

from .. import hardware
from ..runtimes import WorkerError
from ..runtimes.pytorch.files import is_part
from ..runtimes.pytorch.worker import OutOfMemory
from . import memory
from .base import Provider, ProviderError
from .demand import EVERYTHING, key

if TYPE_CHECKING:
    from ..runtimes.pytorch import PyTorch


class ImageParts(Provider):
    """A provider with PyTorch's runtime, `images`, for the parts it loads."""

    def __init__(self, name: str, url: str, key: str | None, images: PyTorch | None):
        super().__init__(name, url, key)
        self.images = images

    def _images(self) -> PyTorch:
        if self.images is None:
            raise ProviderError("{name} has no image runtime here", name=self.name)
        return self.images

    async def ready(self, part: str, weight: str = "stored", working: int = 0) -> dict[str, Any]:
        """Image model part `part` loaded and on the GPU, when there's one, room made first for
        its weights (as stored, or `weight` fp8) and the `working` bytes its step needs, even when
        it's on the GPU already (docs/ai/models/runtime.md#loading-by-demand); as the worker
        says."""
        images = self._images()
        try:
            size = await images.held(part, weight)
        except LookupError:
            raise ProviderError(
                "{name} has no image model {part}", name=self.name, part=repr(part)
            ) from None
        except WorkerError as e:
            raise ProviderError(str(e)) from e
        loading = self.demand.loading if self.demand else contextlib.nullcontext
        try:
            async with loading():
                # In one pool (Apple's chips), loading takes the room and moving it onto the GPU
                # none, so room's made before it's loaded.
                one = await self._one_pool()
                if one and self.demand is not None:
                    w = images.worker
                    loaded = bool(w and w.alive and part in w.parts)
                    need = (0 if loaded else size) + working
                    await self.demand.room(key(self.connection, part), need)
                held = await images.load(part, weight)
                if not images.has_gpu():
                    return held
                on_gpu = held["device"] == "gpu"
                if self.demand is not None and not one:
                    need = working if on_gpu else size + working
                    await self.demand.room(key(self.connection, part), need)
                return held if on_gpu else await self._onto(part)
        except WorkerError as e:
            raise ProviderError(str(e)) from e

    async def _onto(self, part: str) -> dict[str, Any]:
        """Part `part` moved onto the GPU. When the GPU runs out of memory anyway (what's free
        was read as just enough, or another program took it meanwhile), every other model that
        can be is moved off it or unloaded, and it's tried once more."""
        images = self._images()
        try:
            return await images.gpu(part)
        except OutOfMemory:
            if self.demand is None:
                raise
            await self.demand.room(key(self.connection, part), EVERYTHING)
            return await images.gpu(part)

    async def _one_pool(self) -> bool:
        """Whether the GPU's memory is the system's (Apple's chips)."""
        return memory.unified(await asyncio.to_thread(hardware.gpus))

    async def make_room(self, model: str) -> bool:
        """An image model's part is moved into system memory, kept loaded for the next call;
        unloaded where that's the GPU's too (Apple's), as moving it would free nothing."""
        if not is_part(model) or await self._one_pool():
            return await super().make_room(model)
        try:
            await self._images().cpu(model)
        except WorkerError as e:
            raise ProviderError(str(e)) from e
        return False
