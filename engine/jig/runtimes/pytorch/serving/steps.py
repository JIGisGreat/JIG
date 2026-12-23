"""What the image nodes ask of the parts (docs/ai/models/generating-images.md): a latent sampled,
decoded into pictures (a video's frames, `wan.py`), or a picture encoded; a prompt encoded is
`prompts.py`'s. Conditionings and latents are safetensors files in the cache's `tensors/`, named
by the first 16 characters of their SHA-256 as images are, so the engine passes them on as
`tensor:<id>`; the engine gives their paths and the folder to write to."""

from __future__ import annotations

import hashlib
import math
import os
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import controlnets
import flux2
import krea2
import networks
import samplers
import torch
import vace
import wan
import wan_vae
import z_image_control
from networks import Failed
from noise import NOISE
from PIL import Image
from safetensors import safe_open
from safetensors.torch import save


def write(folder: str, tensors: dict[str, torch.Tensor], meta: dict[str, str]) -> str:
    """Keep `tensors` in `folder`, their id the file's SHA-256's first 16 characters."""
    data = save({k: v.detach().contiguous().cpu() for k, v in tensors.items()}, meta)
    found = hashlib.sha256(data).hexdigest()[:16]
    path = Path(folder) / f"{found}.safetensors"
    if not path.is_file():
        Path(folder).mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    return found


def read(path: str) -> tuple[dict[str, torch.Tensor], dict[str, str]]:
    with safe_open(path, "pt") as f:
        return {k: f.get_tensor(k) for k in f.keys()}, f.metadata() or {}  # noqa: SIM118


# ── Sample ──────────────────────────────────────────────────────────────────


def sample(
    model: Any,
    family: networks.Family,
    body: dict[str, Any],
    folder: str,
    step: Callable[[int, int], None],
    nets: dict[str, Any] | None = None,
) -> dict[str, str]:
    """`body`'s latent sampled down its sigmas: `positive` and `negative` (paths of
    conditionings, the second for CFG Guider alone), `cfg`, `sampler`, `sigmas`, `seed`, and
    `latent`, a latent's path or None for an empty one of `width` × `height` × `batch`; a
    video's `start`, the path of the latent of a picture to keep as its first frame, and `trim`,
    how many latent frames before it to drop after (a VACE reference picture's). `nets` are the
    ControlNets the conditionings carry, loaded, by name."""
    sigmas = [float(s) for s in body["sigmas"]]
    if len(sigmas) < 2:
        raise Failed(400, "Sample needs at least two sigmas, one step")
    run = samplers.SAMPLERS.get(body.get("sampler", ""))
    if run is None:
        raise Failed(400, f"There's no sampler {body.get('sampler')!r}")
    positive = _conditioning(body["positive"], family, nets or {})
    negative = _conditioning(body["negative"], family, nets or {}) if body.get("negative") else None
    cfg = float(body.get("cfg") or 1.0)
    device = _device(model)
    latent = _latent(body, family)
    kept = wan.start(
        _tensor(body.get("start"), "That isn't a start image's latent"), family, latent
    )
    noise = NOISE[family.name]
    generator = torch.Generator().manual_seed(int(body["seed"]))
    s = samplers.Sampling(sigmas, flow=noise.flow, generator=generator)
    first = sigmas[0]
    picture = wan.keep((latent - family.shift) * family.factor, kept)
    x = (s.noise(latent) * noise.start(first) + s.alpha(first) * picture).to(device)
    total = len(sigmas) - 1

    def predict(x: torch.Tensor, sigma: float, conds: list[Cond]) -> torch.Tensor:
        if family.name == "Z-Image":
            return x + sigma * _z_image(model, x, sigma, conds)
        if family.name.startswith("Flux.2"):
            return flux2.predict(model, x, sigma, torch.stack([c["states"] for c in conds]))
        if family.name == "Krea 2":
            return krea2.predict(model, x, sigma, [c["states"] for c in conds])
        if family.time:
            states = [c["states"] for c in conds]
            timestep, control = noise.timestep(sigma), vace.control(model, family, conds, x)
            return wan.predict(model, x, sigma, states, timestep, kept is not None, control)
        return x - sigma * _unet(model, family, x, sigma, conds)

    def denoise(x: torch.Tensor, sigma: float) -> torch.Tensor:
        batch = x.shape[0]
        if negative is None or cfg == 1.0:
            return predict(x, sigma, [positive] * batch)
        if positive["states"].shape == negative["states"].shape:
            pos, neg = predict(
                torch.cat([x, x]), sigma, [positive] * batch + [negative] * batch
            ).chunk(2)
        else:
            pos, neg = predict(x, sigma, [positive] * batch), predict(x, sigma, [negative] * batch)
        return neg + cfg * (pos - neg)

    last: dict[str, torch.Tensor] = {}

    def keeping(x: torch.Tensor, sigma: float) -> torch.Tensor:
        # A start image's frame is put back in the sampler's own `x` before each step.
        last["denoised"] = wan.keep(denoise(wan.keep(x, kept), sigma), kept)
        return last["denoised"]

    with torch.inference_mode():
        out = wan.keep(run(x, keeping, s, lambda i: step(i + 1, total)), kept)
    if trim := int(body.get("trim") or 0):
        out, last["denoised"] = out[:, :, trim:], last["denoised"][:, :, trim:]
    shape = {
        "width": str(out.shape[-1] * family.scale),
        "height": str(out.shape[-2] * family.scale),
    }
    if out.ndim == 5:
        shape["frames"] = str((out.shape[2] - 1) * family.time + 1)
    return {
        "latent": write(folder, {"latent": out / family.factor + family.shift}, shape),
        "denoised": write(
            folder, {"latent": last["denoised"] / family.factor + family.shift}, shape
        ),
    }


