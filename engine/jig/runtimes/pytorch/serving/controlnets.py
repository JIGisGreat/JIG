"""Stable Diffusion's ControlNets (docs/ai/models/controlnets.md#controlnets): a ControlNet's file
built as diffusers' ControlNetModel, configured as its family's U-Net (`configs.py`), from the
original names (`control_model.input_hint_block…`, lllyasviel's and ComfyUI's) or diffusers'. As
Sample runs, each conditioning's ControlNets (`conditionings.py`, the engine's) see its picture
scaled to cover the latent, and their residuals, summed, are added to the U-Net's blocks for the
rows of the batch whose conditioning carries them, from their Start to their End. xinsir's Union for
XL, told by its task embedding, is diffusers' ControlNetUnionModel, given the type of its picture
or, for Auto, none, as ComfyUI gives it: its picture's features added as they are, unmixed.
Z-Image's is `z_image_control.py`'s."""

from __future__ import annotations

import contextlib
import inspect
import io
import json
from typing import Any

import configs
import networks
import torch
from networks import Failed
from noise import NOISE, at_fraction
from PIL import Image

# Stable Diffusion XL's added embedding in the original names, and diffusers'.
ADDED = {
    "label_emb.0.0.": "add_embedding.linear_1.",
    "label_emb.0.2.": "add_embedding.linear_2.",
}


def network(sd: dict[str, torch.Tensor], name: str, meta: dict[str, str], dtype: torch.dtype):
    """ControlNet `name`'s network from its file's tensors."""
    from diffusers import ControlNetModel, ControlNetUnionModel
    from diffusers.loaders.single_file_utils import convert_controlnet_checkpoint

    if name == "Z-Image":
        import z_image_control

        return z_image_control.network(sd, meta, dtype)
    sd = networks._strip(sd, "control_model.")
    union = "task_embedding" in sd
    unet = configs.SD15_UNET if name == "Stable Diffusion 1.5" else configs.SDXL_UNET
    cls = ControlNetUnionModel if union else ControlNetModel
    takes = inspect.signature(cls.__init__).parameters
    config = {k: v for k, v in unet.items() if k in takes}
    if union:
        layers = {k.split(".")[1] for k in sd if k.startswith("transformer_layes.")}
        config |= {
            "num_control_type": sd["task_embedding"].shape[0],
            "num_trans_layer": len(layers),
        }
        # Its picture's embedding is as wide as a ControlNet's (16 to 256), not diffusers' default.
        embedding = "controlnet_cond_embedding."
        widths = [sd[embedding + "conv_in.weight"].shape[0]]
        widths += [sd[f"{embedding}blocks.{i}.weight"].shape[0] for i in (1, 3, 5)]
        config["conditioning_embedding_out_channels"] = tuple(widths)
    if "input_hint_block.0.weight" in sd:
        added = {
            new + k.removeprefix(old): v
            for k, v in sd.items()
            for old, new in ADDED.items()
            if k.startswith(old)
        }
        converted = convert_controlnet_checkpoint(sd, config)
        sd = {k: v for k, v in converted.items() if v is not None} | added
    with torch.device("meta"):
        model = cls(**config)
    return networks._load(model, sd, meta, dtype)


def controls(
    tensors: dict[str, torch.Tensor],
    meta: dict[str, str],
    nets: dict[str, Any],
    family: networks.Family,
) -> list[dict[str, Any]]:
    """The ControlNets a conditioning carries, each with its network from `nets` (the parts
    loaded, by name), its picture, its Strength, and the sigmas it runs from (`high`) and to;
    one that takes latents (Z-Image's) with its VAE from `nets` too, and how latents are scaled
    from it."""
    found = []
    noise = NOISE[family.name]
    for c in json.loads(meta.get("controlnets") or "[]"):
        net = nets.get(c["file"])
        if net is None:
            raise Failed(409, f"{c['file']} isn't loaded")
        if c["family"] != family.name:
            raise Failed(
                400, f"{c['file']} is a ControlNet for {c['family']}: this is {family.name}"
            )
        data = tensors[c["hint"]].numpy().tobytes()
        with Image.open(io.BytesIO(data)) as im:
            picture = im.convert("RGB")
        found.append(
            {
                "net": net,
                "picture": picture,
                "strength": float(c["strength"]),
                # A Union ControlNet's type of picture, None for Auto; absent for another.
                "union": "type" in c,
                "type": c.get("type"),
                "high": at_fraction(noise, float(c["start"])),
                "low": at_fraction(noise, float(c["end"])),
                "hints": {},
            }
        )
        if c.get("vae"):
            vae = nets.get(c["vae"])
            if vae is None:
                raise Failed(409, f"{c['vae']} isn't loaded")
            found[-1] |= {"vae": vae, "scale": (family.shift, family.factor)}
    return found


