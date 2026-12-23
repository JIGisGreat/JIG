"""Weights as stored (docs/ai/models/image-runtime.md): each linear layer keeps its weight in
the file's format and makes it the compute type for each call, so a file of fp8, int8 or NVFP4
weights takes the memory it takes on disk. A file's formats:

- **Plain** bf16, fp16 or fp32 weights, and fp8 (E4M3 or E5M2) with no scale. One wider than
  the compute type (fp64, or fp32 on a GPU that computes in bf16) is made it as it loads.
- **Scaled fp8**: fp8 weights with a scale beside them (`scale_weight` or `weight_scale`).
- **MXFP8**: fp8 weights with a power of two for each 32 (`weight_scale`, its exponent a byte
  less 127), laid out in tiles as NVFP4's scales are.
- **int8** with a scale for each row or the whole tensor (`weight_scale`), and "convrot" int8,
  its weight rotated in groups of its inputs (`convrot_groupsize`, 64 or 256) by a Hadamard
  matrix, H4 ⊗ H4 ⊗ H4 / 8 for 64, so its input is rotated so too as it's given.
- **NVFP4**: two 4-bit weights to a byte, the first in its high bits, an fp8 scale for each 16,
  laid out in tiles of 128 rows by 4 as cuBLAS takes them, and one for the tensor
  (`weight_scale` and `weight_scale_2`).

A layer's format is named in a `comfy_quant` tensor beside it, its bytes JSON, or in the file's
metadata (`_quantization_metadata`), or is its weight's type. An embedding stored so (Qwen3-VL's
int8) is looked up, not multiplied, so it's made the compute type as it loads (`unquantize`).

A bf16 file can be loaded as fp8 (`to_fp8`), halving its memory, each weight with its scale. A GPU
without fp8 (Apple's) takes fp8 weights widened to the compute type (`widen`)."""

from __future__ import annotations

import json
from typing import Any

import torch
from torch import nn
from torch.nn import functional as F

FP8 = (torch.float8_e4m3fn, torch.float8_e5m2)
# What an E2M1 4-bit weight is, by its bits: the sign the highest.
E2M1 = torch.tensor(
    [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0]
)
E4M3_MAX = 448.0
# The 4 × 4 Hadamard matrix convrot's rotations are made of, one of its powers for each group.
H4 = torch.tensor([[1, 1, 1, -1], [1, 1, -1, 1], [1, -1, 1, 1], [-1, 1, 1, 1]], dtype=torch.float32)


CONVROT = (
    "its layers are stored as int8 with their inputs rotated, which JIG can't compute in a "
    "diffusion model yet: use a bf16 or fp8 file of the same model"
)


class Unsupported(ValueError):
    pass


class Linear(nn.Module):
    """A linear layer whose weight is kept as stored and made `dtype` when it's used."""

    def __init__(
        self,
        fmt: str,
        weight: torch.Tensor,
        bias: torch.Tensor | None,
        scales: dict[str, torch.Tensor],
    ):
        super().__init__()
        self.fmt = fmt
        self.register_buffer("weight", weight)
        self.register_buffer("bias", bias)
        for name, t in scales.items():
            self.register_buffer(name, t)
        # Convrot's rotation of its input, when it has one.
        self.register_buffer("rotation", None)
        self.dtype = torch.float32

    def stored(self) -> torch.Tensor:
        """The weight in the compute type."""
        w: torch.Tensor = self.weight
        if self.fmt == "nvfp4":
            return nvfp4(w, self.weight_scale, self.weight_scale_2, self.dtype)
        if self.fmt == "mxfp8":
            power = torch.exp2(self.weight_scale.float() - 127).to(self.dtype)
            return (w.to(self.dtype).reshape(*power.shape, 32) * power[..., None]).reshape(w.shape)
        w = w.to(self.dtype)
        if self.fmt in ("scaled", "int8"):
            w = w * self.weight_scale.to(self.dtype)
        return w

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        bias = self.bias.to(self.dtype) if self.bias is not None else None
        x = x.to(self.dtype)
        turn: torch.Tensor | None = self.rotation
        if turn is not None:
            size = turn.shape[0]
            x = (x.reshape(*x.shape[:-1], -1, size) @ turn.to(self.dtype)).reshape(x.shape)
        return F.linear(x, self.stored(), bias)


