"""Wan (docs/ai/models/video.md#wan-21, #wan-22-ti2v): 2.1's text-to-video transformers, 1.3B and
14B, and VACE's, which follow control frames (`vace.py`), and 2.2's TI2V 5B, which starts from a
picture too, from their original names (ComfyUI's files) or diffusers'; and umT5-XXL, their text
encoder. Their VAEs are `wan_vae.py`'s.

A video's latent is `(batch, channels, frames, height, width)`, its frames `1 + (frames - 1) / 4` of
the video's, normalized by its VAE's mean and deviation for each channel, as the transformer takes
it, so Sample works on it as on any family's. A picture to start from is its VAE's latent of one
frame, kept as the first frame while the rest is made: put back before each step and given to the
transformer as already clean, its time 0, as Wan 2.2's own code does."""

from __future__ import annotations

from typing import Any

import configs
import networks
import quant
import torch
from networks import Failed, _load, _strip
from torch import nn

# How many of a prompt's tokens Wan reads; the transformer is given them padded with zeros to
# as many, as Wan's own code pads them.
TEXT_TOKENS = 512
# What isn't weights in ComfyUI's files: scaled fp8's marker, and umT5's SentencePiece model.
NOT_WEIGHTS = ("scaled_fp8", "spiece_model")
SIZES = {
    "Wan 2.1 T2V 1.3B": configs.WAN21_T2V_1_3B,
    "Wan 2.1 T2V 14B": configs.WAN21_T2V_14B,
    "Wan 2.1 VACE 1.3B": configs.WAN21_VACE_1_3B,
    "Wan 2.1 VACE 14B": configs.WAN21_VACE_14B,
    "Wan 2.2 TI2V 5B": configs.WAN22_TI2V_5B,
}
# The transformer's patches, 2 × 2 of the latent.
PATCH = 2


def transformer(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype, fp8: bool, name: str
) -> nn.Module:
    """Wan's transformer `name`, from its original names or diffusers'."""
    from diffusers.loaders.single_file_utils import convert_wan_transformer_to_diffusers
    from diffusers.models.transformers.transformer_wan import (
        WanRotaryPosEmbed,
        WanTransformer3DModel,
    )
    from diffusers.models.transformers.transformer_wan_vace import WanVACETransformer3DModel

    config = SIZES[name]
    sd = _strip(sd, "model.diffusion_model.", "diffusion_model.")
    for key in NOT_WEIGHTS:
        sd.pop(key, None)
    if "head.modulation" in sd:
        sd = convert_wan_transformer_to_diffusers(sd)
    with torch.device("meta"):
        made = WanVACETransformer3DModel if "vace_layers" in config else WanTransformer3DModel
        model = made(**config)
    model = _load(model, sd, meta, dtype, fp8)
    # Its rotary embedding's frequencies are made, not loaded.
    model.rope = WanRotaryPosEmbed(
        config["attention_head_dim"], config["patch_size"], config["rope_max_seq_len"]
    )
    # diffusers reads the time embedder's type from its parameters, which a layer kept as
    # stored hasn't: it's small, so it's made plain.
    _plain(model.condition_embedder.time_embedder, dtype)
    return model


def _plain(module: nn.Module, dtype: torch.dtype) -> None:
    """Each of `module`'s layers kept as stored made an ordinary linear layer of `dtype`."""
    for name, child in list(module.named_children()):
        if not isinstance(child, quant.Linear):
            continue
        weight = child.stored().to(dtype)
        with torch.device("meta"):
            plain = nn.Linear(weight.shape[1], weight.shape[0], bias=child.bias is not None)
        plain.weight = nn.Parameter(weight, requires_grad=False)
        if child.bias is not None:
            plain.bias = nn.Parameter(child.bias.to(dtype), requires_grad=False)
        setattr(module, name, plain)


