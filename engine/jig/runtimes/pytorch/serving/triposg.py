# Written after TripoSG's modelling code (github.com/VAST-AI-Research/TripoSG): Copyright (c) 2025
# VAST-AI-Research and contributors. MIT License; its notice in full is in `triposg.LICENSE`, beside
# this file.
#
# JIG's changes: its transformer and its VAE's decoder written again as JIG's own network, for
# inference alone, without diffusers' classes, its attention processors or the VAE's encoder.
#
# TripoSG's transformer file, whose block its VAE uses too, says it's based on Tencent's HunyuanDiT,
# under the Tencent Hunyuan Community License; its block is diffusers' HunyuanDiTBlock (Apache-2.0)
# changed. Nothing here is HunyuanDiT's: what's here follows TripoSG's own layout (the time a token
# before the latent's, its skips, the norms' order, RMS norms of queries and keys, its heads split
# a head's three at a time), and has none of HunyuanDiT's modulation, rotary positions, text
# encoders or final layer (H141).

"""Generate Geometry's networks (docs/ai/models/sound-and-3d.md#generating-geometry): TripoSG's
diffusion transformer and its VAE's decoder, JIG's own, written after the modelling code its
repository ships (VAST-AI-Research/TripoSG, MIT), read but never run, so no code of a repository's
runs. Its files are the repository's `transformer/` and `vae/`
`diffusion_pytorch_model.safetensors`; of the VAE's, the decoder is read, and its encoder, which
makes a latent of a shape's points, isn't.

The transformer takes the latent's 2,048 tokens after the time's, through 21 layers, each
attending to itself and then to the picture's DINOv2 tokens, the last ten given the first ten's
outputs back in turn (a U-Net's skips). The VAE's decoder takes the latent through 16 layers, and
then a point attends to them, giving how far inside the shape it is (above 0 inside; TripoSG's
pipeline takes its negative, as an SDF's sign is). Their attention splits its heads as TripoSG's
does: the queries, keys and values side by side, a head's share of all three taken together, so a
head's keys are where its queries' neighbours would be."""

from __future__ import annotations

import math
from typing import Any

import torch
import torch.nn.functional as F
from networks import Failed
from safetensors import safe_open
from torch import nn

# TripoSG's sizes (its transformer/config.json and vae/config.json).
WIDTH, HEADS, LAYERS, CHANNELS, PICTURE = 2048, 16, 21, 64, 1024
TOKENS = 2048
VAE_WIDTH, VAE_HEADS, VAE_LAYERS, FREQUENCIES = 1024, 8, 16, 8
READ = ("decoder.", "post_quant.")


class Norm(nn.LayerNorm):
    """A layer norm in fp32, as TripoSG's blocks norm."""

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        w = None if self.weight is None else self.weight.float()
        b = None if self.bias is None else self.bias.float()
        return F.layer_norm(x.float(), self.normalized_shape, w, b, self.eps).to(x.dtype)


class RMSNorm(nn.Module):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = x.float()
        h = h * torch.rsqrt(h.pow(2).mean(-1, keepdim=True) + 1e-6)
        return h.to(self.weight.dtype) * self.weight


