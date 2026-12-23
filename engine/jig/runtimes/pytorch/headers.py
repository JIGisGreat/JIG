"""What an image model's file is (docs/ai/models/image-runtime.md#image-model-files), read from its
header: a `.safetensors` file starts with the header's length (eight bytes) and the header, JSON
naming each tensor with its type, shape and where its bytes are. That's all that's read, from a file
or the start of its download: a few hundred kilobytes, not the weights.

Its kind (the folder it goes in), family and parameters come from the tensors' names and shapes, as
ComfyUI tells them: a checkpoint has a diffusion model and a VAE together, a LoRA's tensors are
`lora_A` and `lora_B` (or `lora_down` and `lora_up`), its family told by `lora_parts.py`, and each
family has tensors of its own (Z-Image's caption embedder 3,840 wide, Flux's double blocks, Stable
Diffusion's input blocks). An upscale model is told by the tensors Spandrel tells its architecture
by, for the common ones (`upscalers.py`), a face restorer or face detector likewise
(`face_parts.py`), a depth, background or segment model by its backbone (`depth_parts.py`,
`background_parts.py`, `segment_parts.py`), a speech model by its encoder (`speech_parts.py`),
Generate Music's and Generate Geometry's files by theirs (`music_parts.py`, `shape_parts.py`) and a
ControlNet by its picture input (`controlnet_parts.py`); one in `upscale_models/` or
`face_restorers/` is Spandrel's to tell when it's loaded, one kept as a `.pth` (or SAM 2's `.pt`)
is read by `pth.py`, and YuNet's ONNX file by `face_parts.py`. A file none of these fit is
listed with no family."""

from __future__ import annotations

import json
import re
import struct
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from ...messages import Message, Said, msg
from . import face_parts, pth
from .background_parts import background_kind
from .controlnet_parts import controlnet_kind, union_types
from .depth_parts import depth_kind
from .face_parts import face_kind
from .lora_parts import lora_family
from .music_parts import music_kind
from .segment_parts import segment_kind
from .shape_parts import shape_kind
from .speech_parts import speech_kind
from .upscalers import upscale_family

# The most a header may be: a model's has a line per tensor, a few hundred kilobytes.
MAX_HEADER = 64 * 1024 * 1024

KIND_LABELS = {
    "diffusion_models": "Diffusion model",
    "text_encoders": "Text encoder",
    "vae": "VAE",
    "loras": "LoRA",
    "checkpoints": "Checkpoint",
    "upscale_models": "Upscale model",
    "face_restorers": "Face restorer",
    "face_detectors": "Face detector",
    "depth_models": "Depth model",
    "background_models": "Background model",
    "segment_models": "Segment model",
    "speech_models": "Speech model",
    "music_models": "Music model",
    "3d_models": "3D model",
    "clip_vision": "Image encoder",
    "controlnet": "ControlNet",
}

# How each type is said, as people say a file's precision.
PRECISIONS = {
    "F64": "fp64",
    "F32": "fp32",
    "F16": "fp16",
    "BF16": "bf16",
    "F8_E4M3": "fp8",
    "F8_E5M2": "fp8",
    "I8": "int8",
    "U8": "4-bit",
}
# Precisions a diffusion model can be loaded from as fp8, halving it (Weight Type).
WIDE = {"fp32", "fp16", "bf16"}

# What a tensor's name ends with when it's a quantization's scale or settings, not weights.
_AUX = re.compile(r"(comfy_quant|scale_weight|weight_scale|scale_input|input_scale|scaled_fp8)$")
_LORA = re.compile(r"(lora_(A|B|up|down)\b|\.lora\.(up|down)\b|\.(hada|lokr)_)")
_PREFIXES = ("model.diffusion_model.", "diffusion_model.")
# A checkpoint's three parts, each loaded as a part of its own (`checkpoints/x.safetensors#vae`):
# its kind and the tensors it is.
PIECES = {
    "model": ("diffusion_models", ("model.diffusion_model.",)),
    "text_encoder": ("text_encoders", ("cond_stage_model.", "conditioner.embedders.")),
    "vae": ("vae", ("first_stage_model.",)),
}
# A checkpoint's text encoder by its family: Stable Diffusion XL has two.
CHECKPOINT_ENCODERS = {"Stable Diffusion 1.5": "CLIP-L", "Stable Diffusion XL": "CLIP-L and CLIP-G"}
# Flux.2's models by their text input's width, three of their text encoder's layers side by side
# (Qwen3 4B's, Qwen3 8B's, Mistral Small 3.1's).
FLUX2 = {7680: "Flux.2 Klein 4B", 12288: "Flux.2 Klein 9B", 15360: "Flux.2 Dev"}
# Qwen3's sizes by their width, as its text encoders are named (Z-Image's is Qwen3 4B).
_QWEN3 = {1024: "0.6B", 2048: "1.7B", 2560: "4B", 4096: "8B"}
# Qwen3-VL's, as Krea 2's is named (Qwen3-VL 4B).
_QWEN3_VL = {2048: "2B", 2560: "4B", 4096: "8B"}
# Wan's models by their latents' channels and width; and its VAEs by their latents' channels.
WAN = {(16, 1536): "Wan 2.1 T2V 1.3B", (16, 5120): "Wan 2.1 T2V 14B", (48, 3072): "Wan 2.2 TI2V 5B"}
WAN_VACE = {1536: "Wan 2.1 VACE 1.3B", 5120: "Wan 2.1 VACE 14B"}
WAN_VAES = {16: "Wan 2.1", 48: "Wan 2.2"}


