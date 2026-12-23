"""LoRAs (docs/ai/models/generating-images.md#loras): each layer a LoRA changes gets the LoRA's two
small matrices beside it while Sample runs, its output plus `strength * up(down(x))`, and they're
taken off after, so the model's weights stay as stored (fp8, NVFP4) and changing a LoRA never
reloads the model. A convolution's (Stable Diffusion's) are convolutions too, `down` its kernel's
size.

A LoRA file names its layers as its trainer did: diffusers' names (`layers.0.attention.to_q`), the
original model's (`attention.qkv`, split into its three; Stable Diffusion's `input_blocks` and
Flux.2's `double_blocks` and Krea 2's `blocks`, as their networks keep them), or kohya's with
underscores (`lora_unet_layers_0_attention_to_q`), its matrices as `lora_A` and `lora_B`,
`lora_down` and `lora_up`, or `lora.down` and `lora.up`, scaled by `alpha / rank` when it has an
alpha. A layer's bias may be changed too (`diff_b`, as Krea 2's Turbo LoRA has), added to its
output times the strength. Its text encoder's layers aren't applied (Z-Image's LoRAs have none);
anything else it has that the model hasn't is refused, as are LoHa, LoKr and DoRA, which change a
layer otherwise."""

from __future__ import annotations

import contextlib
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import torch
from networks import Failed
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

PREFIXES = (
    "model.diffusion_model.",
    "diffusion_model.",
    "transformer.",
    "unet.",
    "base_model.model.",
)
KOHYA = "lora_unet_"
# A text encoder's layers, which aren't applied.
TEXT_ENCODER = re.compile(r"^(lora_te\d?_|text_encoders?\.|te\d?\.)")
SUFFIX = re.compile(
    r"\.(?:(lora_A|lora_down|lora\.down)|(lora_B|lora_up|lora\.up))(?:\.default)?\.weight$"
)
OTHER = re.compile(r"\.(hada_|lokr_|dora_scale|diff\b|lora_mid)")
BIAS = ".diff_b"
# The original Z-Image's names that diffusers' differ from, and its fused attention.
RENAMES = (
    (".attention.out", ".attention.to_out.0"),
    ("final_layer.", "all_final_layer.2-1."),
    ("x_embedder.", "all_x_embedder.2-1."),
)
FUSED = {".attention.qkv": (".attention.to_q", ".attention.to_k", ".attention.to_v")}


@dataclass
class Pair:
    """A layer's two matrices: its input made `rank` wide by `down`, then the layer's width by
    `up`, times `scale`; or, `down` and `up` None, its bias changed by `bias` times `scale`."""

    down: torch.Tensor | None
    up: torch.Tensor | None
    scale: float
    bias: torch.Tensor | None = None

    def to(self, device: torch.device, strength: float) -> Pair:
        def moved(t: torch.Tensor | None) -> torch.Tensor | None:
            return None if t is None else t.to(device)

        return Pair(moved(self.down), moved(self.up), self.scale * strength, moved(self.bias))


# The LoRAs read, by path, with the file's time and size: kept while Sample uses them.
_read: dict[str, tuple[tuple[int, int], dict[str, list[Pair]]]] = {}


