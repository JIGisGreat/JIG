"""Generating geometry (docs/ai/models/sound-and-3d.md#generating-geometry): Load 3D Model describes
TripoSG's three files, its 3D model in `3d_models/`, its image encoder in `clip_vision/` and its VAE
in `vae/`, as the image loaders describe theirs. Generate Geometry readies each on JIG's connection
in turn, as a step of making a picture is readied, and asks PyTorch's worker for the picture seen,
a shape's latent made of it, and the latent made a mesh, which is kept in the cache as Geometry,
turned from TripoSG's Y up to Blender's Z up as Load Geometry turns a glTF file."""

from __future__ import annotations

import asyncio
import random
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import numpy as np

from .. import geometry
from ..geometry import axes
from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part, _remove

FAMILY = "TripoSG"
ENCODER = "DINOv2 Large"
# Its pipeline's steps by default, and the most; the lattice's cells a side by default (its
# pipeline's), the least and most, and what they're rounded to.
STEPS, MOST_STEPS = 50, 200
RESOLUTION, ROUGHEST, FINEST, ROUNDED = 512, 64, 1024, 32


def mesh(vertices: np.ndarray, faces: np.ndarray) -> geometry.Geometry:
    """A mesh of triangles, its vertices turned from Y up to Z up."""
    return geometry.Geometry(
        mesh=geometry.Mesh(
            face_offsets=np.arange(0, 3 * len(faces) + 1, 3, dtype=np.int32),
            corner_verts=faces.astype(np.int32).reshape(-1),
            attributes={"position": geometry.Attribute("point", axes.vectors(vertices))},
        )
    )


class ShapeOps(OperationsBase):
    # `GenerateOps'`, `ImageOps'` and `GeometryOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    _into: Callable[[], str]
    _tensor: Callable[[Any, str], str]
    keep_geometry: Callable[[geometry.Geometry], dict[str, Any]]

    async def model_3d(self, model: str, image_encoder: str, vae: str) -> dict[str, Any]:
        """Load 3D Model: TripoSG's 3D model `model` (in `3d_models/`), its image encoder
        (DINOv2 Large, in `clip_vision/`) and its VAE (in `vae/`), each described as the image
        loaders describe theirs; nothing is loaded until Generate Geometry needs it."""
        found = {
            "model": await self.image_part("3d_models", model),
            "image_encoder": await self.image_part("clip_vision", image_encoder),
            "vae": await self.image_part("vae", vae),
        }
        for part, family, what in (
            (found["image_encoder"], ENCODER, ENCODER),
            (found["vae"], FAMILY, "TripoSG's VAE"),
        ):
            if part["family"] != family:
                raise Invalid(
                    "{file} is {family}: TripoSG takes {what}",
                    file=part["file"],
                    family=part["family"],
                    what=what,
                )
        return found

    async def generate_geometry(
        self,
        model: Any,
        image: str,
        seed: int = 0,
        steps: int = STEPS,
        guidance: float = 7.0,
        resolution: int = RESOLUTION,
        on_step: Callable[[int, int, str], None] = lambda i, n, doing: None,
        *,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Generate Geometry: a shape of the object in `image` (cut out by its alpha), made by
        TripoSG in `steps` steps from `seed`'s noise (0 for a random one), following the picture
        by `guidance`, its mesh made on a lattice of `resolution` cells a side; as Geometry.
        Says each step and each lattice decoded as it's done, `doing` being `making` or
        `decoding`."""
        parts = self._parts_3d(model)
        if not 1 <= int(steps) <= MOST_STEPS:
            raise Invalid("Steps is 1 to {most}", most=MOST_STEPS)
        if not 0 <= float(guidance) <= 20:
            raise Invalid("Guidance is 0 to 20")
        if not ROUGHEST <= int(resolution) <= FINEST:
            raise Invalid("Resolution is {least} to {most}", least=ROUGHEST, most=FINEST)
        if not 0 <= int(seed) < 2**64:  # as torch takes it
            raise Invalid("Seed is 0 (random) to {most}", most=f"{2**64 - 1:,}")
        cells = max(ROUGHEST, round(int(resolution) / ROUNDED) * ROUNDED)
        path, _ = await self._picture(image, cause)
        encoder, net, vae = parts["image_encoder"], parts["model"], parts["vae"]
        into = self._into()
        seen = {"encoder": encoder["file"], "image": str(path), "into": into}
        done = await self._step(
            encoder,
            "/shape_condition",
            1,
            lambda: self.pytorch.run("/shape_condition", seen),
        )
        made = {
            "model": net["file"],
            "condition": self._tensor("tensor:" + done["condition"], "conditioning"),
            "seed": int(seed) or random.randrange(1, 2**31),
            "steps": int(steps),
            "guidance": float(guidance),
            "into": into,
        }
        done = await self._step(
            net,
            "/shape",
            1,
            lambda: self.pytorch.stream("/shape", made, lambda i, n: on_step(i, n, "making")),
        )
        folder = self.paths.tmp / f"shape-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        meshed = {
            "vae": vae["file"],
            "latent": self._tensor("tensor:" + done["latent"], "latent"),
            "resolution": cells,
            "into": str(folder),
        }
        try:
            done = await self._step(
                vae,
                "/shape_decode",
                (cells + 1) ** 3,
                lambda: self.pytorch.stream(
                    "/shape_decode", meshed, lambda i, n: on_step(i, n, "decoding")
                ),
            )

            def keep() -> dict[str, Any]:
                with np.load(done["mesh"], allow_pickle=False) as found:
                    return self.keep_geometry(mesh(found["vertices"], found["faces"]))

            return await asyncio.to_thread(keep)
        finally:
            await asyncio.to_thread(_remove, folder)

    @staticmethod
    def _parts_3d(value: Any) -> dict[str, dict[str, Any]]:
        if not isinstance(value, dict) or not all(
            isinstance(value.get(k), dict) for k in ("model", "image_encoder", "vae")
        ):
            raise Invalid("That isn't a 3D model: link one from Load 3D Model")
        return {
            "model": _part(value["model"], "3d_models"),
            "image_encoder": _part(value["image_encoder"], "clip_vision"),
            "vae": _part(value["vae"], "vae"),
        }