class NotSafetensors(Said, ValueError):
    """A file that isn't safetensors, and `why`, which ``of`` says of a file by its name."""

    def __init__(self, why: str, **values: object):
        self.why = Message(why, **values)
        super().__init__(msg("It isn't a safetensors file: {why}"), why=self.why)

    def of(self, file: str) -> Message:
        return Message("{file} isn't a safetensors file: {why}", file=file, why=self.why)


# What `read_file` raises for a file it can't read, each with `of`, said of the file by its name.
UNREADABLE = (NotSafetensors, pth.NotPth, face_parts.NotYuNet)


# ── Reading ─────────────────────────────────────────────────────────────────


def _length(start: bytes) -> int:
    (n,) = struct.unpack("<Q", start[:8])
    if not 2 <= n <= MAX_HEADER:
        raise NotSafetensors("its header's length makes no sense")
    return n


def _parse(data: bytes) -> dict[str, Any]:
    try:
        header = json.loads(data)
    except ValueError as e:
        raise NotSafetensors("its header isn't JSON") from e
    if not isinstance(header, dict):
        raise NotSafetensors("its header isn't an object")
    for name, t in header.items():
        if name != "__metadata__" and not (
            isinstance(t, dict) and isinstance(t.get("shape"), list) and "dtype" in t
        ):
            raise NotSafetensors("its tensor {name} isn't described", name=repr(name))
    return header


def read_file(path: Path, name: str = "") -> dict[str, Any]:
    """A file's header: each tensor's `{dtype, shape, data_offsets}` by name, and
    `__metadata__`. A NotSafetensors when it isn't one; a `.pth` file's tensors as one's, or a
    `pth.NotPth`, and an ONNX file's as `face_parts.read_file` gives it, by its `name` (an
    upload's) or else its path."""
    if (name or path.name).lower().endswith((".pth", ".pt")):
        return pth.read_file(path)
    if (name or path.name).lower().endswith(face_parts.ONNX):
        return face_parts.read_file(path)
    with path.open("rb") as f:
        start = f.read(8)
        if len(start) < 8:
            raise NotSafetensors("it's too short")
        n = _length(start)
        data = f.read(n)
    if len(data) < n:
        raise NotSafetensors("it ends inside its header")
    return _parse(data)


async def read_stream(chunks: AsyncIterator[bytes]) -> dict[str, Any]:
    """A file's header from the start of its download, which can then be stopped."""
    got = bytearray()
    need: int | None = None
    async for chunk in chunks:
        got += chunk
        if need is None and len(got) >= 8:
            need = 8 + _length(bytes(got[:8]))
        if need is not None and len(got) >= need:
            return _parse(bytes(got[8:need]))
    raise NotSafetensors("it ends inside its header")


# ── What it is ──────────────────────────────────────────────────────────────


def describe(header: dict[str, Any]) -> dict[str, Any]:
    """What a file is: `kind` (its folder's name, None when it's none JIG knows), `family`
    ("" when it isn't one JIG knows), `parameters` (a count) with its `size_label` (6.2B), the
    `precision` most of its bytes are in, a checkpoint's `pieces`, each part's bytes, and a Union
    ControlNet's `types`."""
    if (onnx := face_parts.describe(header)) is not None:
        return onnx
    tensors = {k: v for k, v in header.items() if k != "__metadata__"}
    meta = header.get("__metadata__") or {}
    kind, family = _kind(tensors, meta if isinstance(meta, dict) else {})
    count = parameters(tensors)
    found = {
        "kind": kind,
        "family": family,
        "parameters": count,
        "size_label": size_label(count),
        "precision": precision(tensors),
    }
    if kind == "controlnet" and (types := union_types(tensors)):
        found["types"] = types
    if kind == "checkpoints":
        found["pieces"] = {
            piece: sum(_bytes(t) for k, t in tensors.items() if k.startswith(prefixes))
            for piece, (_, prefixes) in PIECES.items()
        }
    return found


