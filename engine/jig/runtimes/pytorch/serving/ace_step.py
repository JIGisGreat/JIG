# Written after ACE-Step 1.5's modelling code (github.com/ACE-Music/ACE-Step-1.5): Copyright (c)
# 2026 ACEStep. MIT License; its notice in full is in `ace-step.LICENSE`, beside this file.
#
# JIG's changes: its condition encoder and transformer written again as JIG's own network, for
# inference alone, in plain PyTorch, without the repository's classes.

"""Generate Music's model (docs/ai/models/sound-and-3d.md#making-music): ACE-Step 1.5's diffusion
transformer, JIG's own network written after the modelling code its repository ships
(ACE-Step/Ace-Step1.5, MIT), read but never run, so no code of a repository's runs. Its file is the
repository's `model.safetensors`, of which the condition encoder (`encoder.`) and the transformer
(`decoder.`) are read; the audio tokenizer and detokenizer beside them serve its language-model
planner and covers, which JIG doesn't run. `silence_latent.pt`, beside it in the repository and
downloaded by the engine, pinned, is the VAE's latent of silence, read by PyTorch's restricted
unpickler (`weights_only`), so nothing in it runs.

The condition encoder makes one sequence of the lyrics' token embeddings through eight layers,
the timbre of a reference (silence's, as no reference is given) through four, and the caption's
hidden states projected. The transformer takes the noisy latent beside its context (the source,
silence's latent, and a mask of what's made, all of it), two frames a token, through 24 layers,
each attending to its neighbours within 128 tokens or to all of them in turn, then to the
conditions, scaled and shifted by the time. Its attention is Qwen3's, with RMS norms of each
head's queries and keys, rotary positions and grouped keys and values."""

from __future__ import annotations

import math
from typing import Any

import torch
import torch.nn.functional as F
from networks import Failed
from safetensors import safe_open
from torch import nn

# ACE-Step 1.5's sizes (its 2B's config.json), and its layers' kinds: a window of neighbours
# first, then all, in turn.
WIDTH, HEADS, KV_HEADS, HEAD = 2048, 16, 8, 128
FFN, TEXT, ACOUSTIC, CONTEXT = 6144, 1024, 64, 128
LAYERS, LYRIC_LAYERS, TIMBRE_LAYERS = 24, 8, 4
WINDOW, THETA, EPS, PATCH = 128, 1_000_000.0, 1e-6, 2
# The frames of a reference's timbre: silence's, 30 seconds of it.
TIMBRE = 750
SILENCE = "silence_latent.pt"
READ = ("encoder.", "decoder.")


class Norm(nn.Module):
    """Qwen3's RMS norm, in fp32."""

    def __init__(self, width: int) -> None:
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = x.float()
        h = h * torch.rsqrt(h.pow(2).mean(-1, keepdim=True) + EPS)
        return self.weight * h.to(x.dtype)


def rotary(n: int, device: torch.device, dtype: torch.dtype) -> tuple[torch.Tensor, torch.Tensor]:
    """Rotary positions 0 to `n`, a head's halves turned together, as Qwen3 turns them."""
    freqs = 1.0 / THETA ** (torch.arange(0, HEAD, 2, device=device).float() / HEAD)
    angles = torch.arange(n, device=device).float()[:, None] * freqs[None]
    angles = torch.cat([angles, angles], dim=-1)
    return angles.cos().to(dtype), angles.sin().to(dtype)


