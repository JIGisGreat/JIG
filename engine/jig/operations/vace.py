"""Wan VACE (docs/ai/models/video.md#wan-vace): Wan VACE to Video, as ComfyUI's WanVaceToVideo,
gives a video's empty latent and its Positive and Negative carrying what Wan 2.1's VAE made of the
control frames, their masks and a reference picture (`serving/vace.py`, the worker's), at Strength,
so the guiders and Sample take them as any conditioning, and Sample gives them to VACE's blocks. A
reference picture is one more latent frame before the video, which the latent says (`trim`) and
Sample drops."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import conditionings, references
from . import latents
from .base import Cause, Invalid, OperationsBase
from .controlnets import MOST_STRENGTH
from .part_kinds import _part

# The VAE whose latents Wan 2.1 VACE takes, and the text encoder whose conditionings.
VAE, ENCODER = "Wan 2.1", "umT5-XXL"


def _pictures(value: Any) -> list[str]:
    """A list of pictures as it's given: one, a list, or none."""
    if not value:
        return []
    return [str(v) for v in ([value] if isinstance(value, str) else value) if v]


class VaceOps(OperationsBase):
    # `GenerateOps'`.
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    _tensor: Callable[[Any, str], str]
    # `PromptCheckOps'`: what the safety check made of each conditioning.
    _verdicts: Callable[[], conditionings.Record]
    _into: Callable[[], str]
    # `ControlNetOps'`.
    _conditioning: Callable[[str, str], Awaitable[bytes]]

    async def wan_vace_to_video(
        self,
        positive: str,
        negative: str | None,
        vae: Any,
        width: int,
        height: int,
        frames: int,
        batch: int = 1,
        strength: float = 1.0,
        control_frames: Any = None,
        control_masks: Any = None,
        reference: str | None = None,
        *,
        cause: Cause | None = None,
        asked: Callable[[], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Wan VACE to Video: an empty video latent of `width` × `height` × `frames` and `batch`,
        and `positive` and `negative` carrying `control_frames` (pictures, in order), their
        `control_masks` (white where the video is made, black where the frame is kept) and a
        `reference` picture, encoded by Wan 2.1's VAE `vae`, at `strength`, `{positive,
        negative, latent}`. With nothing to follow, or Strength 0, the conditionings are given
        as they are. `asked` (consent for `reference`, `ask_likeness`) is awaited once the rest
        is checked, before the reference is used."""
        part = _part(vae, "vae")
        if part["family"] != VAE:
            raise Invalid(
                "Wan VACE to Video needs Wan 2.1's VAE: this one is {family}'s",
                family=part["family"] or "another model",
            )
        if not 0 <= strength <= MOST_STRENGTH:
            raise Invalid("Strength is from 0 to 10")
        latent = latents.empty(width, height, batch, frames)
        given = {"positive": positive, "negative": negative}
        datas = {k: await self._vace_conditioning(v, k) for k, v in given.items() if v}
        # Only the first Frames of each are followed, so only those are read and sent.
        count = latent["frames"]
        shown, masks = _pictures(control_frames)[:count], _pictures(control_masks)[:count]
        if not strength or not (shown or masks or reference):
            return {**given, "latent": latent}
        if reference and asked is not None:
            await asked()
        body = {
            "vae": part["file"],
            "frames": [str((await self._picture(p, cause))[0]) for p in shown],
            "masks": [str((await self._picture(p, cause))[0]) for p in masks],
            "reference": str((await self._picture(reference, cause))[0]) if reference else None,
            "width": latent["width"],
            "height": latent["height"],
            "length": latent["frames"],
            "into": self._into(),
        }
        # Its VAE encodes a few frames at a time, so it's counted a frame (`WORKING`).
        pixels = latent["width"] * latent["height"]
        done = await self._step(part, "/vace", pixels, lambda: self.pytorch.run("/vace", body))

        def keep() -> dict[str, Any]:
            path = Path(self._tensor("tensor:" + done["context"], "context"))
            context = path.read_bytes()
            path.unlink(missing_ok=True)
            made = dict(given)
            for key, data in datas.items():
                carried = conditionings.with_vace(data, float(strength), context)
                found = references.content_id(carried)
                self._verdicts().carry(data, found)
                self.tensors.write(self.tensors.folder / f"{found}.safetensors", carried)
                made[key] = "tensor:" + found
            return made

        made = await asyncio.to_thread(keep)
        trim = int(done.get("trim") or 0)
        return {**made, "latent": {**latent, "trim": trim} if trim else latent}

    async def _vace_conditioning(self, ref: str, key: str) -> bytes:
        """Conditioning `ref`'s file, checked to be umT5-XXL's and to carry no control frames."""
        what = key.capitalize()
        data = await self._conditioning(ref, what)
        encoder, carried = conditionings.described(data)[0], conditionings.vace(data)
        if encoder != ENCODER:
            raise Invalid(
                "{what} is {encoder}'s conditioning: Wan takes umT5-XXL's",
                what=what,
                encoder=encoder or "another text encoder",
            )
        if carried:
            raise Invalid(
                "{what} carries control frames already: Wan VACE follows one Wan VACE to Video's",
                what=what,
            )
        return data