def predict(
    model: Any,
    x: torch.Tensor,
    sigma: float,
    states: list[torch.Tensor],
    timestep: float,
    kept: bool = False,
    control: dict[str, torch.Tensor] | None = None,
) -> torch.Tensor:
    """The video the transformer sees in latent `x` at `sigma` (its `timestep`), prompted by
    `states`, one for each in the batch, each padded with zeros to 512 tokens: it gives the
    velocity from the video to the noise. With the first frame `kept`, that frame's patches are
    given the time 0, a time for each patch, as Wan 2.2 TI2V takes them. VACE's is given its
    `control` too (`vace.control`)."""
    dtype = next(model.parameters()).dtype
    padded = torch.zeros(len(states), TEXT_TOKENS, states[0].shape[-1])
    for i, s in enumerate(states):
        padded[i, : min(len(s), TEXT_TOKENS)] = s[:TEXT_TOKENS]
    if kept:
        b, _, t, h, w = x.shape
        frame = (h // PATCH) * (w // PATCH)
        times = torch.full((b, t * frame), timestep, device=x.device)
        times[:, :frame] = 0.0
    else:
        times = torch.full((x.shape[0],), timestep, device=x.device)
    velocity = model(
        hidden_states=x.to(dtype),
        timestep=times,
        encoder_hidden_states=padded.to(x.device, dtype),
        return_dict=False,
        **{k: v.to(x.device, dtype) for k, v in (control or {}).items()},
    )[0]
    return x - sigma * velocity.float()


# ── umT5-XXL ────────────────────────────────────────────────────────────────


def umt5(sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype) -> nn.Module:
    """umT5-XXL's encoder, in transformers' names, as ComfyUI's files have it; a whole model's
    decoder is left out."""
    from transformers import UMT5Config, UMT5EncoderModel

    for key in NOT_WEIGHTS:
        sd.pop(key, None)
    for key in [k for k in sd if k.startswith(("decoder.", "lm_head."))]:
        del sd[key]
    shared = sd.get("shared.weight", sd.get("encoder.embed_tokens.weight"))
    if shared is not None:
        sd["shared.weight"] = sd["encoder.embed_tokens.weight"] = shared
    with torch.device("meta"):
        model = UMT5EncoderModel(UMT5Config(**configs.UMT5_XXL))
    model = _load(model, sd, meta, dtype)
    # One embedding, so it's held and counted once.
    model.encoder.embed_tokens = model.shared
    return model


def encode(encoder: Any, text: str) -> torch.Tensor:
    """umT5's last hidden states of `text`'s tokens and its end, at most 512, as Wan takes them:
    the padding Wan's own code adds is masked, so it's left out, and added as zeros by
    `predict`."""
    ids = networks.tokenizer("umt5").encode(text.strip()).ids[:TEXT_TOKENS]
    device = next(encoder.parameters()).device
    out = encoder(input_ids=torch.tensor([ids], device=device))
    return out.last_hidden_state[0]


def latent(body: dict[str, Any], family: networks.Family, given: torch.Tensor | None):
    """Sample's latent for a Wan model: one given (a picture's is a video of one frame), or an
    empty one of `width` × `height` × `frames` (a frame for every four after the first) and
    `trim` more before them (a VACE reference picture's), its sides whole patches."""
    if given is not None:
        made = given.unsqueeze(2) if given.ndim == 4 else given
    else:
        w, h, batch = int(body["width"]), int(body["height"]), int(body.get("batch") or 1)
        frames = max(1, int(body.get("frames") or 1))
        t = (frames - 1) // family.time + 1 + int(body.get("trim") or 0)
        made = torch.zeros(batch, family.channels, t, h // family.scale, w // family.scale)
    if made.shape[-1] % PATCH or made.shape[-2] % PATCH:
        side = family.scale * PATCH
        raise Failed(
            400, f"{family.name} makes videos whose Width and Height are multiples of {side}"
        )
    return made


def start(given: torch.Tensor | None, family: networks.Family, latent: torch.Tensor):
    """The first frame's latent of the picture a video starts from, `(1, channels, 1, height,
    width)`, checked against `latent`'s; None for none."""
    if given is None:
        return None
    if not family.starts:
        raise Failed(
            400, f"{family.name} makes video from text alone: a start image needs Wan 2.2 TI2V"
        )
    if given.ndim != 5 or given.shape[1] != latent.shape[1] or given.shape[2] != 1:
        raise Failed(400, f"That isn't a start image's latent for {family.name}")
    if given.shape[-2:] != latent.shape[-2:]:
        raise Failed(400, "The start image's latent isn't the video's size")
    return given[:1].float()


def keep(x: torch.Tensor, first: torch.Tensor | None) -> torch.Tensor:
    """`x` with its first frame put back as `first`, in place, as a sampler keeps its `x`."""
    if first is not None:
        x[:, :, :1] = first.to(x.device, x.dtype)
    return x


def refuse_video(latent: torch.Tensor, what: str) -> None:
    """A video's latent given to a family that makes pictures, `what`."""
    if latent.ndim == 5:
        raise Failed(400, f"This latent is a video's: {what} makes pictures")