def _turned(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    half = x.shape[-1] // 2
    other = torch.cat([-x[..., half:], x[..., :half]], dim=-1)
    return x * cos + other * sin


def window(n: int, device: torch.device) -> torch.Tensor:
    """Which tokens each sees in a layer of neighbours: those within `WINDOW` either side."""
    i = torch.arange(n, device=device)
    return (i[:, None] - i[None]).abs() <= WINDOW


class Attention(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.q_proj = nn.Linear(WIDTH, HEADS * HEAD, bias=False)
        self.k_proj = nn.Linear(WIDTH, KV_HEADS * HEAD, bias=False)
        self.v_proj = nn.Linear(WIDTH, KV_HEADS * HEAD, bias=False)
        self.o_proj = nn.Linear(HEADS * HEAD, WIDTH, bias=False)
        self.q_norm = Norm(HEAD)
        self.k_norm = Norm(HEAD)

    def forward(
        self,
        x: torch.Tensor,
        rope: tuple[torch.Tensor, torch.Tensor] | None,
        mask: torch.Tensor | None = None,
        other: torch.Tensor | None = None,
    ) -> torch.Tensor:
        b, n, _ = x.shape
        kv = x if other is None else other
        q = self.q_norm(self.q_proj(x).view(b, n, HEADS, HEAD)).transpose(1, 2)
        k = self.k_norm(self.k_proj(kv).view(b, kv.shape[1], KV_HEADS, HEAD)).transpose(1, 2)
        v = self.v_proj(kv).view(b, kv.shape[1], KV_HEADS, HEAD).transpose(1, 2)
        if rope is not None:
            q, k = _turned(q, *rope), _turned(k, *rope)
        k = k.repeat_interleave(HEADS // KV_HEADS, dim=1)
        v = v.repeat_interleave(HEADS // KV_HEADS, dim=1)
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
        return self.o_proj(out.transpose(1, 2).reshape(b, n, HEADS * HEAD))


class MLP(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.gate_proj = nn.Linear(WIDTH, FFN, bias=False)
        self.up_proj = nn.Linear(WIDTH, FFN, bias=False)
        self.down_proj = nn.Linear(FFN, WIDTH, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.down_proj(F.silu(self.gate_proj(x)) * self.up_proj(x))


class EncoderLayer(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.self_attn = Attention()
        self.input_layernorm = Norm(WIDTH)
        self.post_attention_layernorm = Norm(WIDTH)
        self.mlp = MLP()

    def forward(self, x: torch.Tensor, rope: Any, mask: torch.Tensor | None) -> torch.Tensor:
        x = x + self.self_attn(self.input_layernorm(x), rope, mask)
        return x + self.mlp(self.post_attention_layernorm(x))


class Encoder(nn.Module):
    """A stack of layers over embeddings projected from `width`, as the lyrics' and the timbre's
    encoders are."""

    def __init__(self, width: int, layers: int, special: bool = False) -> None:
        super().__init__()
        self.embed_tokens = nn.Linear(width, WIDTH)
        self.norm = Norm(WIDTH)
        self.layers = nn.ModuleList(EncoderLayer() for _ in range(layers))
        if special:  # kept in the file, though the timbre's first frame stands for it
            self.special_token = nn.Parameter(torch.zeros(1, 1, WIDTH))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.embed_tokens(x)
        n = x.shape[1]
        rope = rotary(n, x.device, x.dtype)
        near = window(n, x.device)
        for i, layer in enumerate(self.layers):
            x = layer(x, rope, near if i % 2 == 0 else None)
        return self.norm(x)


class Conditions(nn.Module):
    """The condition encoder: lyrics, timbre and caption as one sequence, in that order."""

    def __init__(self) -> None:
        super().__init__()
        self.text_projector = nn.Linear(TEXT, WIDTH, bias=False)
        self.lyric_encoder = Encoder(TEXT, LYRIC_LAYERS)
        self.timbre_encoder = Encoder(ACOUSTIC, TIMBRE_LAYERS, special=True)

    def forward(
        self, caption: torch.Tensor, lyrics: torch.Tensor, timbre: torch.Tensor
    ) -> torch.Tensor:
        sung = self.lyric_encoder(lyrics)
        heard = self.timbre_encoder(timbre)[:, :1]
        return torch.cat([sung, heard, self.text_projector(caption)], dim=1)


class TimeEmbedding(nn.Module):
    """A time as sines of 256 frequencies, then the embedding and its six scales and shifts."""

    def __init__(self) -> None:
        super().__init__()
        self.linear_1 = nn.Linear(256, WIDTH)
        self.linear_2 = nn.Linear(WIDTH, WIDTH)
        self.time_proj = nn.Linear(WIDTH, WIDTH * 6)

    def forward(self, t: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        freqs = torch.exp(-math.log(10000) * torch.arange(128, device=t.device).float() / 128)
        args = (t * 1000).float()[:, None] * freqs[None]
        sines = torch.cat([args.cos(), args.sin()], dim=-1).to(t.dtype)
        emb = self.linear_2(F.silu(self.linear_1(sines)))
        return emb, self.time_proj(F.silu(emb)).unflatten(1, (6, -1))


class Layer(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.self_attn_norm = Norm(WIDTH)
        self.self_attn = Attention()
        self.cross_attn_norm = Norm(WIDTH)
        self.cross_attn = Attention()
        self.mlp_norm = Norm(WIDTH)
        self.mlp = MLP()
        self.scale_shift_table = nn.Parameter(torch.zeros(1, 6, WIDTH))

    def forward(
        self, x: torch.Tensor, rope: Any, mask: torch.Tensor | None, time: torch.Tensor, c: Any
    ) -> torch.Tensor:
        shift, scale, gate, c_shift, c_scale, c_gate = (self.scale_shift_table + time).chunk(6, 1)
        h = self.self_attn_norm(x) * (1 + scale) + shift
        x = x + self.self_attn(h.to(x.dtype), rope, mask) * gate
        x = x + self.cross_attn(self.cross_attn_norm(x), None, None, c)
        h = self.mlp_norm(x) * (1 + c_scale) + c_shift
        return x + self.mlp(h.to(x.dtype)) * c_gate


class Transformer(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        # Two frames a token, the convolutions second in the file's names (`proj_in.1.`), between
        # two transposes there.
        self.proj_in = nn.ModuleList(
            [nn.Identity(), nn.Conv1d(CONTEXT + ACOUSTIC, WIDTH, PATCH, PATCH)]
        )
        self.time_embed = TimeEmbedding()
        self.time_embed_r = TimeEmbedding()
        self.condition_embedder = nn.Linear(WIDTH, WIDTH)
        self.layers = nn.ModuleList(Layer() for _ in range(LAYERS))
        self.norm_out = Norm(WIDTH)
        self.proj_out = nn.ModuleList(
            [nn.Identity(), nn.ConvTranspose1d(WIDTH, ACOUSTIC, PATCH, PATCH)]
        )
        self.scale_shift_table = nn.Parameter(torch.zeros(1, 2, WIDTH))

    def forward(
        self, x: torch.Tensor, t: torch.Tensor, context: torch.Tensor, conditions: torch.Tensor
    ) -> torch.Tensor:
        """The velocity at time `t` of latent `x` (frames × 64), its `context` beside it."""
        emb, time = self.time_embed(t)
        emb_r, time_r = self.time_embed_r(t - t)  # the turbo's mean flow, over no interval
        emb, time = emb + emb_r, time + time_r
        h = torch.cat([context, x], dim=-1)
        n = h.shape[1]
        h = F.pad(h, (0, 0, 0, n % PATCH))
        h = self.proj_in[1](h.transpose(1, 2)).transpose(1, 2)
        c = self.condition_embedder(conditions)
        rope = rotary(h.shape[1], h.device, h.dtype)
        near = window(h.shape[1], h.device)
        for i, layer in enumerate(self.layers):
            h = layer(h, rope, near if i % 2 == 0 else None, time, c)
        shift, scale = (self.scale_shift_table + emb[:, None]).chunk(2, dim=1)
        h = (self.norm_out(h) * (1 + scale) + shift).to(x.dtype)
        return self.proj_out[1](h.transpose(1, 2)).transpose(1, 2)[:, :n]


class AceStep(nn.Module):
    """ACE-Step 1.5's condition encoder and transformer, with silence's latent (frames × 64,
    kept in fp32) for the source and the timbre, moved and counted as one part."""

    def __init__(self) -> None:
        super().__init__()
        self.encoder = Conditions()
        self.decoder = Transformer()
        self.register_buffer("silence", torch.zeros(0, ACOUSTIC), persistent=False)
        self.family = "ACE-Step 1.5"
        self.heard = ""

    def silent(self, frames: int) -> torch.Tensor:
        """`frames` of silence's latent, repeated when it's longer than the file's."""
        have = self.silence.shape[0]
        return self.silence.repeat(-(-frames // have), 1)[:frames]


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A music model's file as ACE-Step 1.5, in system memory, with no silence until it's
    given one (`hear`)."""
    try:
        with safe_open(path, "pt") as f:
            sd = {k: f.get_tensor(k) for k in f.keys() if k.startswith(READ)}  # noqa: SIM118
    except Exception as e:
        raise Failed(400, f"It can't be read as a music model: {e}") from e
    with torch.device("meta"):
        model = AceStep()
    sd = {k: v.to(dtype) for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing:
        raise Failed(400, f"Its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(400, f"Its file has {len(unexpected)} weights it hasn't: {unexpected[0]}")
    model.silence = torch.zeros(0, ACOUSTIC)
    return model.eval().requires_grad_(False)


def hear(model: AceStep, path: str) -> None:
    """Silence's latent from `silence_latent.pt` (1 × 64 × frames) on `model`, once a file."""
    if model.heard == path:
        return
    try:
        found = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as e:
        raise Failed(400, f"{SILENCE} can't be read: {e}") from e
    if not isinstance(found, torch.Tensor) or found.ndim != 3 or found.shape[1] != ACOUSTIC:
        raise Failed(400, f"{SILENCE} isn't 1 × 64 × frames")
    model.silence = found[0].T.float().contiguous().to(model.silence.device)
    model.heard = path