def parts_needed(kind: str) -> tuple[str, ...]:
    """The kinds of file a model of `kind` (its folder) needs beside it to make a picture: a
    checkpoint has its own (`PIECES`, as Load Checkpoint gives them), a diffusion model the rest
    of them, as Load Text Encoder and Load VAE give them; anything else none."""
    if kind != PIECES["model"][0]:
        return ()
    return tuple(k for k, _ in PIECES.values() if k != kind)


def piece_family(kind: str, family: str) -> str:
    """The family of a checkpoint's part of `kind`, by the checkpoint's `family`."""
    if kind == "vae":
        return "Stable Diffusion"
    if kind == "text_encoders":
        return CHECKPOINT_ENCODERS.get(family, "")
    return family


def _bytes(t: dict[str, Any]) -> int:
    offsets = t.get("data_offsets") or [0, 0]
    return int(offsets[1]) - int(offsets[0])


def parameters(tensors: dict[str, Any]) -> int:
    """How many weights: each tensor's elements, a 4-bit one's two to a byte, its scales and
    quantization settings left out."""
    total = 0
    for name, t in tensors.items():
        if _AUX.search(name):
            continue
        n = 1
        for s in t["shape"]:
            n *= int(s)
        packed = t["dtype"] == "U8" and f"{name.rsplit('.', 1)[0]}.comfy_quant" in tensors
        total += n * 2 if packed else n
    return total


def size_label(n: int) -> str:
    if n >= 1e9:
        return f"{n / 1e9:.1f}B".replace(".0B", "B")
    return f"{round(n / 1e6)}M" if n >= 1e6 else ""


def precision(tensors: dict[str, Any]) -> str:
    """The precision most of its bytes are stored in."""
    held: Counter[str] = Counter()
    for t in tensors.values():
        held[t["dtype"]] += _bytes(t)
    if not held:
        return ""
    dtype = held.most_common(1)[0][0]
    return PRECISIONS.get(dtype, dtype.lower())


def _kind(tensors: dict[str, Any], meta: dict[str, Any]) -> tuple[str | None, str]:
    names = tensors.keys()
    if any(_LORA.search(k) for k in names):
        return "loras", lora_family(tensors, meta)
    # A ControlNet in the original names has a U-Net's input blocks, so it's told first.
    if (controlnet := controlnet_kind(tensors))[0]:
        return controlnet
    if any(k.startswith("first_stage_model.") for k in names) and any(
        k.startswith("model.diffusion_model.") for k in names
    ):
        return "checkpoints", _diffusion_family(_strip(tensors, "model.diffusion_model.")) or ""
    for prefix in _PREFIXES:
        if all(k.startswith(prefix) for k in names):
            return "diffusion_models", _diffusion_family(_strip(tensors, prefix)) or ""
    if family := _diffusion_family(tensors):
        return "diffusion_models", family
    if (face := face_kind(tensors))[0]:
        return face
    if (depth := depth_kind(tensors))[0]:
        return depth
    if (background := background_kind(tensors))[0]:
        return background
    if (segment := segment_kind(tensors))[0]:
        return segment
    if (speech := speech_kind(tensors))[0]:
        return speech
    if (music := music_kind(tensors))[0]:
        return music
    if (shape := shape_kind(tensors))[0]:
        return shape
    if family := upscale_family(tensors):
        return "upscale_models", family
    if (vae := _vae_family(_strip(tensors, "vae."))) is not None:
        return "vae", vae
    if (encoder := _encoder_family(tensors)) is not None:
        return "text_encoders", encoder
    return None, ""


def _strip(tensors: dict[str, Any], prefix: str) -> dict[str, Any]:
    return {k.removeprefix(prefix): v for k, v in tensors.items()}


def _shape(tensors: dict[str, Any], name: str) -> list[int]:
    t = tensors.get(name)
    return [int(s) for s in t["shape"]] if t else []


