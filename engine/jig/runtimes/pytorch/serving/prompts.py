"""Encode Prompt's step (docs/ai/models/generating-images.md): a prompt as the conditioning its
family's diffusion models take, written as `steps.py` writes conditionings."""

from __future__ import annotations

from typing import Any

import krea2
import networks
import torch
import wan
from steps import _device, write

# Most of a prompt's tokens Qwen3 is given, as Z-Image's pipeline has it; Flux.2's are padded to
# as many with Qwen's end of text, and its hidden states read from these layers.
MAX_TOKENS = 512
QWEN_PAD = 151643
FLUX2_LAYERS = (9, 18, 27)
# CLIP's tokens: the start and end of a text, and how many it reads at once between them.
START, END, CHUNK = 49406, 49407, 75


def encode(encoder: Any, family: networks.Family, text: str, folder: str) -> str:
    """The conditioning of `text`, as its family's diffusion models take it, and for Stable
    Diffusion XL its `pooled` output too."""
    with torch.inference_mode():
        if family.name == "Qwen3 4B":
            tensors = {"conditioning": _qwen3(encoder, text)}
        elif family.name == "Qwen3 8B":
            tensors = {"conditioning": _qwen3_flux2(encoder, text)}
        elif family.name == "Qwen3-VL 4B":
            tensors = {"conditioning": krea2.encode(encoder, text)}
        elif family.name == "CLIP-L":
            tensors = {"conditioning": _clip_l(encoder, text)}
        elif family.name == "umT5-XXL":
            tensors = {"conditioning": wan.encode(encoder, text)}
        else:
            tensors = _clips(encoder, text)
    meta = {"encoder": family.name, "width": str(family.width)}
    return write(folder, {k: v.float() for k, v in tensors.items()}, meta)


def _qwen3(encoder: Any, text: str) -> torch.Tensor:
    """Qwen3's hidden states before its last layer, of the prompt as a user's turn of a chat,
    as Z-Image takes them."""
    chat = f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"
    ids = networks.tokenizer().encode(chat).ids[:MAX_TOKENS]
    out = encoder(input_ids=torch.tensor([ids], device=_device(encoder)), output_hidden_states=True)
    return out.hidden_states[-2][0]


def _qwen3_flux2(encoder: Any, text: str) -> torch.Tensor:
    """Qwen3's hidden states after its 9th, 18th and 27th layers side by side, of the prompt as a
    user's turn of a chat with no thinking, padded to 512 tokens, as Flux.2 Klein takes them."""
    chat = f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    ids = networks.tokenizer().encode(chat).ids[:MAX_TOKENS]
    mask = [1] * len(ids) + [0] * (MAX_TOKENS - len(ids))
    ids = ids + [QWEN_PAD] * (MAX_TOKENS - len(ids))
    device = _device(encoder)
    out = encoder(
        input_ids=torch.tensor([ids], device=device),
        attention_mask=torch.tensor([mask], device=device),
        output_hidden_states=True,
    )
    return torch.cat([out.hidden_states[k][0] for k in FLUX2_LAYERS], dim=-1)


def _chunks(text: str, pad: int) -> list[list[int]]:
    """A prompt's tokens as CLIP reads them, 75 at a time between its start and end, padded to
    77 with `pad`: a longer prompt is read in pieces, joined after, as ComfyUI reads it."""
    ids = networks.tokenizer("clip").encode(text, add_special_tokens=False).ids
    pieces = [ids[i : i + CHUNK] for i in range(0, len(ids), CHUNK)] or [[]]
    return [[START, *p, END] + [pad] * (CHUNK - len(p)) for p in pieces]


def _clip_l(encoder: Any, text: str) -> torch.Tensor:
    """CLIP-L's last hidden states, as Stable Diffusion 1.5 takes them."""
    ids = torch.tensor(_chunks(text, END), device=_device(encoder))
    return encoder(input_ids=ids).last_hidden_state.flatten(0, 1)


def _clips(encoder: Any, text: str) -> dict[str, torch.Tensor]:
    """Stable Diffusion XL's: CLIP-L's and CLIP-G's hidden states before their last layers side
    by side, and CLIP-G's pooled output of the prompt's first 75 tokens (CLIP-G pads with 0)."""
    device = _device(encoder)
    clip_l = encoder.clip_l(
        input_ids=torch.tensor(_chunks(text, END), device=device), output_hidden_states=True
    )
    clip_g = encoder.clip_g(
        input_ids=torch.tensor(_chunks(text, 0), device=device), output_hidden_states=True
    )
    states = torch.cat([clip_l.hidden_states[-2], clip_g.hidden_states[-2]], dim=-1)
    return {"conditioning": states.flatten(0, 1), "pooled": clip_g.text_embeds[0]}
