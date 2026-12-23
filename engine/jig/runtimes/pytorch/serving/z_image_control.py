"""Z-Image's ControlNet (docs/ai/models/controlnets.md#controlnets): alibaba-pai's Turbo Fun Union,
built as diffusers' ZImageControlNetModel and configured from its file, which is in diffusers' names
already: its control layers spread evenly over the transformer's 30 (6 of them in 1.0, 15 in 2.0
and 2.1, 3 in 2.1's lite), its picture's channels from its patch embedding (16, or 33 with an
inpainting mask and picture, given none), and 2.0's control layers run in the noise refiner, told
from 2.1's by its refiner's projection, zero. It takes latents: its picture, scaled to cover the
latent's, is encoded by the VAE Apply ControlNet was given, as the latents are scaled, and kept
for the next step. It borrows the transformer's embedders and refiners as it runs, and its hints
are added to the transformer's layers."""

from __future__ import annotations

import contextlib
from typing import Any

import configs
import controlnets
import networks
import torch

EMBEDDER = "control_all_x_embedder.2-1.weight"
REFINER = "control_noise_refiner.0.before_proj.weight"
# What the ControlNet borrows from the transformer.
BORROWED = (
    "t_scale",
    "t_embedder",
    "all_x_embedder",
    "cap_embedder",
    "rope_embedder",
    "noise_refiner",
    "context_refiner",
    "x_pad_token",
    "cap_pad_token",
)


def network(sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype) -> Any:
    """Z-Image's ControlNet from its file's tensors."""
    from diffusers import ZImageControlNetModel

    embedder = sd.get(EMBEDDER)
    if embedder is None:
        raise networks.Failed(400, f"its file has no {EMBEDDER}: it isn't Z-Image's ControlNet")
    layers = len({k.split(".")[1] for k in sd if k.startswith("control_layers.")})
    spread = configs.Z_IMAGE["n_layers"] // layers
    config = {
        "control_layers_places": [i * spread for i in range(layers)],
        "control_in_dim": embedder.shape[1] // 4,
        "dim": embedder.shape[0],
        "n_heads": embedder.shape[0] // 128,
        "n_kv_heads": embedder.shape[0] // 128,
    }
    if REFINER in sd:
        refining = "control_layers" if not sd[REFINER].any() else "control_noise_refiner"
        config |= {"add_control_noise_refiner": refining, "control_refiner_layers_places": [0, 1]}
        if refining == "control_layers":
            sd = {k: v for k, v in sd.items() if not k.startswith("control_noise_refiner.")}
    with torch.device("meta"):
        model = ZImageControlNetModel(**config)
    return networks._load(model, sd, meta, dtype)


def samples(
    conds: list[dict[str, Any]],
    sigma: float,
    frames: list[torch.Tensor],
    t: torch.Tensor,
    states: list[torch.Tensor],
    model: Any,
) -> dict[int, torch.Tensor] | None:
    """The hints for the transformer's layers at `sigma`, given what it's given (each row's
    latent as a frame, the time `t` and the prompts' `states`): each ControlNet running then on
    the rows whose conditioning carries it, and the rows' sums, by layer. None for none."""
    groups = controlnets.running(conds, sigma)
    if not groups:
        return None
    found: dict[int, torch.Tensor] = {}
    for control, rows in groups:
        net = control["net"]
        dtype = next(net.parameters()).dtype
        context = _latent(control, frames[0].shape[-2:], net.config.control_in_dim)
        context = context.to(frames[0].device, dtype)
        with _borrowing(net, model):
            made = net(
                [frames[r] for r in rows],
                t[rows],
                [states[r] for r in rows],
                [context] * len(rows),
                conditioning_scale=control["strength"],
            )
        index = torch.tensor(rows, device=frames[0].device)
        for layer, hint in made.items():
            if layer not in found:
                found[layer] = torch.zeros(len(conds), *hint.shape[1:], dtype=hint.dtype)
                found[layer] = found[layer].to(hint.device)
            found[layer][index] += hint
    return found


def _latent(control: dict[str, Any], size: torch.Size, channels: int) -> torch.Tensor:
    """A ControlNet's picture as its context for a latent of `size`: scaled to cover the latent's
    picture and encoded by its VAE, scaled as the latents are, then given no mask or picture to
    inpaint (zeros, its other channels); kept for the next step."""
    key = ("latent", *size)
    if key not in control["hints"]:
        vae = control["vae"]
        shift, factor = control["scale"]
        height, width = (n * 8 for n in size)
        picture = controlnets._hint(control, height, width) * 2 - 1
        given = picture[None].to(next(vae.parameters()).device, next(vae.parameters()).dtype)
        z = (vae.encode(given).latent_dist.mode().float() - shift) * factor
        z = torch.cat([z, z.new_zeros(1, channels - z.shape[1], *z.shape[2:])], dim=1)
        control["hints"][key] = z[0].unsqueeze(1).cpu()
    return control["hints"][key]


@contextlib.contextmanager
def _borrowing(net: Any, model: Any):
    """`net` with the transformer's embedders and refiners as its own while it runs, set so they
    aren't its modules, which would be moved and counted with it."""
    for name in BORROWED:
        object.__setattr__(net, name, getattr(model, name))
    try:
        yield
    finally:
        for name in BORROWED:
            object.__setattr__(net, name, None)