# A conditioning: its `states`, Stable Diffusion XL's `pooled` output, and the `controls` it
# carries (`controlnets.py`).
Cond = dict[str, Any]


def _z_image(model: Any, x: torch.Tensor, sigma: float, conds: list[Cond]) -> torch.Tensor:
    """Z-Image's output at `sigma`, which points from the noise to the picture: the picture it
    sees is `x + sigma * out`. It's given the time as `1 - sigma`, and the hints of the
    ControlNets its conditionings carry (`z_image_control.py`)."""
    dtype = next(model.parameters()).dtype
    t = torch.full((x.shape[0],), 1.0 - sigma, device=x.device, dtype=dtype)
    frames = list(x.to(dtype).unsqueeze(2).unbind(0))
    states = [c["states"].to(x.device, dtype) for c in conds]
    hints = z_image_control.samples(conds, sigma, frames, t, states, model)
    if hints:
        hints = {k: v.to(dtype) for k, v in hints.items()}
    out = model(frames, t, states, return_dict=False, controlnet_block_samples=hints)[0]
    return torch.stack([o.float() for o in out]).squeeze(2)


def _unet(
    model: Any, family: networks.Family, x: torch.Tensor, sigma: float, conds: list[Cond]
) -> torch.Tensor:
    """Stable Diffusion's U-Net's output at `sigma`, the noise it sees in `x`: it's given `x`
    scaled to a variance of 1 and the timestep nearest `sigma`, and Stable Diffusion XL its
    prompt's pooled output and the picture's size, uncropped (`time_ids`); and the residuals of
    the ControlNets its conditionings carry."""
    dtype = next(model.parameters()).dtype
    t = torch.full((x.shape[0],), NOISE[family.name].timestep(sigma), device=x.device)
    states = torch.stack([c["states"] for c in conds]).to(x.device, dtype)
    extra = None
    if "pooled" in conds[0]:
        h, w = x.shape[2] * family.scale, x.shape[3] * family.scale
        extra = {
            "text_embeds": torch.stack([c["pooled"] for c in conds]).to(x.device, dtype),
            "time_ids": torch.tensor([[h, w, 0, 0, h, w]] * x.shape[0], device=x.device).to(dtype),
        }
    scaled = (x / math.sqrt(sigma**2 + 1)).to(dtype)
    size = (x.shape[2] * family.scale, x.shape[3] * family.scale)
    down, mid = controlnets.residuals(conds, sigma, scaled, t, states, extra, size)
    out = model(
        scaled,
        t,
        states,
        added_cond_kwargs=extra,
        down_block_additional_residuals=[r.to(dtype) for r in down] if down else None,
        mid_block_additional_residual=mid.to(dtype) if mid is not None else None,
        return_dict=False,
    )[0]
    return out.float()


def _conditioning(path: str, family: networks.Family, nets: dict[str, Any]) -> Cond:
    """A conditioning, once it's known to be from the text encoder `family` takes, with the
    ControlNets it carries, their networks from `nets`."""
    tensors, meta = read(path)
    c = tensors.get("conditioning")
    if c is None:
        raise Failed(400, "That isn't a conditioning: link one from Encode Prompt")
    made = meta.get("encoder", "another text encoder")
    if made != family.encoder:
        raise Failed(
            400, f"This conditioning is from {made}: {family.name} takes {family.encoder}'s"
        )
    found = {"states": c.float()}
    if "pooled" in tensors:
        found["pooled"] = tensors["pooled"].float()
    if meta.get("controlnets"):
        found["controls"] = controlnets.controls(tensors, meta, nets, family)
    if meta.get("vace"):
        found["vace"] = vace.carried(tensors, meta, family)
    return found


