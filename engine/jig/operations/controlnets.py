"""ControlNets (docs/ai/models/controlnets.md#controlnets): Load ControlNet describes a file in
`controlnet/` as the image loaders describe theirs, and Apply ControlNet gives a conditioning that
carries it, with its picture, Strength, Start and End (`conditionings.py`), so Sample needs nothing
more: it reads the ControlNets its conditionings carry, readies each beside its diffusion model, and
the worker adds their residuals to the U-Net's blocks. A Union ControlNet is told the type of
picture it's given by Set Union ControlNet Type, as ComfyUI's is. Z-Image's takes latents, its
picture encoded by the VAE Apply ControlNet is given, which Sample readies beside it."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import conditionings, references
from ..runtimes.pytorch import headers
from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part

CONDITIONING = "{what} isn't a conditioning: link one from Encode Prompt"
# The most Strength Apply ControlNet and Wan VACE to Video take.
MOST_STRENGTH = 10.0
# The text encoder each family's ControlNets' conditionings are from; and the VAE of a family whose
# ControlNets take latents, which encodes their pictures.
ENCODERS = {**headers.CHECKPOINT_ENCODERS, "Z-Image": "Qwen3 4B"}
LATENT_VAES = {"Z-Image": "Flux.1"}
# Set Union ControlNet Type's types, as ComfyUI has them: each a row of a Union ControlNet's task
# embedding (xinsir's order; Tile and Repaint only its ProMax's), Auto none.
UNION_TYPES: dict[str, tuple[str, int | None]] = {
    "auto": ("Auto", None),
    "canny": ("Canny", 3),
    "lineart": ("Line Art", 3),
    "depth": ("Depth", 1),
    "pose": ("Pose", 0),
    "softedge": ("Soft Edge", 2),
    "scribble": ("Scribble", 2),
    "normal": ("Normal Map", 4),
    "segment": ("Segmentation", 5),
    "tile": ("Tile", 6),
    "repaint": ("Repaint", 7),
}


class ControlNetOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _tensor: Callable[[Any, str], str]
    # `PromptCheckOps'`: what the safety check made of each conditioning.
    _verdicts: Callable[[], conditionings.Record]

    async def controlnet(self, file: str) -> dict[str, Any]:
        """Load ControlNet's description of ControlNet `file`
        (`control_v11p_sd15_canny_fp16.safetensors`, or `controlnet/…`); nothing is loaded until
        Sample needs it."""
        part = await self.image_part("controlnet", file)
        if types := (await self.pytorch.shape(part["file"])).get("types"):
            part["types"] = types
        return part

    def set_union_controlnet_type(self, controlnet: Any, kind: str = "auto") -> dict[str, Any]:
        """Set Union ControlNet Type: Union ControlNet `controlnet` told the type of picture it
        will be given, `kind` (a key of UNION_TYPES); Auto leaves it to tell, as ComfyUI's does."""
        part = _part(controlnet, "controlnet")
        if kind not in UNION_TYPES:
            raise Invalid(
                "There's no Union ControlNet type {kind}: it's one of {types}",
                kind=repr(kind),
                types=", ".join(UNION_TYPES),
            )
        types = part.get("types")
        if not isinstance(types, int) or types < 1:
            raise Invalid(
                "{file} isn't a Union ControlNet: it was trained on one type of picture",
                file=part["file"],
            )
        label, row = UNION_TYPES[kind]
        if row is not None and row >= types:
            raise Invalid(
                "{file} wasn't trained on {label}: xinsir's ProMax was",
                file=part["file"],
                label=label,
            )
        found = {k: v for k, v in part.items() if k != "type"}
        return found if row is None else found | {"type": kind}

    async def apply_controlnet(
        self,
        conditioning: str,
        controlnet: Any,
        image: str,
        strength: float = 1.0,
        start: float = 0.0,
        end: float = 1.0,
        vae: Any = None,
        *,
        cause: Cause | None = None,
    ) -> str:
        """Apply ControlNet: `conditioning` carrying ControlNet `controlnet`, guided by `image`
        at `strength` from `start` to `end` of the steps (fractions), after any it carries;
        `tensor:<id>`. Strength 0 gives the conditioning as it is. One that takes latents
        (Z-Image's) needs `vae`, its family's, to encode the picture; another doesn't use it."""
        part = _part(controlnet, "controlnet")
        if not str(conditioning or "").startswith("tensor:"):
            raise Invalid(CONDITIONING, what="Conditioning")
        if not 0 <= strength <= MOST_STRENGTH:
            raise Invalid("Strength is from 0 to 10")
        if not 0 <= start <= end <= 1:
            raise Invalid("Start and End are from 0 to 1, and Start isn't after End")
        if not image:
            raise Invalid("Apply ControlNet needs a picture to follow: link one into Image")
        data = await self._conditioning(conditioning, "Conditioning")
        encoder = self._conditioning_of(data)[0]
        takes = ENCODERS.get(part["family"], "")
        if encoder != takes:
            raise Invalid(
                "{file} is a ControlNet for {family}, which takes {takes}'s conditionings: this "
                "one is {encoder}'s",
                file=part["file"],
                family=part["family"],
                takes=takes,
                encoder=encoder or "another text encoder",
            )
        if not strength:
            return conditioning
        latent_vae = self._latent_vae(part, vae)
        picture, _ = await self._picture(image, cause)
        control = {"file": part["file"], "family": part["family"], "strength": float(strength)}
        control |= {"start": float(start), "end": float(end)}
        if latent_vae:
            control["vae"] = latent_vae
        if part.get("types"):
            control["type"] = UNION_TYPES.get(part.get("type") or "auto", ("", None))[1]

        def keep() -> str:
            made = conditionings.with_control(data, control, picture.read_bytes())
            found = references.content_id(made)
            self._verdicts().carry(data, found)
            self.tensors.write(self.tensors.folder / f"{found}.safetensors", made)
            return found

        return "tensor:" + await asyncio.to_thread(keep)

    @staticmethod
    def _latent_vae(part: dict[str, Any], vae: Any) -> str | None:
        """The file of the VAE that encodes ControlNet `part`'s picture, checked to be its
        family's; None for one that doesn't take latents."""
        takes = LATENT_VAES.get(part["family"])
        if not takes:
            return None
        if not vae:
            raise Invalid(
                "{file} takes its picture as a latent: link {takes}'s VAE, which {family} uses, "
                "into VAE",
                file=part["file"],
                family=part["family"],
                takes=takes,
            )
        found = _part(vae, "vae")
        if found["family"] != takes:
            raise Invalid(
                "{file} is a ControlNet for {family}, whose VAE is {takes}'s: this one is "
                "{other}'s",
                file=part["file"],
                family=part["family"],
                takes=takes,
                other=found["family"] or "another model",
            )
        return found["file"]

    async def _controlnets(self, family: str, *paths: str | None) -> list[str]:
        """The ControlNets the conditionings in `paths` carry, each once, checked to be for
        `family`, the diffusion model's, and the VAEs that encode their pictures, for Sample to
        ready beside it; only the files' headers are read."""
        found: list[str] = []
        for path in paths:
            if not path:
                continue
            data = await asyncio.to_thread(conditionings.head, Path(path))
            if "VACE" not in family and conditionings.vace(data):
                raise Invalid(
                    "This conditioning carries Wan VACE's control frames: the diffusion model is "
                    "{model}, and Wan 2.1 VACE follows them",
                    model=family,
                )
            for control in self._conditioning_of(data)[1]:
                if control["family"] != family:
                    raise Invalid(
                        "{file} is a ControlNet for {family}: the diffusion model is {model}",
                        file=control["file"],
                        family=control["family"],
                        model=family,
                    )
                for name in (control["file"], control.get("vae")):
                    if name and name not in found:
                        found.append(name)
        return found

    async def _conditioning(self, ref: str, what: str) -> bytes:
        """Conditioning `ref`'s file, `what` (Positive) checked to be one, for Apply ControlNet
        and Wan VACE to Video."""
        if not str(ref or "").startswith("tensor:"):
            raise Invalid(CONDITIONING, what=what)
        data = await asyncio.to_thread(Path(self._tensor(ref, "conditioning")).read_bytes)
        self._conditioning_of(data, what)
        return data

    @staticmethod
    def _conditioning_of(
        data: bytes, what: str = "Conditioning"
    ) -> tuple[str, list[dict[str, Any]]]:
        try:
            return conditionings.described(data)
        except conditionings.NotConditioning as e:
            raise Invalid(CONDITIONING, what=what) from e
