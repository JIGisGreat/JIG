"""Generating images (docs/ai/models/generating-images.md): what the image nodes do, a node for each
step as ComfyUI has. The loaders give a small description of a part, `{file, family, weight}`;
the steps that compute ready the parts they use on JIG's connection (loaded, and on the GPU with
room made for the weights and the step's working memory,
docs/ai/models/runtime.md#loading-by-demand) and ask PyTorch's worker, which writes conditionings
and latents into the cache's `tensors/` as `tensor:<id>` and pictures as images. A step the GPU
still runs out of memory for is tried once more with the other parts moved off it.

A checkpoint's three parts are described as the three kinds are, each its own part on the worker
(`checkpoints/x.safetensors#vae`). A diffusion model's description carries its LoRAs too,
`loras: [{file, strength}]`, which Sample gives the worker to apply for the call. A latent passes
as `{tensor, width, height, batch}`, `tensor` None for Empty Latent's, which the sampler makes
with the model's channels; a guider as `{model, positive, negative, cfg}`; noise as `{seed}`;
sigmas as a list of numbers. A video's latent has its frames too (`latents.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import random
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, cast

from .. import hardware, images, provenance, providers, references, tensors
from ..providers.connections import JIG
from ..providers.demand import EVERYTHING
from ..providers.jig import Jig
from ..runtimes import WorkerError
from ..runtimes.pytorch import NoSuchPart, files, headers, schedulers
from ..runtimes.pytorch.serving.noise import for_size, levels
from ..runtimes.pytorch.worker import OutOfMemory
from . import latents
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable
from .part_kinds import KINDS, _part, _remove


class GenerateOps(OperationsBase):
    # `ImageOps`'.
    _sweep_unused: Callable[[references.Kept, str], Awaitable[int]]
    keep_image: Callable[..., str]
    made_of: Callable[..., Awaitable[provenance.Made | None]]
    image_file: Callable[..., Path]
    # `ControlNetOps'`.
    _controlnets: Callable[..., Awaitable[list[str]]]
    # `ValueOps'`.
    default_image_file: Callable[[str], str]
    # `PromptCheckOps'`.
    _prompts_checked: Callable[[dict[str, Any]], Awaitable[None]]
    # ── The loaders ─────────────────────────────────────────────────────────

    async def image_part(
        self, kind: str, file: str, weight: str = "auto", default: bool = False
    ) -> dict[str, Any]:
        """A loader's description of image model `file` in `kind`'s folder (`ae.safetensors`,
        or `vae/ae.safetensors`): its name, family, and how its weights are loaded (`stored`,
        or `fp8` for a bf16 diffusion model; `auto` chooses by whether it fits). With `default`,
        an empty `file` is its kind's default (`default_image_file`), as the image loaders have
        it. Nothing is loaded until a step needs it."""
        name = file.strip().removeprefix("jig:")
        if not name and default:
            name = self.default_image_file(kind)
        if not name and kind == "upscale_models":
            raise Invalid("Choose an upscale model's file")
        if not name:
            raise Invalid("Choose a {kind}'s file", kind=KINDS[kind])
        if not name.startswith(kind + "/"):
            name = f"{kind}/{name}"
        try:
            shape = await self.pytorch.shape(name)
        except NoSuchPart as e:
            raise NotFound(str(e)) from e
        except WorkerError as e:
            raise Invalid(str(e)) from e
        if weight not in dict(schedulers.WEIGHTS):
            raise Invalid(
                "There's no Weight Type {weight}: it's auto, stored or fp8", weight=repr(weight)
            )
        if kind != "diffusion_models":
            weight = "stored"
        elif weight == "auto":
            weight = await self._auto_weight(name, shape)
        return {"file": name, "family": shape["family"], "weight": weight}

    async def image_checkpoint(self, file: str) -> dict[str, dict[str, Any]]:
        """Load Checkpoint: checkpoint `file`'s diffusion model, text encoder and VAE (`model`,
        `text_encoder`, `vae`), described as their loaders describe them, each loaded alone
        when a step needs it."""
        whole = await self.image_part("checkpoints", file, default=True)
        found = {}
        for piece in headers.PIECES:
            name = f"{whole['file']}#{piece}"
            try:
                shape = await self.pytorch.shape(name)
            except WorkerError as e:
                raise Invalid(str(e)) from e
            found[piece] = {"file": name, "family": shape["family"], "weight": "stored"}
        return found

    async def image_lora(self, model: Any, file: str, strength: float) -> dict[str, Any]:
        """Load LoRA: `model` with LoRA `file` (in `loras/`) at `strength`, applied when Sample
        runs it; a LoRA for another family is refused, and one at strength 0 left out."""
        part = _part(model, "diffusion_models")
        lora = await self.image_part("loras", file)
        if lora["family"] != part["family"]:
            raise Invalid(
                "{file} is a LoRA for {family}: {file2} is {family2}",
                file=lora["file"],
                family=lora["family"],
                file2=part["file"],
                family2=part["family"],
            )
        if not strength:
            return part
        loras = [*part.get("loras", []), {"file": lora["file"], "strength": float(strength)}]
        return {**part, "loras": loras}

    async def _auto_weight(self, name: str, shape: dict[str, Any]) -> str:
        """fp8 when the file fits on the GPU only that way."""
        gpus = await asyncio.to_thread(hardware.gpus)
        if not gpus:
            return "stored"
        ram = await asyncio.to_thread(hardware.memory)
        free = (await self.demand.held(""))[1]
        size = self.pytorch.path(name).stat().st_size
        placed = files.place(shape, size, gpus, ram, free)
        return "fp8" if placed and placed["where"] == "fp8" else "stored"

    # ── The steps ───────────────────────────────────────────────────────────

    @staticmethod
    def empty_latent(width: int, height: int, batch: int) -> dict[str, Any]:
        """Empty Latent's: its size rounded to a multiple of 16, at least 16, and no tensor yet."""
        return latents.empty(width, height, batch)

    @staticmethod
    def empty_video_latent(width: int, height: int, frames: int, batch: int = 1) -> dict[str, Any]:
        """Empty Video Latent's: as Empty Latent's, with its frames, one more than a multiple of
        4 (docs/ai/models/video.md)."""
        return latents.empty(width, height, batch, frames)

    async def start_video_latent(
        self, latent: Any, vae: Any, image: str, *, cause: Cause | None = None, asked: Any = None
    ) -> dict[str, Any]:
        """Empty Video Latent's Start Image: `image` scaled to cover the video and cut at its
        middle, encoded by a video model's VAE as the first frame, which Sample keeps; `asked`
        (`ask_likeness`) awaited first."""
        if vae is None:
            raise Invalid("Start Image needs a VAE: link one from Load VAE")
        shape, _ = latents.shape(latent), _part(vae, "vae")
        if asked is not None:
            await asked()
        done = await self.vae_encode(vae, image, (shape["width"], shape["height"]), cause=cause)
        if not done.get("frames"):
            raise Invalid("Start Image needs a video model's VAE, such as Wan 2.2's")
        return {**shape, **latents.source_of(done), "start": done["tensor"]}

    @staticmethod
    def random_noise(seed: int) -> dict[str, Any]:
        """Random Noise's: its seed, a random one for 0."""
        if not 0 <= seed < 2**64:  # as torch takes it
            raise Invalid("Seed is 0 (random) to {most}", most=f"{2**64 - 1:,}")
        return {"seed": seed or random.randrange(1, 2**32)}

    def image_sigmas(self, model: Any, scheduler: str, steps: int, denoise: float) -> list[float]:
        """Basic Scheduler: the sigmas of `steps` steps for `model`'s family (Krea 2 Turbo's for
        a Krea 2 model or LoRA named so, `noise.levels`)."""
        part = _part(model, "diffusion_models")
        if scheduler not in schedulers.SCHEDULE:
            raise Invalid("There's no scheduler {scheduler}", scheduler=repr(scheduler))
        try:
            return schedulers.sigmas(_levels(part), scheduler, steps, denoise)
        except ValueError as e:
            raise Invalid(str(e)) from e

    def guider(
        self, model: Any, positive: str, negative: str | None = None, cfg: float = 1.0
    ) -> dict[str, Any]:
        """Basic Guider's and CFG Guider's guider: the model and its conditionings."""
        part = _part(model, "diffusion_models")
        for ref, what in ((positive, "Positive"), (negative, "Negative")):
            if ref is not None and not str(ref).startswith("tensor:"):
                raise Invalid("{what} isn't a conditioning: link one from Encode Prompt", what=what)
        return {"model": part, "positive": positive, "negative": negative, "cfg": float(cfg)}

    async def sample(
        self,
        noise: Any,
        guider: Any,
        sampler: str,
        sigmas: list[float],
        latent: Any,
        on_step: Callable[[int, int], None] = lambda i, n: None,
    ) -> dict[str, Any]:
        """Sample: `latent` sampled down `sigmas` with `sampler`, guided by `guider` from
        `noise`'s seed; the latent and the denoised latent, each `{tensor, width, height,
        batch}`. Flux.2's and Krea 2 Raw's sigmas, made for 1,024 × 1,024, are shifted for the
        latent's size.
        Says each step as it's done, and stops between steps when cancelled."""
        if not isinstance(guider, dict) or "model" not in guider:
            raise Invalid("Guider isn't one: link one from Basic Guider or CFG Guider")
        if not isinstance(noise, dict) or not isinstance(noise.get("seed"), int):
            raise Invalid("Noise isn't one: link one from Random Noise")
        if sampler not in dict(schedulers.SAMPLERS):
            raise Invalid("There's no sampler {sampler}", sampler=repr(sampler))
        if not isinstance(sigmas, list) or len(sigmas) < 2:
            raise Invalid("Sigmas needs at least two, one step: link them from Basic Scheduler")
        part = _part(guider["model"], "diffusion_models")
        await self._prompts_checked(guider)  # the safety check's chokepoint
        shape = latents.shape(latent)
        negative = guider.get("negative")
        body = {
            "model": part["file"],
            "positive": self._tensor(guider["positive"], "conditioning"),
            "negative": self._tensor(negative, "conditioning") if negative else None,
            "cfg": guider.get("cfg", 1.0),
            "sampler": sampler,
            "sigmas": for_size(
                _levels(part), [float(s) for s in sigmas], shape["width"], shape["height"]
            ),
            "loras": [
                {"path": self._file(lora["file"]), "strength": lora["strength"]}
                for lora in part.get("loras", [])
            ],
            "seed": noise["seed"],
            "latent": self._tensor(shape["tensor"], "latent") if shape["tensor"] else None,
            "start": self._tensor(shape["start"], "latent") if shape.get("start") else None,
            "trim": shape.get("trim", 0),
            "width": shape["width"],
            "height": shape["height"],
            "batch": shape["batch"],
            "frames": latents.frames(shape),
            "into": self._into(),
        }
        # The ControlNets its conditionings carry, readied beside the model.
        found = self._controlnets(part["family"], body["positive"], body["negative"])
        body["controlnets"] = await found
        # A video's working memory is its frames' together, as the model sees them at once.
        pixels = shape["width"] * shape["height"] * shape["batch"] * latents.frames(shape)
        done = await self._step(
            part,
            "/sample",
            pixels,
            lambda: self.pytorch.stream("/sample", body, on_step),
            body["controlnets"],
        )
        made = {k: v for k, v in shape.items() if k not in ("tensor", "start", "trim")}
        # What made it, for VAE Decode's mark (docs/architecture/safeguards/generated-media.md):
        # the model and its LoRAs, after any that sampled it before.
        used = [part["file"], *(lora["file"] for lora in part.get("loras", []))]
        made["made"] = list(
            dict.fromkeys([*shape.get("made", []), *map(provenance.model_name, used)])
        )
        return {
            "latent": {**made, "tensor": "tensor:" + done["latent"]},
            "denoised": {**made, "tensor": "tensor:" + done["denoised"]},
        }

    async def vae_decode(
        self,
        vae: Any,
        latent: Any,
        on_picture: Callable[[int, int], None] = lambda i, n: None,
    ) -> list[str]:
        """VAE Decode: a latent's pictures, one for each in its batch (each frame of a video's,
        decoded a latent frame at a time), as images; says each picture or latent frame."""
        part = _part(vae, "vae")
        shape = latents.shape(latent)
        if not shape["tensor"]:
            raise Invalid("The latent is empty: sample it first")
        folder = self.paths.tmp / f"decoded-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {"vae": part["file"], "latent": self._tensor(shape["tensor"], "latent")}
        body["into"] = str(folder)
        pixels = shape["width"] * shape["height"] * shape["batch"]
        try:
            done = await self._step(
                part, "/decode", pixels, lambda: self.pytorch.stream("/decode", body, on_picture)
            )

            # Each picture is read, checked by Pillow and written into the cache: in a thread,
            # as a big batch would hold the event loop. Marked as `latents.mark` says.
            mark = latents.mark(shape)

            def keep() -> list[str]:
                return [self.keep_image(Path(p).read_bytes(), made=mark) for p in done["images"]]

            return await asyncio.to_thread(keep)
        finally:
            await asyncio.to_thread(_remove, folder)

    async def vae_encode(
        self,
        vae: Any,
        image: str,
        size: tuple[int, int] | None = None,
        *,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """VAE Encode: a picture as a latent to start from, cut at its middle to a multiple of
        16 pixels each way, or scaled to cover `size` and cut to it."""
        part = _part(vae, "vae")
        path, seen = await self._picture(image, cause)
        body = {"vae": part["file"], "image": str(path), "into": self._into()}
        if size:
            body["width"], body["height"] = size
        pixels = max(seen["width"] * seen["height"], size[0] * size[1] if size else 0)
        done = await self._step(
            part, "/encode_image", pixels, lambda: self.pytorch.run("/encode_image", body)
        )
        made = {"width": done["width"], "height": done["height"], "batch": 1}
        if done.get("frames"):
            made["frames"] = done["frames"]
        picture = latents.source(await self.made_of(image))
        return {"tensor": "tensor:" + done["latent"], **made, **picture}

    async def sweep_tensors(self) -> int:
        """Delete the cache's conditionings and latents nothing has used for an hour, as images
        are swept (docs/graph/images/image-values.md#kept-while-used); returns how many went."""
        return await self._sweep_unused(self.tensors, tensors.PREFIX)

    # ── Helpers ─────────────────────────────────────────────────────────────

    def _jig(self) -> Jig:
        return cast(Jig, self.provider(JIG.id))

    async def _step(
        self,
        part: dict[str, Any],
        step: str,
        pixels: int,
        call: Callable[[], Awaitable[Any]],
        beside: list[str] | tuple[str, ...] = (),
    ) -> Any:
        """The worker's answer to `call`, step `step` (`/decode`) on `part` for a picture of
        `pixels` pixels, with the parts `beside` it (Sample's ControlNets) and then `part` loaded
        and on the GPU, room made last for the step, so they don't take it, each kept from being
        unloaded for another model until it's done. What it took is kept by the parts beside it, as
        theirs is in it. When the GPU runs out of memory anyway, the other parts are moved off it
        and the step's tried once more."""
        jig, file = self._jig(), part["file"]
        weight = part.get("weight") or "stored"
        try:
            async with contextlib.AsyncExitStack() as held:
                for name in (file, *beside):
                    await held.enter_async_context(jig.using(name))
                for name in beside:
                    await jig.ready(name)
                await jig.ready(file, weight, self.pytorch.working.need(file, step, pixels, beside))
                try:
                    done = await call()
                except OutOfMemory:
                    await jig.ready(file, weight, EVERYTHING)
                    done = await call()
        except (providers.ProviderError, WorkerError) as e:
            raise Unavailable(str(e)) from e
        self.pytorch.working.took(file, step, done, pixels, beside)
        return done

    async def _picture(self, image: str, cause: Cause | None = None) -> tuple[Path, dict[str, Any]]:
        """An image's file as the worker reads it, with Pillow (an EXR's picture through
        Standard, a photo turned as its EXIF says, as it's shown), and what it is
        (`images.describe`); for a run or an agent, never one of JIG's own (`_keep_out`)."""
        path = self.image_file(image, cause=cause)
        try:
            if path.suffix == ".exr":
                shown = await asyncio.to_thread(images.for_browser, path.read_bytes(), path.name)
                path = self.image_file(self.keep_image(shown))
            elif (upright := await asyncio.to_thread(images.turned, path)) is not None:
                path = self.image_file(self.keep_image(upright))
            return path, await asyncio.to_thread(images.describe, path)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e

    def _into(self) -> str:
        self.tensors.folder.mkdir(parents=True, exist_ok=True)
        return str(self.tensors.folder)

    def _file(self, name: str) -> str:
        try:
            return str(self.pytorch.path(name))
        except LookupError:
            raise NotFound("There's no image model {name}", name=name) from None

    def _tensor(self, ref: Any, what: str) -> str:
        try:
            return str(self.tensors.path(str(ref or ""), what))
        except LookupError as e:
            raise NotFound(str(e)) from e


def _levels(part: dict[str, Any]) -> str:
    """The noise levels a diffusion model's description takes, by its family and files."""
    files = [part["file"], *(lora["file"] for lora in part.get("loras", []))]
    return levels(part["family"], files)