def running(conds: list[dict[str, Any]], sigma: float) -> list[tuple[dict[str, Any], list[int]]]:
    """The ControlNets the conditionings carry that run at `sigma`, each with the rows of the
    batch whose conditioning carries it."""
    groups: dict[int, tuple[dict[str, Any], list[int]]] = {}
    for row, cond in enumerate(conds):
        for control in cond.get("controls", ()):
            if control["low"] <= sigma <= control["high"]:
                groups.setdefault(id(control), (control, []))[1].append(row)
    return list(groups.values())


def _hint(control: dict[str, Any], height: int, width: int) -> torch.Tensor:
    """A ControlNet's picture scaled to cover `width` × `height` and cut at its middle, as
    ComfyUI's is (nearest, so edges stay sharp), its values from 0 to 1; kept for the next step."""
    if (height, width) not in control["hints"]:
        p = control["picture"]
        scale = max(width / p.width, height / p.height)
        size = (max(width, round(p.width * scale)), max(height, round(p.height * scale)))
        p = p.resize(size, Image.Resampling.NEAREST)
        left, top = (p.width - width) // 2, (p.height - height) // 2
        p = p.crop((left, top, left + width, top + height))
        x = torch.frombuffer(bytearray(p.tobytes()), dtype=torch.uint8).reshape(height, width, 3)
        control["hints"][(height, width)] = x.permute(2, 0, 1).float() / 255
    return control["hints"][(height, width)]


def residuals(
    conds: list[dict[str, Any]],
    sigma: float,
    x: torch.Tensor,
    t: torch.Tensor,
    states: torch.Tensor,
    extra: dict[str, torch.Tensor] | None,
    size: tuple[int, int],
) -> tuple[list[torch.Tensor] | None, torch.Tensor | None]:
    """The residuals for the U-Net's down blocks and its middle block at `sigma`, given what it's
    given (`x` scaled, the timesteps `t`, the conditionings' `states` and XL's `extra`) and the
    picture's `size`: each ControlNet running then on the rows whose conditioning carries it,
    and the rows' sums. None for none."""
    down: list[torch.Tensor] | None = None
    mid: torch.Tensor | None = None
    for control, rows in running(conds, sigma):
        net = control["net"]
        dtype = next(net.parameters()).dtype
        index = torch.tensor(rows, device=x.device)
        hint = _hint(control, *size).to(x.device, dtype).expand(len(rows), -1, -1, -1)
        more = {k: v[index].to(dtype) for k, v in extra.items()} if extra else None
        given = (x[index].to(dtype), t[index], states[index].to(dtype))
        if control["union"]:
            d, m = _union(net, control, given, hint, more)
        else:
            d, m = net(
                *given,
                hint,
                conditioning_scale=control["strength"],
                added_cond_kwargs=more,
                return_dict=False,
            )
        if down is None or mid is None:
            down = [
                torch.zeros(len(conds), *r.shape[1:], device=x.device, dtype=r.dtype) for r in d
            ]
            mid = torch.zeros(len(conds), *m.shape[1:], device=x.device, dtype=m.dtype)
        for total, r in zip(down, d, strict=True):
            total[index] += r
        mid[index] += m
    return down, mid


def _union(
    net: Any,
    control: dict[str, Any],
    given: tuple[torch.Tensor, torch.Tensor, torch.Tensor],
    hint: torch.Tensor,
    more: dict[str, torch.Tensor] | None,
) -> tuple[list[torch.Tensor], torch.Tensor]:
    """A Union ControlNet's residuals: told its picture's type, one row of its task embedding; for
    Auto none, its picture's features added without the mix its transformer would make of them."""
    row = control["type"]
    types = torch.zeros(hint.shape[0], net.config.num_control_type, device=hint.device)
    if row is not None:
        types[:, row] = 1
    with _unmixed(net) if row is None else contextlib.nullcontext():
        return net(
            *given,
            [hint],
            types,
            [row or 0],
            conditioning_scale=[control["strength"]],
            added_cond_kwargs=more,
            return_dict=False,
        )


class _Nothing(torch.nn.Module):
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.zeros_like(x)


@contextlib.contextmanager
def _unmixed(net: Any):
    """`net` with nothing from its transformer's mix added to its picture's features (its
    spatial projection, zero), as a Union ControlNet told no type is run."""
    projection = net.spatial_ch_projs
    net.spatial_ch_projs = _Nothing()
    try:
        yield
    finally:
        net.spatial_ch_projs = projection