NOT_LATENT = "That isn't a latent: link one from Empty Latent, Sample or VAE Encode"


def _tensor(path: str | None, wrong: str = NOT_LATENT) -> torch.Tensor | None:
    """The latent in file `path`, or None for none; `wrong` when the file has none."""
    if not path:
        return None
    tensors, _ = read(path)
    found = tensors.get("latent")
    if found is None:
        raise Failed(400, wrong)
    return found.float()


def _latent(body: dict[str, Any], family: networks.Family) -> torch.Tensor:
    given = _tensor(body.get("latent"))
    if given is not None and given.shape[1] != family.channels:
        has, takes = given.shape[1], family.channels
        raise Failed(400, f"This latent has {has} channels: {family.name} takes {takes}")
    if family.time:
        return wan.latent(body, family, given)
    if family.name == "Krea 2" and given is not None and given.ndim == 5 and given.shape[2] == 1:
        given = given[:, :, 0]  # its picture, encoded by a video's VAE (the Qwen Image VAE)
    if given is not None:
        wan.refuse_video(given, family.name)
        made = given
    else:
        w, h, batch = int(body["width"]), int(body["height"]), int(body.get("batch") or 1)
        made = torch.zeros(batch, family.channels, h // family.scale, w // family.scale)
    if family.name == "Krea 2":
        krea2.whole(made)
    return made


# ── VAE Decode and Encode ───────────────────────────────────────────────────


def decode(
    vae: Any,
    family: networks.Family,
    latent_path: str,
    folder: str,
    step: Callable[[int, int], None] | None = None,
) -> list[str]:
    """Each picture of a latent (each frame of a video's), as a PNG file in `folder`; `step(i,
    n)` after each picture, or each latent frame of a video's."""
    tensors, _ = read(latent_path)
    z = tensors.get("latent")
    if z is None:
        raise Failed(400, "That isn't a latent: link one from Sample or VAE Encode")
    if z.shape[1] != family.channels:
        has, takes = z.shape[1], family.channels
        raise Failed(400, f"This latent has {has} channels: {family.name}'s VAE takes {takes}")
    if family.time:
        with torch.inference_mode():
            return wan_vae.decode(vae, z, folder, step)
    wan.refuse_video(z, f"{family.name}'s VAE")
    dtype = next(vae.parameters()).dtype
    files = []
    with torch.inference_mode():
        for one in z:
            one = one[None].to(_device(vae))
            if family.name == "Flux.2":
                one = flux2.unpacked(vae, one)
            image = vae.decode(one.to(dtype)).sample[0].float()
            pixels = (
                ((image.clamp(-1, 1) + 1) * 127.5)
                .round()
                .to(torch.uint8)
                .permute(1, 2, 0)
                .cpu()
                .numpy()
            )
            path = Path(folder) / f"{uuid.uuid4().hex}.png"
            Image.fromarray(pixels).save(path, "PNG", compress_level=4)
            files.append(str(path))
            if step:
                step(len(files), len(z))
    return files


def encode_image(
    vae: Any, image_path: str, folder: str, size: tuple[int, int] | None = None
) -> dict[str, Any]:
    """A picture's latent, the picture cut at its middle to a multiple of 16 pixels each way; or
    to `size`, scaled to cover it first, as a video's start image is."""
    with Image.open(image_path) as im:
        picture = im.convert("RGB")
    if size:
        w, h = size
        scale = max(w / picture.width, h / picture.height)
        wide, high = max(w, round(picture.width * scale)), max(h, round(picture.height * scale))
        picture = picture.resize((wide, high), Image.Resampling.LANCZOS)
    else:
        w, h = picture.width // 16 * 16, picture.height // 16 * 16
    if not w or not h:
        raise Failed(400, "The picture is smaller than 16 pixels")
    left, top = (picture.width - w) // 2, (picture.height - h) // 2
    picture = picture.crop((left, top, left + w, top + h))
    x = torch.frombuffer(bytearray(picture.tobytes()), dtype=torch.uint8).reshape(h, w, 3)
    dtype = next(vae.parameters()).dtype
    x = (x.permute(2, 0, 1).float() / 127.5 - 1)[None].to(_device(vae), dtype)
    shape = {"width": str(w), "height": str(h)}
    with torch.inference_mode():
        if wan_vae.is_vae(vae):
            z, shape["frames"] = wan_vae.encoded(vae, x), "1"
        else:
            z = vae.encode(x).latent_dist.mode().float()
        if hasattr(vae, "bn"):
            z = flux2.packed(vae, z)
    found = {"latent": write(folder, {"latent": z}, shape), "width": w, "height": h}
    return found | ({"frames": 1} if z.ndim == 5 else {})


def _device(module: Any) -> torch.device:
    return next(module.parameters()).device
