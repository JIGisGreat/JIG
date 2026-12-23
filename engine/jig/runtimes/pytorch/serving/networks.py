"""Each family JIG runs, and a part built from its file: the network made with no weights (its
configuration pinned in `configs.py`, so the worker never asks a hub), the file's tensors renamed
as diffusers and transformers name them, and loaded in, each linear layer's weight kept as stored
(`quant.py`).

What runs now (docs/ai/models/generating-images.md): Z-Image's diffusion model with Qwen3 4B as
its text encoder and Flux.1's VAE; Stable Diffusion 1.5's U-Net with CLIP-L, and XL's with CLIP-L
and CLIP-G, and their VAE, from a checkpoint or their own files; Flux.2 Klein 9B's transformer
(`flux2.py`) with Qwen3 8B, and Flux.2's VAE; Krea 2's transformer with Qwen3-VL 4B and the
Qwen Image VAE, Wan 2.1's (`krea2.py`); Wan 2.1's text-to-video transformers, its VACE's
(`vace.py`) and Wan 2.2 TI2V with umT5-XXL and each one's VAE (`wan.py`, `wan_vae.py`); Stable
Diffusion's ControlNets (`controlnets.py`); ACE-Step 1.5's text encoder and VAE; and TripoSG's
VAE (`triposg.py`)."""

from __future__ import annotations

import importlib
import lzma
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import configs
import quant
import torch
from torch import nn

TOKENIZERS = Path(__file__).parent


@dataclass
class Family:
    """What a family's part is: how its latents are kept and the conditioning it takes (a
    diffusion model's), the conditioning it gives (a text encoder's)."""

    kind: str
    name: str
    # Its latents' channels (a diffusion model's or a VAE's), and how much smaller than the
    # picture they are.
    channels: int = 0
    scale: int = 8
    # A diffusion model's conditioning, and a text encoder's: how wide, and from which encoder.
    width: int = 0
    encoder: str = ""
    # How a diffusion model's latents are scaled from its VAE's: `(latent - shift) * factor`.
    factor: float = 1.0
    shift: float = 0.0
    # A video's (Wan's): how many frames each latent frame after the first is; 0 for pictures.
    time: int = 0
    # A video model that starts from a picture given as its first frame (Wan 2.2 TI2V's).
    starts: bool = False


def _diffusion(name: str, channels: int, encoder: str, width: int, factor: float, shift: float):
    return Family("diffusion_models", name, channels, 8, width, encoder, factor, shift)


def _video(name: str, channels: int = 16, scale: int = 8, starts: bool = False) -> Family:
    return Family("diffusion_models", name, channels, scale, 4096, "umT5-XXL", 1.0, 0.0, 4, starts)


