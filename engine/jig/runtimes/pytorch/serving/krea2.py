"""Krea 2 (docs/ai/models/generating-images.md#krea-2): its prompt read by Qwen3-VL 4B, and its
transformer run on its latents, as diffusers' pipeline (`Krea2Pipeline`) reads and runs them.

The prompt is the user's turn of the Qwen-Image chat template, after a system turn asking for the
picture to be described, and Qwen3-VL's hidden states after twelve of its layers are kept for
each token from the prompt's first, stacked: a conditioning is (tokens, 12, 2560). The pipeline
pads the prompt to 512 tokens before the template's last five (the assistant's turn begun), but
the padding is masked and takes no positions, so the tokens kept have the same states without
it, and Krea 2's transformer masks it too: a conditioning is the prompt's tokens and the five,
512 at most, and none of the padding.

A latent JIG keeps is the Qwen Image VAE's, 16 channels normalized as Wan 2.1's are
(`wan_vae.py`), which Krea 2's transformer takes too; it sees each 2 × 2 of it as a token of 64,
after the prompt's, and gives the velocity from the picture to the noise."""

from __future__ import annotations

import json
from typing import Any

import configs
import torch
from networks import Failed, _load, _strip, tokenizer
from torch import nn

# The template's turns, as the pipeline writes them (its system turn in its own words).
SYSTEM = (
    "<|im_start|>system\nDescribe the image by detailing the color, shape, size, texture, "
    "quantity, text, spatial relationships of the objects and background:<|im_end|>\n"
    "<|im_start|>user\n"
)
END = "<|im_end|>\n<|im_start|>assistant\n"
# The system turn's tokens, which aren't kept, and the end's.
SYSTEM_TOKENS, END_TOKENS = 34, 5
# A conditioning's tokens at most, the end's among them.
MAX_TOKENS = 512
# The hidden states kept: 0 is the embeddings, and each after that the layer's of that number.
LAYERS = (2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35)


def text_encoder(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype
) -> nn.Module:
    """Qwen3-VL 4B's language model, its vision tower not loaded nor its layers after the last
    whose states are kept; that one's are its own, before the final norm. Its names are
    transformers' (`model.language_model.`) or, in Comfy-Org's fp8 file, `model.`'s."""
    from transformers.models.qwen3_vl.configuration_qwen3_vl import Qwen3VLTextConfig
    from transformers.models.qwen3_vl.modeling_qwen3_vl import (
        Qwen3VLTextModel,
        Qwen3VLTextRotaryEmbedding,
    )

    sd = _strip(sd, "model.language_model.", "model.")
    for key in list(sd):
        layer = key.split(".")[1] if key.startswith("layers.") else None
        if not key.startswith(("embed_tokens.", "layers.", "norm.")) or (
            layer is not None and int(layer) >= LAYERS[-1]
        ):
            del sd[key]
    config = Qwen3VLTextConfig(**{**configs.QWEN3_VL_4B, "num_hidden_layers": LAYERS[-1]})
    # The last layer's states as it gives them, not normed as a language model's last are.
    config.tie_last_hidden_states = False
    with torch.device("meta"):
        model = Qwen3VLTextModel(config)
    _load(model, sd, meta, dtype)
    # Its rotary embedding's frequencies are made, not loaded.
    model.rotary_emb = Qwen3VLTextRotaryEmbedding(config)
    return model


def encode(encoder: Any, text: str) -> torch.Tensor:
    """The conditioning of `text`: the template's tokens, the prompt's cut so they're at most
    512 with the end's, and Qwen3-VL's states after each of `LAYERS` for each from the prompt's
    first."""
    words = tokenizer()
    ids = words.encode(SYSTEM + text).ids[: SYSTEM_TOKENS + MAX_TOKENS - END_TOKENS]
    ids += words.encode(END).ids
    device = next(encoder.parameters()).device
    out = encoder(input_ids=torch.tensor([ids], device=device), output_hidden_states=True)
    return torch.stack([out.hidden_states[k][0] for k in LAYERS], dim=1)[SYSTEM_TOKENS:]


# ── The transformer ─────────────────────────────────────────────────────────