class Attention(nn.Module):
    """Attention to itself, or to `other`'s tokens (that wide), with RMS norms of each head's
    queries and keys (the transformer's) or a layer norm of the other's tokens (the VAE's)."""

    def __init__(self, width: int, heads: int, other: int = 0, qk_norm: bool = False) -> None:
        super().__init__()
        self.heads, self.head, self.cross = heads, width // heads, bool(other)
        self.to_q = nn.Linear(width, width, bias=False)
        self.to_k = nn.Linear(other or width, width, bias=False)
        self.to_v = nn.Linear(other or width, width, bias=False)
        self.to_out = nn.ModuleList([nn.Linear(width, width)])
        if qk_norm:
            self.norm_q, self.norm_k = RMSNorm(self.head), RMSNorm(self.head)
        self.norm_cross = nn.LayerNorm(other) if other and not qk_norm else None

    def _norm(self, x: torch.Tensor, name: str) -> torch.Tensor:
        return getattr(self, name)(x) if hasattr(self, name) else x

    def keys(self, other: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """What attends to `other`'s tokens: its keys and values, a head at a time."""
        if self.norm_cross is not None:
            other = self.norm_cross(other)
        b, n, _ = other.shape
        kv = torch.cat([self.to_k(other), self.to_v(other)], -1).view(b, n, self.heads, -1)
        k, v = kv.split(self.head, -1)
        return self._norm(k.transpose(1, 2), "norm_k"), v.transpose(1, 2)

    def forward(
        self,
        x: torch.Tensor,
        other: torch.Tensor | None = None,
        cached: tuple[torch.Tensor, torch.Tensor] | None = None,
    ) -> torch.Tensor:
        b, n, _ = x.shape
        q = self.to_q(x)
        if self.cross:
            k, v = cached if cached is not None else self.keys(other)
            q = q.view(b, n, self.heads, self.head).transpose(1, 2)
        else:
            qkv = torch.cat([q, self.to_k(x), self.to_v(x)], -1).view(b, n, self.heads, -1)
            q, k, v = (t.transpose(1, 2) for t in qkv.split(self.head, -1))
            k = self._norm(k, "norm_k")
        q = self._norm(q, "norm_q")
        out = F.scaled_dot_product_attention(q, k, v)
        return self.to_out[0](out.transpose(1, 2).reshape(b, n, -1))


class GELU(nn.Module):
    def __init__(self, width: int, inner: int) -> None:
        super().__init__()
        self.proj = nn.Linear(width, inner)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.gelu(self.proj(x))


class FeedForward(nn.Module):
    def __init__(self, width: int) -> None:
        super().__init__()
        self.net = nn.ModuleList(
            [GELU(width, 4 * width), nn.Identity(), nn.Linear(4 * width, width)]
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net[2](self.net[0](x))


class Block(nn.Module):
    """A layer: attention to itself (`own`), to another's tokens (`other` wide), then a
    feed-forward, each beside its input; one given a skip joins it to its input first."""

    def __init__(
        self, width: int, heads: int, own: bool, other: int, qk_norm: bool, skip: bool = False
    ) -> None:
        super().__init__()
        if own:
            self.norm1 = Norm(width)
            self.attn1 = Attention(width, heads, qk_norm=qk_norm)
        if other:
            self.norm2 = Norm(width)
            self.attn2 = Attention(width, heads, other, qk_norm)
        self.norm3 = Norm(width)
        self.ff = FeedForward(width)
        if skip:
            self.skip_norm = Norm(width)
            self.skip_linear = nn.Linear(2 * width, width)

    def forward(
        self,
        x: torch.Tensor,
        other: torch.Tensor | None = None,
        skip: torch.Tensor | None = None,
        cached: tuple[torch.Tensor, torch.Tensor] | None = None,
    ) -> torch.Tensor:
        if skip is not None:
            x = self.skip_norm(self.skip_linear(torch.cat([skip, x], -1)))
        if hasattr(self, "attn1"):
            x = x + self.attn1(self.norm1(x))
        if hasattr(self, "attn2"):
            x = x + self.attn2(self.norm2(x), other, cached)
        return x + self.ff(self.norm3(x))


class TimeEmbedding(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.linear_1 = nn.Linear(WIDTH, 4 * WIDTH)
        self.linear_2 = nn.Linear(4 * WIDTH, WIDTH)

    def forward(self, t: torch.Tensor, dtype: torch.dtype) -> torch.Tensor:
        """The time (0 to 1,000) as sines then cosines of falling frequencies, made wide."""
        half = WIDTH // 2
        freqs = torch.exp(-math.log(10000) * torch.arange(half, device=t.device) / half)
        angles = t.float()[:, None] * freqs[None]
        h = torch.cat([angles.sin(), angles.cos()], -1).to(dtype)
        return self.linear_2(F.gelu(self.linear_1(h)))


class Transformer(nn.Module):
    """TripoSG's diffusion transformer: the velocity toward the shape, of a latent at a time
    (noise at 1,000) seeing a picture's tokens."""

    def __init__(self) -> None:
        super().__init__()
        self.time_proj = TimeEmbedding()
        self.proj_in = nn.Linear(CHANNELS, WIDTH)
        self.blocks = nn.ModuleList(
            Block(WIDTH, HEADS, True, PICTURE, True, skip=i > LAYERS // 2) for i in range(LAYERS)
        )
        self.norm_out = nn.LayerNorm(WIDTH)
        self.proj_out = nn.Linear(WIDTH, CHANNELS)
        self.family = "TripoSG"

    def forward(self, x: torch.Tensor, t: torch.Tensor, picture: torch.Tensor) -> torch.Tensor:
        n = x.shape[1]
        h = torch.cat([self.time_proj(t, x.dtype)[:, None], self.proj_in(x)], 1)
        skips = []
        for i, block in enumerate(self.blocks):
            h = block(h, picture, skips.pop() if i > LAYERS // 2 else None)
            if i < LAYERS // 2:
                skips.append(h)
        return self.proj_out(self.norm_out(h)[:, -n:])


class Decoder(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.blocks = nn.ModuleList(
            [Block(VAE_WIDTH, VAE_HEADS, True, 0, False) for _ in range(VAE_LAYERS)]
            + [Block(VAE_WIDTH, VAE_HEADS, False, VAE_WIDTH, False)]
        )
        self.proj_query = nn.Linear(3 * (2 * FREQUENCIES + 1), VAE_WIDTH)
        self.norm_out = nn.LayerNorm(VAE_WIDTH)
        self.proj_out = nn.Linear(VAE_WIDTH, 1)


class VAE(nn.Module):
    """TripoSG's VAE's decoder: a latent's tokens made what points attend to, and how far inside
    the shape each point is."""

    def __init__(self) -> None:
        super().__init__()
        self.post_quant = nn.Linear(CHANNELS, VAE_WIDTH)
        self.decoder = Decoder()
        self.register_buffer("frequencies", 2.0 ** torch.arange(FREQUENCIES), persistent=False)

    def keys(self, latent: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """The latent (1 × 2,048 × 64) as the keys and values its points attend to."""
        h = self.post_quant(latent)
        for block in self.decoder.blocks[:-1]:
            h = block(h)
        return self.decoder.blocks[-1].attn2.keys(h)

    def occupancy(self, points: torch.Tensor, cached: tuple[torch.Tensor, torch.Tensor]) -> Any:
        """Each point's (n × 3, in -1 to 1) logit of being inside, above 0 inside. Its sines are
        taken in fp32, as a point's place needs more than bf16 has."""
        p = points.float()
        angles = (p[..., None] * self.frequencies).flatten(-2)
        embedded = torch.cat([p, angles.sin(), angles.cos()], -1)
        d = self.decoder
        x = d.proj_query(embedded.to(self.post_quant.weight.dtype))[None]
        block = d.blocks[-1]
        x = x + block.attn2(block.norm2(x), cached=cached)
        x = x + block.ff(block.norm3(x))
        return d.proj_out(d.norm_out(x))[0, :, 0]


def _built(model: nn.Module, sd: dict[str, torch.Tensor], dtype: torch.dtype) -> nn.Module:
    sd = {k: v.to(dtype) for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing:
        raise Failed(400, f"Its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(400, f"Its file has {len(unexpected)} weights it hasn't: {unexpected[0]}")
    return model.eval().requires_grad_(False)


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A 3D model's file as TripoSG's transformer, in system memory."""
    try:
        with safe_open(path, "pt") as f:
            sd = {k: f.get_tensor(k) for k in f.keys()}  # noqa: SIM118
    except Exception as e:
        raise Failed(400, f"It can't be read as a 3D model: {e}") from e
    if "time_proj.linear_1.weight" not in sd:
        raise Failed(400, "It isn't TripoSG, the 3D model JIG runs")
    with torch.device("meta"):
        model = Transformer()
    return _built(model, sd, dtype)


def vae(sd: dict[str, torch.Tensor], dtype: torch.dtype) -> nn.Module:
    """TripoSG's VAE's decoder from its file's tensors, the encoder's left out."""
    sd = {k: v for k, v in sd.items() if k.startswith(READ)}
    with torch.device("meta"):
        model = VAE()
    model = _built(model, sd, dtype)
    model.frequencies = 2.0 ** torch.arange(FREQUENCIES)
    return model