def rotation(size: int) -> torch.Tensor:
    """Convrot's rotation of `size` inputs (a power of 4), H4's Kronecker power, orthonormal."""
    r = torch.ones(1, 1)
    while r.shape[0] < size:
        r = torch.kron(r, H4)
    if r.shape[0] != size:
        raise Unsupported(f"its layers are rotated in groups of {size}, which JIG can't compute")
    return r / size**0.5


def nvfp4(
    packed: torch.Tensor, block: torch.Tensor, whole: torch.Tensor, dtype: torch.dtype
) -> torch.Tensor:
    """NVFP4's weights unpacked, the first of each byte's two in its high bits; `block` its
    scales as `untile` leaves them."""
    rows = packed.shape[0]
    table = E2M1.to(packed.device, dtype)
    values = torch.stack((table[(packed >> 4).long()], table[(packed & 0x0F).long()]), dim=-1)
    values = values.reshape(rows, -1, 16)
    scale = block.to(dtype).reshape(rows, -1, 1) * whole.to(dtype)
    return (values * scale).reshape(rows, -1)


def untile(scales: torch.Tensor, rows: int, cols: int) -> torch.Tensor:
    """NVFP4's block scales, kept in cuBLAS's tiles of 128 rows by 4 (each tile's rows in four
    groups of 32, interleaved), as a row's scales in order: `rows` by `cols`."""
    tiles_down, tiles_across = -(-rows // 128), -(-cols // 4)
    x = scales.reshape(tiles_down, tiles_across, 32, 4, 4).permute(0, 3, 2, 1, 4)
    return x.reshape(tiles_down * 128, tiles_across * 4)[:rows, :cols].contiguous()


def formats(sd: dict[str, torch.Tensor], meta: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Each quantized layer's format, by its name: from a `comfy_quant` tensor, or the metadata."""
    found: dict[str, dict[str, Any]] = {}
    with_meta = json.loads(meta.get("_quantization_metadata") or "{}").get("layers") or {}
    for layer, info in with_meta.items():
        found[layer] = info
    for key in [k for k in sd if k.endswith(".comfy_quant")]:
        found[key.removesuffix(".comfy_quant")] = json.loads(bytes(sd.pop(key).tolist()))
    return found


def layer(prefix: str, sd: dict[str, torch.Tensor], fmt: dict[str, Any] | None) -> Linear | None:
    """The layer `prefix` names, its tensors taken out of `sd`, when it's stored other than
    plainly as floats the compute type can take as they are; None when it's plain bf16, fp16 or
    fp32, which loads as any weight does."""
    weight = sd.get(prefix + ".weight")
    if weight is None or weight.ndim != 2:
        return None
    name = (fmt or {}).get("format", "")
    scale = sd.pop(prefix + ".weight_scale", None)
    if scale is None:
        scale = sd.pop(prefix + ".scale_weight", None)
    scales: dict[str, torch.Tensor] = {}
    if name == "nvfp4":
        kind = "nvfp4"
        if scale is None:
            raise Unsupported(f"{prefix} is NVFP4 with no scales")
        blocks = untile(scale.flatten(), weight.shape[0], weight.shape[1] * 2 // 16)
        scales = {"weight_scale": blocks, "weight_scale_2": sd.pop(prefix + ".weight_scale_2")}
    elif name == "mxfp8":
        kind = "mxfp8"
        if scale is None or weight.shape[1] % 32:
            raise Unsupported(f"{prefix} is MXFP8 with no scales, or not for each 32")
        scales = {"weight_scale": untile(scale.flatten(), weight.shape[0], weight.shape[1] // 32)}
    elif weight.dtype in FP8 or name.startswith("float8"):
        kind = "scaled" if scale is not None else "fp8"
        if scale is not None:
            scales = {"weight_scale": scale.float()}
    elif weight.dtype == torch.int8:
        if scale is None:
            raise Unsupported(f"{prefix} is int8 with no scale")
        kind, scales = "int8", {"weight_scale": scale.float()}
    else:
        return None
    turned = None
    if fmt and fmt.get("convrot"):
        turned = rotation(int(fmt.get("convrot_groupsize") or 64))
        if weight.shape[1] % turned.shape[0]:
            raise Unsupported(f"{prefix}'s inputs aren't a whole number of its rotation's groups")
    sd.pop(prefix + ".input_scale", None)
    sd.pop(prefix + ".weight")
    made = Linear(kind, weight, sd.pop(prefix + ".bias", None), scales)
    if turned is not None:
        made.register_buffer("rotation", turned)
    return made


def unquantize(sd: dict[str, torch.Tensor], prefix: str, fmt: Any, dtype: torch.dtype) -> None:
    """Embedding `prefix`'s weight in `sd` made `dtype` when it's stored quantized, its scales
    taken out, and a convrot one's rows turned back (the rotation is its own inverse)."""
    made = layer(prefix, sd, fmt)
    if made is None:
        return
    made.dtype = dtype
    w = made.stored()
    turn: torch.Tensor | None = made.rotation
    if turn is not None:
        size = turn.shape[0]
        w = (w.reshape(w.shape[0], -1, size) @ turn.to(dtype)).reshape(w.shape)
    sd[prefix + ".weight"] = w


def to_fp8(sd: dict[str, torch.Tensor], prefix: str) -> Linear | None:
    """Layer `prefix`'s bf16, fp16 or fp32 weight stored as fp8 with a scale for the tensor, for
    Weight Type's fp8."""
    weight = sd.get(prefix + ".weight")
    if weight is None or weight.ndim != 2 or not weight.is_floating_point() or weight.dtype in FP8:
        return None
    w = weight.float()
    scale = (w.abs().amax() / E4M3_MAX).clamp(min=1e-12)
    stored = (w / scale).to(torch.float8_e4m3fn)
    sd.pop(prefix + ".weight")
    return Linear(
        "scaled", stored, sd.pop(prefix + ".bias", None), {"weight_scale": scale.reshape(1)}
    )


def swap(
    model: nn.Module,
    sd: dict[str, torch.Tensor],
    meta: dict[str, str],
    dtype: torch.dtype,
    fp8: bool = False,
) -> None:
    """Put a `Linear` in place of each of `model`'s linear layers whose weight `sd` stores
    quantized (or, with `fp8`, every one), taking its tensors out of `sd`; and plain ones
    narrower than `dtype` keep their type, made `dtype` as they're used. `model`'s names are
    `sd`'s."""
    fmts = formats(sd, meta)
    meta_prefix = _meta_prefix(fmts, sd)
    for name, module in list(model.named_modules()):
        if isinstance(module, nn.Embedding):
            unquantize(sd, name, fmts.get(meta_prefix + name), dtype)
        if not isinstance(module, nn.Linear):
            continue
        made = layer(name, sd, fmts.get(meta_prefix + name))
        if made is None and fp8:
            made = to_fp8(sd, name)
        if (
            made is None
            and (weight := sd.get(name + ".weight")) is not None
            and weight.is_floating_point()
            and torch.finfo(weight.dtype).bits < torch.finfo(dtype).bits
        ):
            made = Linear("plain", sd.pop(name + ".weight"), sd.pop(name + ".bias", None), {})
        if made is None:
            continue
        made.dtype = dtype
        parent, _, leaf = name.rpartition(".")
        setattr(model.get_submodule(parent) if parent else model, leaf, made)


def widen(model: nn.Module) -> None:
    """Each of `model`'s fp8 layers (MXFP8's too) made its compute type, and NVFP4's fp8 scales
    fp32, for a GPU that has no fp8 (Apple's): it takes twice the memory an fp8 file does."""
    for module in model.modules():
        if not isinstance(module, Linear):
            continue
        if module.fmt in ("fp8", "scaled", "mxfp8"):
            module.weight = module.stored()
            module.weight_scale = None
            module.fmt = "plain"
        elif module.fmt == "nvfp4":
            module.weight_scale = module.weight_scale.float()
            module.weight_scale_2 = module.weight_scale_2.float()


def _meta_prefix(fmts: dict[str, Any], sd: dict[str, torch.Tensor]) -> str:
    """What the metadata's names start with that the model's don't (`model.diffusion_model.`),
    the file's prefix having been taken off its tensors."""
    for layer_name in fmts:
        for key in sd:
            if key.endswith(".weight") and layer_name.endswith(key.removesuffix(".weight")):
                return layer_name[: len(layer_name) - len(key.removesuffix(".weight"))]
    return ""