def read(path: str, dtype: torch.dtype) -> dict[str, list[Pair]]:
    """A LoRA's layers by the name its file gives them, once its prefix is taken off, with what
    changes each: its two matrices, its bias, or both."""
    st = os.stat(path)
    stamp = (st.st_mtime_ns, st.st_size)
    if (had := _read.get(path)) and had[0] == stamp:
        return had[1]
    sd = load_file(path, device="cpu")
    if odd := next((k for k in sd if OTHER.search(k)), None):
        raise Failed(400, f"it isn't a plain LoRA ({odd}): JIG applies LoRAs, not LoHa or LoKr")
    halves: dict[str, dict[str, torch.Tensor]] = {}
    alphas: dict[str, float] = {}
    biases: dict[str, torch.Tensor] = {}
    for key, t in sd.items():
        if TEXT_ENCODER.match(key):
            continue
        if key.endswith(BIAS):
            biases[_name(key.removesuffix(BIAS))] = t.to(dtype)
        elif key.endswith(".alpha"):
            alphas[_name(key.removesuffix(".alpha"))] = float(t)
        elif m := SUFFIX.search(key):
            half = "down" if m.group(1) else "up"
            halves.setdefault(_name(key[: m.start()]), {})[half] = t.to(dtype)
        else:
            raise Failed(400, f"it has a tensor JIG can't apply, {key}")
    pairs: dict[str, list[Pair]] = {}
    for name, h in halves.items():
        if "down" not in h or "up" not in h:
            raise Failed(400, f"its layer {name} has one of its two matrices")
        rank = h["down"].shape[0]
        alpha = alphas.get(name)
        pairs[name] = [Pair(h["down"], h["up"], alpha / rank if alpha else 1.0)]
    for name, bias in biases.items():
        pairs.setdefault(name, []).append(Pair(None, None, 1.0, bias))
    if not pairs:
        raise Failed(400, "it changes none of the diffusion model's layers")
    _read[path] = (stamp, pairs)
    return pairs


def _name(key: str) -> str:
    for prefix in PREFIXES:
        if key.startswith(prefix):
            return key.removeprefix(prefix)
    return key


def targets(model: nn.Module, pairs: dict[str, list[Pair]]) -> dict[str, list[Pair]]:
    """Each of `model`'s linear and convolutional layers that `pairs` change, with what changes
    it: a fused layer's split, its `up` cut in three, and a pair made the layer's kind (a 1 × 1
    convolution's as a linear layer's, or the other way)."""
    layers = {n: m for n, m in model.named_modules() if _layer(m)}
    original: dict[str, str] = getattr(model, "original_names", {})
    fused_names: dict[str, tuple[str, ...]] = getattr(model, "fused_names", {})
    kohya = {n.replace(".", "_"): n for n in layers}
    kohya |= {old.replace(".", "_"): new for old, new in original.items() if new in layers}
    kohya |= {old.replace(".", "_"): old for old in fused_names}
    for old, new in RENAMES:
        for n in [n for n in layers if new in n]:
            kohya[n.replace(new, old).replace(".", "_")] = n
    for fused in FUSED:
        for n in [n for n in layers if n.endswith(FUSED[fused][0])]:
            whole = n.removesuffix(FUSED[fused][0]) + fused
            kohya[whole.replace(".", "_")] = whole
    found: dict[str, list[Pair]] = {}
    for name, ps in pairs.items():
        layer = kohya.get(name.removeprefix(KOHYA), name) if name.startswith(KOHYA) else name
        layer = original.get(layer, layer)
        if parts := fused_names.get(layer):
            for part, split in zip(parts, _split(ps, len(parts)), strict=True):
                found.setdefault(part, []).extend(split)
            continue
        for old, new in RENAMES:
            if layer not in layers:
                layer = layer.replace(old, new)
        fused = next((f for f in FUSED if layer.endswith(f)), None)
        if fused:
            base = layer.removesuffix(fused)
            for part, split in zip(FUSED[fused], _split(ps, 3), strict=True):
                found.setdefault(base + part, []).extend(split)
            continue
        found.setdefault(layer, []).extend(ps)
    for layer, ps in found.items():
        if layer not in layers:
            raise Failed(400, f"it changes {layer}, which the diffusion model hasn't")
        module = layers[layer]
        wide_in, wide_out = _shape(module)
        ps[:] = [_as(module, p) for p in ps]
        for p in ps:
            if (p.bias is not None and p.bias.shape != (wide_out,)) or (
                p.down is not None
                and p.up is not None
                and (p.down.shape[1] != wide_in or p.up.shape[0] != wide_out)
            ):
                raise Failed(
                    400, f"its {layer} is for a layer of another size: is it for another model?"
                )
    return found