def transformer(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype, fp8: bool
) -> nn.Module:
    """Krea 2's transformer, Turbo's or Raw's, from its original names (`blocks.0.attn.wq`) or
    diffusers'; each layer's original name is kept by its own (`original_names`) for LoRAs that
    use them. Comfy-Org's plain fp8 Turbo has two layers the network hasn't (`last.up` and
    `last.down`), left out. Its norms are kept in fp32, as diffusers keeps them, their scales
    being added to 1."""
    from diffusers.loaders.single_file_utils import (
        convert_krea2_transformer_checkpoint_to_diffusers as convert,
    )
    from diffusers.models.transformers.transformer_krea2 import (
        Krea2RMSNorm,
        Krea2Transformer2DModel,
    )

    sd = _strip(sd, "model.diffusion_model.", "diffusion_model.")
    original: dict[str, str] = {}
    if "img_in.weight" not in sd:
        for key in [k for k in sd if k.startswith(("last.up.", "last.down."))]:
            del sd[key]
        original = _names([k.removesuffix(".weight") for k in sd if k.endswith(".weight")], convert)
        meta = _renamed_meta(meta, convert)
        sd = convert(sd)
    with torch.device("meta"):
        model = Krea2Transformer2DModel(**configs.KREA2)
    model = _load(model, sd, meta, dtype, fp8)
    model.original_names = original
    for module in model.modules():
        if isinstance(module, Krea2RMSNorm):
            module.float()
    return model


def _names(layers: list[str], convert: Any) -> dict[str, str]:
    """Each of `layers` (`blocks.0.attn.wq`) by its name in diffusers', as `convert` names it.
    It only renames a layer's weight, so it's given each one's index as its weight."""
    named = convert({f"{name}.weight": torch.tensor(i) for i, name in enumerate(layers)})
    return {layers[int(i)]: new.removesuffix(".weight") for new, i in named.items()}


def _renamed_meta(meta: dict[str, str], convert: Any) -> dict[str, str]:
    """The metadata's quantized layers in diffusers' names too, as `convert` names them."""
    raw = meta.get("_quantization_metadata")
    if not raw:
        return meta
    data = json.loads(raw)
    layers = data.get("layers") or {}
    found = {new: layers[old] for old, new in _names(list(layers), convert).items()}
    return {**meta, "_quantization_metadata": json.dumps({**data, "layers": found})}


def whole(latent: torch.Tensor) -> None:
    """A latent the transformer can take: its sides whole 2 × 2 patches."""
    if latent.shape[-1] % 2 or latent.shape[-2] % 2:
        raise Failed(400, "Krea 2 makes pictures whose Width and Height are multiples of 16")


def predict(model: Any, x: torch.Tensor, sigma: float, states: list[torch.Tensor]) -> torch.Tensor:
    """The picture the transformer sees in latent `x` at `sigma`, prompted by `states` (one for
    each in the batch, of a length): it's given each 2 × 2 of `x` as a token after the prompt's,
    each with its place, (0, row, column), the prompt's (0, 0, 0), and the sigma as its time."""
    dtype = model.final_layer.scale_shift_table.dtype
    b, c, h, w = x.shape
    rows, cols = h // 2, w // 2
    tokens = x.reshape(b, c, rows, 2, cols, 2).permute(0, 2, 4, 1, 3, 5)
    text = torch.stack(states).to(x.device, dtype)
    image = torch.zeros(rows, cols, 3)
    image[..., 1] = torch.arange(rows)[:, None]
    image[..., 2] = torch.arange(cols)[None, :]
    places = torch.cat([torch.zeros(text.shape[1], 3), image.reshape(-1, 3)])
    out = model(
        hidden_states=tokens.reshape(b, rows * cols, c * 4).to(dtype),
        encoder_hidden_states=text,
        timestep=torch.full((b,), sigma, device=x.device),
        position_ids=places.to(x.device),
        return_dict=False,
    )[0]
    velocity = out.float().reshape(b, rows, cols, c, 2, 2).permute(0, 3, 1, 4, 2, 5)
    return x - sigma * velocity.reshape(b, c, h, w)