# Wan 2.1's families, its text-to-video models and VACE's.
WAN21 = ("Wan 2.1 T2V 1.3B", "Wan 2.1 T2V 14B", "Wan 2.1 VACE 1.3B", "Wan 2.1 VACE 14B")
FAMILIES: dict[tuple[str, str], Family] = {
    ("diffusion_models", "Z-Image"): _diffusion("Z-Image", 16, "Qwen3 4B", 2560, 0.3611, 0.1159),
    ("diffusion_models", "Stable Diffusion 1.5"): _diffusion(
        "Stable Diffusion 1.5", 4, "CLIP-L", 768, 0.18215, 0.0
    ),
    ("diffusion_models", "Stable Diffusion XL"): _diffusion(
        "Stable Diffusion XL", 4, "CLIP-L and CLIP-G", 2048, 0.13025, 0.0
    ),
    # Flux.2's latents are its VAE's 2 × 2 as one (`flux2.py`), sixteen times smaller.
    ("diffusion_models", "Flux.2 Klein 9B"): Family(
        "diffusion_models", "Flux.2 Klein 9B", 128, 16, 12288, "Qwen3 8B"
    ),
    # Krea 2's are the Qwen Image VAE's, normalized as Wan 2.1's are, in 2 × 2 patches (`krea2.py`).
    ("diffusion_models", "Krea 2"): _diffusion("Krea 2", 16, "Qwen3-VL 4B", 2560, 1.0, 0.0),
    # Wan's latents are its VAE's, normalized (`wan.py`), a frame for every four; VACE's
    # (`vace.py`) are 2.1's.
    **{("diffusion_models", name): _video(name) for name in WAN21},
    # Wan 2.2 TI2V's are its VAE's 48 channels, sixteen times smaller, and it starts from a
    # picture as the first frame.
    ("diffusion_models", "Wan 2.2 TI2V 5B"): _video("Wan 2.2 TI2V 5B", 48, 16, starts=True),
    ("text_encoders", "Qwen3 4B"): Family("text_encoders", "Qwen3 4B", width=2560),
    ("text_encoders", "Qwen3 8B"): Family("text_encoders", "Qwen3 8B", width=12288),
    # Krea 2's (`krea2.py`): twelve of its layers' states for each token.
    ("text_encoders", "Qwen3-VL 4B"): Family("text_encoders", "Qwen3-VL 4B", width=2560),
    # ACE-Step 1.5's text encoder and VAE, for Generate Music (`music.py`) alone.
    ("text_encoders", "Qwen3 0.6B"): Family("text_encoders", "Qwen3 0.6B", width=1024),
    ("vae", "ACE-Step 1.5"): Family("vae", "ACE-Step 1.5", channels=64),
    # TripoSG's, for Generate Geometry (`shapes.py`) alone.
    ("vae", "TripoSG"): Family("vae", "TripoSG", channels=64),
    ("text_encoders", "CLIP-L"): Family("text_encoders", "CLIP-L", width=768),
    ("text_encoders", "CLIP-L and CLIP-G"): Family(
        "text_encoders", "CLIP-L and CLIP-G", width=2048
    ),
    ("vae", "Flux.1"): Family("vae", "Flux.1", channels=16),
    ("vae", "Stable Diffusion"): Family("vae", "Stable Diffusion", channels=4),
    ("vae", "Flux.2"): Family("vae", "Flux.2", channels=128, scale=16),
    ("text_encoders", "umT5-XXL"): Family("text_encoders", "umT5-XXL", width=4096),
    ("vae", "Wan 2.1"): Family("vae", "Wan 2.1", channels=16, time=4),
    ("vae", "Wan 2.2"): Family("vae", "Wan 2.2", channels=48, scale=16, time=4),
    # A ControlNet's family is its diffusion model's (`controlnets.py`).
    ("controlnet", "Stable Diffusion 1.5"): Family("controlnet", "Stable Diffusion 1.5", 4),
    ("controlnet", "Stable Diffusion XL"): Family("controlnet", "Stable Diffusion XL", 4),
    ("controlnet", "Z-Image"): Family("controlnet", "Z-Image", 16),
}


