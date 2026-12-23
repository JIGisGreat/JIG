"""Generate Music's three files told from their headers
(docs/ai/models/sound-and-3d.md#making-music), as ACE-Step's repository saves them: its music model
by the condition encoder and transformer together (`encoder.lyric_encoder.`,
`decoder.time_embed_r.`), its VAE, Oobleck in diffusers' names, by its first upsampling's kernel,
ten frames' worth (Stable Audio's, which is Oobleck too, upsamples by eight), and Qwen3 Embedding
saved without transformers' `model.` before its names, by its width. And `silence_latent.pt`, which
its music model needs, pinned by the repository's commit and its SHA-256: the engine downloads it
the first time it's needed, as Speak Text's voices are, since it isn't a model a folder takes."""

from __future__ import annotations

from typing import Any

FAMILY = "ACE-Step 1.5"
REPO = "ACE-Step/Ace-Step1.5"
REVISION = "19671f406d603126926c1b7e2adc169acbcade22"
SILENCE = "acestep-v15-turbo/silence_latent.pt"
SILENCE_SHA256 = "a778e9dd942f5e8b2c09c55370782d318834432b03dabbcdf70e6ed49ad6358b"
MODEL = ("encoder.lyric_encoder.embed_tokens.weight", "decoder.time_embed_r.linear_1.weight")
UPSAMPLE = "decoder.block.0.conv_t1.weight_v"
# Qwen3's sizes by their width, as `headers.py` names its text encoders.
QWEN3 = {1024: "0.6B", 2048: "1.7B", 2560: "4B", 4096: "8B"}


def music_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A music model's, its VAE's or its text encoder's kind and family; (None, "") for none."""
    if all(k in tensors for k in MODEL):
        return "music_models", FAMILY
    if (up := tensors.get(UPSAMPLE)) is not None and "encoder.conv1.weight_v" in tensors:
        return "vae", FAMILY if int(up["shape"][-1]) == 20 else "Oobleck"
    if (embed := tensors.get("embed_tokens.weight")) is not None and (
        "layers.0.self_attn.q_norm.weight" in tensors
    ):
        width = int(embed["shape"][-1])
        return "text_encoders", f"Qwen3 {QWEN3[width]}" if width in QWEN3 else "Qwen3"
    return None, ""