def _split(ps: list[Pair], n: int) -> list[list[Pair]]:
    """What changes a fused layer, for each of the `n` it's split into: its `up` and bias cut."""
    out: list[list[Pair]] = [[] for _ in range(n)]
    for p in ps:
        ups = p.up.chunk(n, dim=0) if p.up is not None else [None] * n
        biases = p.bias.chunk(n, dim=0) if p.bias is not None else [None] * n
        for part, up, bias in zip(out, ups, biases, strict=True):
            part.append(Pair(p.down, up, p.scale, bias))
    return out


def _layer(m: nn.Module) -> bool:
    return isinstance(m, nn.Linear | nn.Conv2d) or type(m).__name__ == "Linear"


def _as(module: nn.Module, p: Pair) -> Pair:
    """`p` made `module`'s kind: a convolution's with four dimensions, a linear layer's two."""
    conv = isinstance(module, nn.Conv2d)
    if p.down is None or p.up is None:
        return p
    if conv and p.down.ndim == 2:
        return Pair(p.down[:, :, None, None], p.up[:, :, None, None], p.scale, p.bias)
    if not conv and p.down.ndim == 4:
        if p.down.shape[2:] != (1, 1):
            raise Failed(400, "it has a convolution where the diffusion model has a linear layer")
        return Pair(p.down.flatten(1), p.up.flatten(1), p.scale, p.bias)
    return p


def _shape(m: Any) -> tuple[int, int]:
    """A layer's input and output widths, an NVFP4 one's weight holding two to a byte."""
    if isinstance(m, nn.Conv2d):
        return m.in_channels, m.out_channels
    w = m.weight
    if getattr(m, "fmt", "") == "nvfp4":
        return w.shape[1] * 2, w.shape[0]
    return w.shape[1], w.shape[0]


@contextlib.contextmanager
def applied(model: nn.Module, loras: list[dict[str, Any]], dtype: torch.dtype) -> Iterator[None]:
    """`model` with each of `loras` (`{path, strength}`) beside its layers until the block's
    left. The LoRAs read are kept for the next call, and the rest let go."""
    used = {str(lora["path"]) for lora in loras}
    for path in [p for p in _read if p not in used]:
        del _read[path]
    by_layer: dict[str, list[Pair]] = {}
    device = next(model.parameters()).device
    for lora in loras:
        path, strength = str(lora["path"]), float(lora.get("strength", 1.0))
        name = os.path.basename(path)
        try:
            found = targets(model, read(path, dtype))
        except OSError as e:
            raise Failed(400, f"Couldn't read {name}: {e.strerror or e}") from e
        except Failed as e:
            raise Failed(e.status, f"Couldn't apply {name}: {e}") from e
        for layer, ps in found.items():
            by_layer.setdefault(layer, []).extend(p.to(device, strength) for p in ps)
    modules = dict(model.named_modules())
    hooks = [
        modules[layer].register_forward_hook(_beside(modules[layer], ps))
        for layer, ps in by_layer.items()
    ]
    try:
        yield
    finally:
        for h in hooks:
            h.remove()


def _beside(layer: nn.Module, pairs: list[Pair]) -> Any:
    conv = isinstance(layer, nn.Conv2d)

    def through(x: torch.Tensor, down: torch.Tensor, up: torch.Tensor) -> torch.Tensor:
        if conv:
            made = F.conv2d(x, down, None, layer.stride, layer.padding, layer.dilation)
            return F.conv2d(made, up)
        return F.linear(F.linear(x, down), up)

    def hook(module: nn.Module, args: tuple[torch.Tensor, ...], out: torch.Tensor) -> torch.Tensor:
        x = args[0]
        for p in pairs:
            if p.down is not None and p.up is not None:
                out = out + (through(x.to(p.down.dtype), p.down, p.up) * p.scale).to(out.dtype)
            if p.bias is not None:
                bias = p.bias[:, None, None] if conv else p.bias
                out = out + (bias * p.scale).to(out.dtype)
        return out

    return hook