class Failed(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


# What `needs` calls each package it's asked for.
PACKAGES = {"cv2": "OpenCV", "spandrel": "Spandrel", "torchvision": "torchvision"}


def needs(package: str, *names: str) -> Any:
    """A package the runtime has installed since JIG 0.5 (Spandrel, OpenCV, torchvision), or
    `names` that a newer release of one has (transformers' Phonon), imported when first used, so
    an install from before still makes pictures until it's updated; one that's too old says to
    update."""
    try:
        module = importlib.import_module(package)
        for name in names:
            getattr(module, name)
    except (ImportError, AttributeError) as e:
        top = package.split(".")[0]
        raise Failed(
            409,
            f"PyTorch's install is older than this needs ({PACKAGES.get(top, top)}): update "
            "PyTorch under Runtimes, in Preferences › System",
        ) from e
    return module


def family(kind: str, name: str) -> Family:
    found = FAMILIES.get((kind, name))
    if found is None:
        what = {
            "diffusion_models": "diffusion models",
            "text_encoders": "text encoders",
            "vae": "VAEs",
            "controlnet": "ControlNets",
        }
        raise Failed(400, f"JIG doesn't run {name or 'these'} {what.get(kind, kind)} yet")
    return found


def compute_type(gpu: torch.device | None) -> torch.dtype:
    """What a part computes in: bf16 on a GPU that has it (Apple's on macOS 14, the oldest
    PyTorch's wheels run on), else fp32, which a CPU without bf16 (most) runs far faster."""
    if gpu is not None and (gpu.type == "mps" or torch.cuda.is_bf16_supported()):
        return torch.bfloat16
    return torch.float32


def build(
    kind: str,
    name: str,
    sd: dict[str, torch.Tensor],
    meta: dict[str, str],
    dtype: torch.dtype,
    fp8: bool,
) -> nn.Module:
    """Part `kind` of family `name` from its file's tensors (`sd`, emptied as it's built)."""
    family(kind, name)
    if kind == "controlnet":
        import controlnets

        return controlnets.network(sd, name, meta, dtype)
    if kind == "diffusion_models":
        if name == "Z-Image":
            return _z_image(sd, meta, dtype, fp8)
        if name == "Flux.2 Klein 9B":
            import flux2

            return flux2.transformer(sd, meta, dtype, fp8)
        if name == "Krea 2":
            import krea2

            return krea2.transformer(sd, meta, dtype, fp8)
        if name.startswith("Wan"):
            import wan

            return wan.transformer(sd, meta, dtype, fp8, name)
        return _unet(sd, name, meta, dtype, fp8)
    if kind == "text_encoders":
        if name == "Qwen3 4B":
            return _qwen3(sd, meta, dtype, configs.QWEN3_4B)
        if name == "Qwen3 0.6B":
            return _qwen3(sd, meta, dtype, configs.QWEN3_06B)
        if name == "Qwen3 8B":
            # Flux.2 reads its layers up to the 27th, so those after aren't kept.
            return _qwen3(sd, meta, dtype, {**configs.QWEN3_8B, "num_hidden_layers": 28})
        if name == "Qwen3-VL 4B":
            import krea2

            return krea2.text_encoder(sd, meta, dtype)
        if name == "umT5-XXL":
            import wan

            return wan.umt5(sd, meta, dtype)
        import clips

        if name == "CLIP-L":
            sd = _strip(sd, "cond_stage_model.transformer.", "transformer.")
            return clips.clip(sd, configs.CLIP_L, dtype)
        return clips.clips(sd, dtype)
    if name == "Flux.2":
        import flux2

        return flux2.vae(sd, dtype)
    if name == "ACE-Step 1.5":
        import music

        return music.vae(sd, dtype, _load)
    if name == "TripoSG":
        import triposg

        return triposg.vae(sd, dtype)
    if name.startswith("Wan"):
        import wan_vae

        return wan_vae.vae(sd, dtype, name)
    return _vae(sd, configs.FLUX1_VAE if name == "Flux.1" else configs.SD_VAE, dtype)


def _strip(sd: dict[str, torch.Tensor], *prefixes: str) -> dict[str, torch.Tensor]:
    for prefix in prefixes:
        if any(k.startswith(prefix) for k in sd):
            return {k.removeprefix(prefix): v for k, v in sd.items()}
    return sd


def _load(
    model: nn.Module,
    sd: dict[str, torch.Tensor],
    meta: dict[str, str],
    dtype: torch.dtype,
    fp8: bool = False,
) -> nn.Module:
    """`sd` loaded into `model` (made on the meta device), its linear layers as stored."""
    quant.swap(model, sd, meta, dtype, fp8)
    sd = {k: v.to(dtype) if v.is_floating_point() else v for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    # The layers kept as stored have their weights already.
    have = model.state_dict(keep_vars=True)
    missing = [k for k in missing if have[k].is_meta]
    if missing:
        raise Failed(
            400, f"its file is missing {len(missing)} of the model's weights, such as {missing[0]}"
        )
    if unexpected:
        raise Failed(
            400, f"its file has {len(unexpected)} weights the model hasn't, such as {unexpected[0]}"
        )
    return model.eval().requires_grad_(False)


def _z_image(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype, fp8: bool
) -> nn.Module:
    from diffusers.loaders.single_file_utils import (
        convert_z_image_transformer_checkpoint_to_diffusers,
    )
    from diffusers.models.transformers.transformer_z_image import ZImageTransformer2DModel

    sd = _strip(sd, "model.diffusion_model.", "diffusion_model.")
    if '"convrot": true' in meta.get("_quantization_metadata", ""):
        raise quant.Unsupported(quant.CONVROT)
    for key in [k for k in sd if k.endswith(".attention.qkv.weight")]:
        prefix = key.removesuffix(".qkv.weight")
        split_fused(sd, f"{prefix}.qkv", tuple(f"{prefix}.to_{x}" for x in "qkv"))
    sd = convert_z_image_transformer_checkpoint_to_diffusers(sd)
    with torch.device("meta"):
        model = ZImageTransformer2DModel(**configs.Z_IMAGE)
    return _load(model, sd, {}, dtype, fp8)


def split_fused(sd: dict[str, torch.Tensor], fused: str, names: tuple[str, ...]) -> None:
    """A fused attention's layer `fused` as diffusers has it, three layers `names`: a quantized
    one's scales with them, a row's with its row and the tensor's with each."""
    for suffix in (
        ".weight",
        ".weight_scale",
        ".scale_weight",
        ".weight_scale_2",
        ".input_scale",
        ".comfy_quant",
        ".bias",
    ):
        t = sd.pop(fused + suffix, None)
        if t is None:
            continue
        split = (
            t.chunk(3, dim=0)
            if t.ndim and t.shape[0] % 3 == 0 and suffix not in (".comfy_quant", ".input_scale")
            else (t,) * 3
        )
        for name, part in zip(names, split, strict=True):
            sd[name + suffix] = part


def _qwen3(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype, settings: dict[str, Any]
) -> nn.Module:
    """Qwen3 as `settings` configure it, its layers past their number left out."""
    from transformers import Qwen3Config, Qwen3Model
    from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding

    sd = _strip(sd, "model.", "text_model.")
    sd.pop("lm_head.weight", None)
    if "embed_tokens.weight" in sd:  # Qwen3 Embedding's is cut to the tokens it has
        settings = {**settings, "vocab_size": sd["embed_tokens.weight"].shape[0]}
    layers = settings["num_hidden_layers"]
    for key in [k for k in sd if k.startswith("layers.")]:
        if int(key.split(".")[1]) >= layers:
            del sd[key]
    config = Qwen3Config(**settings)
    with torch.device("meta"):
        model = Qwen3Model(config)
    _load(model, sd, meta, dtype)
    # Its rotary embedding's frequencies are made, not loaded.
    model.rotary_emb = Qwen3RotaryEmbedding(config)
    return model


def _unet(
    sd: dict[str, torch.Tensor], name: str, meta: dict[str, str], dtype: torch.dtype, fp8: bool
) -> nn.Module:
    """Stable Diffusion's U-Net, from its original names (a checkpoint's) or diffusers'. From
    the original, each layer's original name is kept by its own (`original_names`), for the
    LoRAs that use them (kohya's for Stable Diffusion XL)."""
    from diffusers import UNet2DConditionModel
    from diffusers.loaders.single_file_utils import convert_ldm_unet_checkpoint

    config = configs.SD15_UNET if name == "Stable Diffusion 1.5" else configs.SDXL_UNET
    sd = _strip(sd, "model.diffusion_model.", "diffusion_model.", "unet.")
    first = sd.get("input_blocks.0.0.weight", sd.get("conv_in.weight"))
    if first is not None and first.shape[1] != config["in_channels"]:
        raise Failed(400, "it's an inpainting model, which JIG doesn't run yet")
    names: dict[str, str] = {}
    if "input_blocks.0.0.weight" in sd:
        # diffusers' conversion only renames, so it's given each tensor's index.
        original = list(sd)
        renamed = convert_ldm_unet_checkpoint(
            {"model.diffusion_model." + k: torch.tensor(i) for i, k in enumerate(original)}, config
        )
        sd = {new: sd[original[int(i)]] for new, i in renamed.items()}
        names = {
            original[int(i)].rpartition(".")[0]: new.rpartition(".")[0]
            for new, i in renamed.items()
        }
    with torch.device("meta"):
        model = UNet2DConditionModel(**config)
    model = _load(model, sd, meta, dtype, fp8)
    model.original_names = names
    return model


def _vae(sd: dict[str, torch.Tensor], config: dict[str, Any], dtype: torch.dtype) -> nn.Module:
    from diffusers import AutoencoderKL
    from diffusers.loaders.single_file_utils import convert_ldm_vae_checkpoint

    sd = _strip(sd, "vae.", "first_stage_model.")
    if not any(k.startswith("encoder.down_blocks.") for k in sd):
        sd = convert_ldm_vae_checkpoint(sd, config)
    with torch.device("meta"):
        model = AutoencoderKL(**config)
    return _load(model, sd, {}, dtype)


_tokenizers: dict[str, Any] = {}


def tokenizer(name: str = "qwen3") -> Any:
    """A tokenizer shipped beside this file: Qwen3's (Qwen/Qwen3-4B's, Apache 2.0), `clip`,
    CLIP's (openai/clip-vit-large-patch14's at 32bd6428, MIT), which CLIP-G shares, or
    `whisper`, Whisper's (openai/whisper-large-v3-turbo's at 41f01f3f, MIT), `phonon`, Phonon's
    (gradium/phonon-31m-en's at 8f7a37c9, Apache 2.0), or `umt5`, umT5's (google/umt5-xxl's at
    66cb9e7e, Apache 2.0)."""
    if name not in _tokenizers:
        from tokenizers import Tokenizer

        _tokenizers[name] = Tokenizer.from_str(
            lzma.decompress((TOKENIZERS / f"{name}-tokenizer.json.xz").read_bytes()).decode()
        )
    return _tokenizers[name]