def _diffusion_family(t: dict[str, Any]) -> str | None:
    if "txtfusion.projector.weight" in t or "text_fusion.projector.weight" in t:
        return "Krea 2"  # its text's layers weighed into one, in the original names or diffusers'
    if "head.modulation" in t or "condition_embedder.time_proj.weight" in t:
        return _wan(t)
    if width := _shape(t, "cap_embedder.1.weight"):
        return "Z-Image" if width[0] == 3840 else "Lumina 2"
    if "double_blocks.0.img_attn.qkv.weight" in t:
        if _shape(t, "img_in.weight")[1:] == [64]:
            return "Flux.1"
        return FLUX2.get((_shape(t, "txt_in.weight") or [0])[-1], "Flux.2")
    if "joint_blocks.0.x_block.attn.qkv.weight" in t:
        return "Stable Diffusion 3"
    if "input_blocks.0.0.weight" in t:
        if "label_emb.0.0.weight" in t:
            return "Stable Diffusion XL"
        context = _shape(t, "input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight")
        return "Stable Diffusion 2" if context[1:] == [1024] else "Stable Diffusion 1.5"
    return None


def _wan(t: dict[str, Any]) -> str:
    """A Wan model's family, by its latents' channels and its width; its VACE and image-to-video
    models by what they have beside, VACE's by its width too."""
    patch = _shape(t, "patch_embedding.weight") or [0]
    if any(k.startswith("vace_") for k in t):
        return WAN_VACE.get(patch[0], "Wan VACE")
    if any(k.startswith(("img_emb.", "condition_embedder.image_embedder.")) for k in t):
        return "Wan I2V"
    return WAN.get((patch[1], patch[0]), "Wan") if len(patch) == 5 else "Wan"


def _vae_family(t: dict[str, Any]) -> str | None:
    """A VAE's family by its latents' channels: Stable Diffusion's four, Flux.1's sixteen (which
    Z-Image uses too), Flux.2's thirty-two, and a video's (Wan's, its convolutions in time too)
    sixteen or forty-eight. None when it isn't a VAE."""
    conv = _shape(t, "decoder.conv1.weight") or _shape(t, "decoder.conv_in.weight")
    if len(conv) == 5 and any(k.startswith("encoder.") for k in t):
        return WAN_VAES.get(conv[1], "Wan")
    if len(conv) != 4 or not any(k.startswith("encoder.") for k in t):
        return None
    return {4: "Stable Diffusion", 16: "Flux.1", 32: "Flux.2"}.get(conv[1], "")


def _encoder_family(t: dict[str, Any]) -> str | None:
    if embed := _shape(t, "model.language_model.embed_tokens.weight"):
        return _qwen_vl(t, embed, "model.language_model.")
    if embed := _shape(t, "model.embed_tokens.weight"):
        vocab, width = embed[0], embed[-1]
        if any(k.startswith("model.visual.") for k in t):
            return _qwen_vl(t, embed, "model.")
        if vocab == 151936 and "model.layers.0.self_attn.q_norm.weight" in t:
            return f"Qwen3 {_QWEN3[width]}" if width in _QWEN3 else "Qwen3"
        if vocab in (151936, 152064):
            return "Qwen2.5-VL" if any(k.startswith("visual.") for k in t) else "Qwen2.5"
        if vocab in (256000, 262144, 262208):
            return "Gemma"
        return ""
    for prefix in ("", "transformer."):
        if embed := _shape(t, f"{prefix}text_model.embeddings.token_embedding.weight"):
            return {768: "CLIP-L", 1024: "OpenCLIP-H", 1280: "CLIP-G"}.get(embed[1], "CLIP")
    if width := _shape(t, "encoder.block.0.layer.0.SelfAttention.q.weight"):
        # umT5 has a relative attention bias in every block, T5 in its first alone.
        if "encoder.block.1.layer.0.SelfAttention.relative_attention_bias.weight" in t:
            return "umT5-XXL" if width[1] == 4096 else "umT5"
        return "T5-XXL" if width[1] == 4096 else "T5"
    return None


def _qwen_vl(t: dict[str, Any], embed: list[int], prefix: str) -> str:
    """A vision-language model's language model, as transformers names Qwen3-VL's and
    Qwen2.5-VL's (`model.language_model.`, its vision tower `model.visual.`), or as Comfy-Org's
    fp8 Qwen3-VL has it (`model.`, beside `model.visual.`): Qwen3-VL's has a norm of its queries,
    its size by its width; one of experts is said with no size."""
    if f"{prefix}layers.0.self_attn.q_norm.weight" not in t:
        return "Qwen2.5-VL" if embed[0] in (151936, 152064) else ""
    if any(".mlp.experts." in k for k in t):
        return "Qwen3-VL"
    return f"Qwen3-VL {_QWEN3_VL[embed[-1]]}" if embed[-1] in _QWEN3_VL else "Qwen3-VL"
