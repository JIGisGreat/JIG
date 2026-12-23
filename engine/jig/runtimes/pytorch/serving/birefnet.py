# Written after BiRefNet's network (github.com/ZhengPeng7/BiRefNet): Copyright (c) 2024 ZhengPeng.
# MIT License; its notice in full is in `birefnet.LICENSE`, beside this file.
#
# JIG's changes: written again as JIG's own network, for inference alone, its backbone's size told
# from the file's tensors, and what only training uses left out.

"""BiRefNet (docs/ai/models/editing-images.md#removing-backgrounds), written here from its network
as its authors' code has it (MIT, github.com/ZhengPeng7/BiRefNet), so no repository's code runs: a
Swin Transformer backbone run over the picture and over it at half its size, each level's two
joined; the deepest level squeezed with the others' context; then a decoder climbing back up the
levels, each step given the picture's own pixels cut into patches and passed through deformable ASPP
blocks, to one channel at the picture's size, the odds of each pixel being the foreground. The
backbone's width, depths, heads and window are told from the file's tensors, so Swin-T (BiRefNet
Lite), -S, -B and -L load. What only training uses isn't built."""

from __future__ import annotations

import functools
import re
from typing import Any

import torch
import torch.nn.functional as F
from networks import needs
from torch import nn

# The decoder's working width, and that of each ASPP branch.
INTER = 64
BRANCH = 256
# Each deformable ASPP's kernels beside its first 1 × 1.
KERNELS = (1, 3, 7)
# How far the picture is cut into patches for each decoder step, as the level's stride.
STRIDES = (32, 16, 8, 4, 1)


# ── The backbone ────────────────────────────────────────────────────────────


def _windows(x: torch.Tensor, w: int) -> torch.Tensor:
    b, h, wd, c = x.shape
    x = x.view(b, h // w, w, wd // w, w, c).permute(0, 1, 3, 2, 4, 5)
    return x.reshape(-1, w * w, c)


def _unwindow(x: torch.Tensor, w: int, h: int, wd: int) -> torch.Tensor:
    b = x.shape[0] // ((h // w) * (wd // w))
    x = x.view(b, h // w, wd // w, w, w, -1).permute(0, 1, 3, 2, 4, 5)
    return x.reshape(b, h, wd, -1)


@functools.cache
def _index(window: int, device: torch.device) -> torch.Tensor:
    """Each pair of a window's places' entry in its bias table, by how far apart they are."""
    coords = torch.stack(torch.meshgrid(torch.arange(window), torch.arange(window), indexing="ij"))
    rel = (coords.flatten(1)[:, :, None] - coords.flatten(1)[:, None, :]).permute(1, 2, 0)
    rel = rel + (window - 1)
    return (rel[..., 0] * (2 * window - 1) + rel[..., 1]).view(-1).to(device)


class Attention(nn.Module):
    """Attention within a window, with its learned bias by where each pair is in it."""

    def __init__(self, dim: int, heads: int, window: int):
        super().__init__()
        self.heads, self.window = heads, window
        self.relative_position_bias_table = nn.Parameter(torch.zeros((2 * window - 1) ** 2, heads))
        self.qkv = nn.Linear(dim, dim * 3)
        self.proj = nn.Linear(dim, dim)

    def forward(self, x: torch.Tensor, mask: torch.Tensor | None) -> torch.Tensor:
        b, n, c = x.shape
        q, k, v = self.qkv(x).reshape(b, n, 3, self.heads, c // self.heads).permute(2, 0, 3, 1, 4)
        bias = self.relative_position_bias_table[_index(self.window, x.device)].view(n, n, -1)
        bias = bias.permute(2, 0, 1)[None]
        if mask is not None:
            nw = mask.shape[0]
            bias = (bias + mask[:, None]).repeat(b // nw, 1, 1, 1)
        x = F.scaled_dot_product_attention(q, k, v, attn_mask=bias.to(q.dtype))
        return self.proj(x.transpose(1, 2).reshape(b, n, c))


class Mlp(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.fc1, self.fc2 = nn.Linear(dim, dim * 4), nn.Linear(dim * 4, dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc2(F.gelu(self.fc1(x)))


class Block(nn.Module):
    def __init__(self, dim: int, heads: int, window: int, shift: int):
        super().__init__()
        self.window, self.shift = window, shift
        self.norm1, self.norm2 = nn.LayerNorm(dim), nn.LayerNorm(dim)
        self.attn = Attention(dim, heads, window)
        self.mlp = Mlp(dim)

    def forward(self, x: torch.Tensor, h: int, w: int, mask: torch.Tensor) -> torch.Tensor:
        b, _, c = x.shape
        win, shift = self.window, self.shift
        y = self.norm1(x).view(b, h, w, c)
        y = F.pad(y, (0, 0, 0, (win - w % win) % win, 0, (win - h % win) % win))
        hp, wp = y.shape[1:3]
        if shift:
            y = torch.roll(y, (-shift, -shift), (1, 2))
        y = _unwindow(self.attn(_windows(y, win), mask if shift else None), win, hp, wp)
        if shift:
            y = torch.roll(y, (shift, shift), (1, 2))
        x = x + y[:, :h, :w].reshape(b, h * w, c)
        return x + self.mlp(self.norm2(x))


class Merging(nn.Module):
    """Each 2 × 2 of a level made one of the next, twice as wide."""

    def __init__(self, dim: int):
        super().__init__()
        self.norm = nn.LayerNorm(4 * dim)
        self.reduction = nn.Linear(4 * dim, 2 * dim, bias=False)

    def forward(self, x: torch.Tensor, h: int, w: int) -> torch.Tensor:
        b, _, c = x.shape
        x = F.pad(x.view(b, h, w, c), (0, 0, 0, w % 2, 0, h % 2))
        x = torch.cat([x[:, 0::2, 0::2], x[:, 1::2, 0::2], x[:, 0::2, 1::2], x[:, 1::2, 1::2]], -1)
        return self.reduction(self.norm(x.view(b, -1, 4 * c)))


class Stage(nn.Module):
    def __init__(self, dim: int, depth: int, heads: int, window: int, last: bool):
        super().__init__()
        self.window = window
        self.blocks = nn.ModuleList(
            Block(dim, heads, window, 0 if i % 2 == 0 else window // 2) for i in range(depth)
        )
        self.downsample = None if last else Merging(dim)

    def _mask(self, h: int, w: int, x: torch.Tensor) -> torch.Tensor:
        """Which of a shifted window's pairs came from different places, not to attend."""
        win, shift = self.window, self.window // 2
        hp, wp = -(-h // win) * win, -(-w // win) * win
        area = torch.zeros((1, hp, wp, 1), device=x.device)
        n = 0
        for hs in (slice(0, -win), slice(-win, -shift), slice(-shift, None)):
            for ws in (slice(0, -win), slice(-win, -shift), slice(-shift, None)):
                area[:, hs, ws] = n
                n += 1
        windows = _windows(area, win).squeeze(-1)
        mask = windows[:, None] - windows[:, :, None]
        return mask.masked_fill(mask != 0, -100.0).to(x.dtype)

    def forward(self, x: torch.Tensor, h: int, w: int) -> tuple[torch.Tensor, torch.Tensor]:
        mask = self._mask(h, w, x)
        for block in self.blocks:
            x = block(x, h, w, mask)
        return x, (self.downsample(x, h, w) if self.downsample else x)


class PatchEmbed(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.proj = nn.Conv2d(3, dim, 4, 4)
        self.norm = nn.LayerNorm(dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h, w = x.shape[2:]
        x = self.proj(F.pad(x, (0, -w % 4, 0, -h % 4)))
        return self.norm(x.flatten(2).transpose(1, 2)).transpose(1, 2).unflatten(2, x.shape[2:])


class Swin(nn.Module):
    """Swin Transformer, giving its four levels, each normed, as feature maps."""

    def __init__(self, dim: int, depths: list[int], heads: list[int], window: int):
        super().__init__()
        self.widths = [dim * 2**i for i in range(4)]
        self.patch_embed = PatchEmbed(dim)
        self.layers = nn.ModuleList(
            Stage(self.widths[i], depths[i], heads[i], window, i == 3) for i in range(4)
        )
        for i, width in enumerate(self.widths):
            self.add_module(f"norm{i}", nn.LayerNorm(width))

    def forward(self, x: torch.Tensor) -> list[torch.Tensor]:
        x = self.patch_embed(x)
        h, w = x.shape[2:]
        x = x.flatten(2).transpose(1, 2)
        outs = []
        for i, layer in enumerate(self.layers):
            out, x = layer(x, h, w)
            out = getattr(self, f"norm{i}")(out)
            outs.append(out.view(-1, h, w, self.widths[i]).permute(0, 3, 1, 2).contiguous())
            h, w = (h + 1) // 2, (w + 1) // 2
        return outs


# ── The decoder ─────────────────────────────────────────────────────────────


class Deformable(nn.Module):
    """A modulated deformable convolution: where each kernel's taps read from, and how much
    each counts, learned from what it's given. Torchvision's has no bf16 and nothing on Apple's
    GPU, so it runs in fp32, on the CPU there."""

    def __init__(self, cin: int, cout: int, k: int):
        super().__init__()
        self.padding = k // 2
        self.deform = needs("torchvision.ops").deform_conv2d
        self.offset_conv = nn.Conv2d(cin, 2 * k * k, k, 1, self.padding)
        self.modulator_conv = nn.Conv2d(cin, k * k, k, 1, self.padding)
        self.regular_conv = nn.Conv2d(cin, cout, k, 1, self.padding, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        offset = self.offset_conv(x)
        modulator = 2.0 * torch.sigmoid(self.modulator_conv(x))
        on = torch.device("cpu") if x.device.type == "mps" else x.device
        args = [t.to(on, torch.float32) for t in (x, offset, self.regular_conv.weight, modulator)]
        y = self.deform(args[0], args[1], args[2], padding=self.padding, mask=args[3])
        return y.to(x.device, x.dtype)


class Branch(nn.Module):
    def __init__(self, cin: int, k: int):
        super().__init__()
        self.atrous_conv = Deformable(cin, BRANCH, k)
        self.bn = nn.BatchNorm2d(BRANCH)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.relu(self.bn(self.atrous_conv(x)))


class ASPP(nn.Module):
    """Deformable ASPP: branches of a 1 × 1 and each kernel of KERNELS, and the whole map's
    mean, joined."""

    def __init__(self, cin: int):
        super().__init__()
        self.aspp1 = Branch(cin, 1)
        self.aspp_deforms = nn.ModuleList(Branch(cin, k) for k in KERNELS)
        self.global_avg_pool = nn.Sequential(
            nn.AdaptiveAvgPool2d(1), nn.Conv2d(cin, BRANCH, 1, bias=False), nn.BatchNorm2d(BRANCH)
        )
        self.conv1 = nn.Conv2d(BRANCH * (2 + len(KERNELS)), cin, 1, bias=False)
        self.bn1 = nn.BatchNorm2d(cin)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        pooled = F.relu(self.global_avg_pool(x)).expand(-1, -1, *x.shape[2:])
        parts = [self.aspp1(x), *(b(x) for b in self.aspp_deforms), pooled]
        return F.relu(self.bn1(self.conv1(torch.cat(parts, 1))))


class DecoderBlock(nn.Module):
    def __init__(self, cin: int, cout: int):
        super().__init__()
        self.conv_in = nn.Conv2d(cin, INTER, 3, 1, 1)
        self.bn_in = nn.BatchNorm2d(INTER)
        self.dec_att = ASPP(INTER)
        self.conv_out = nn.Conv2d(INTER, cout, 3, 1, 1)
        self.bn_out = nn.BatchNorm2d(cout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.dec_att(F.relu(self.bn_in(self.conv_in(x))))
        return self.bn_out(self.conv_out(x))


class Lateral(nn.Module):
    def __init__(self, c: int):
        super().__init__()
        self.conv = nn.Conv2d(c, c, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x)


class Convs(nn.Module):
    def __init__(self, cin: int, cout: int):
        super().__init__()
        self.conv1 = nn.Conv2d(cin, INTER, 3, 1, 1)
        self.conv_out = nn.Conv2d(INTER, cout, 3, 1, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv_out(self.conv1(x))


def _gradient(c: int) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(c, 16, 3, 1, 1), nn.BatchNorm2d(16), nn.ReLU())


def _up(x: torch.Tensor, size: Any) -> torch.Tensor:
    return F.interpolate(x, size=tuple(size), mode="bilinear", align_corners=True)


def _patches(image: torch.Tensor, like: torch.Tensor) -> torch.Tensor:
    """The picture cut into a grid of `like`'s size, its patches' pixels as channels."""
    b, c, h, w = image.shape
    gh, gw = h // like.shape[2], w // like.shape[3]
    x = image.view(b, c, gh, h // gh, gw, w // gw).permute(0, 1, 2, 4, 3, 5)
    return x.reshape(b, c * gh * gw, h // gh, w // gw)


class Decoder(nn.Module):
    def __init__(self, ch: list[int]):
        super().__init__()
        cuts = [3 * s * s for s in STRIDES]
        given = [ch[0] // 8, ch[0] // 8, ch[1] // 8, ch[2] // 8, ch[3] // 8]
        for i, n in enumerate(cuts):
            self.add_module(f"ipt_blk{5 - i}", Convs(n, given[i]))
        outs = [ch[1], ch[2], ch[3], ch[3] // 2]
        for i in range(4):
            self.add_module(f"decoder_block{4 - i}", DecoderBlock(ch[i] + given[i], outs[i]))
        self.conv_out1 = nn.Sequential(nn.Conv2d(ch[3] // 2 + given[4], 1, 1))
        for i in range(3):
            self.add_module(f"lateral_block{4 - i}", Lateral(ch[i + 1]))
            self.add_module(f"gdt_convs_{4 - i}", _gradient(ch[i + 1]))
            self.add_module(f"gdt_convs_attn_{4 - i}", nn.Sequential(nn.Conv2d(16, 1, 1)))

    def _given(self, n: int, image: torch.Tensor, p: torch.Tensor) -> torch.Tensor:
        block = getattr(self, f"ipt_blk{n}")
        return torch.cat((p, block(_up(_patches(image, p), p.shape[2:]))), 1)

    def forward(self, image: torch.Tensor, levels: list[torch.Tensor]) -> torch.Tensor:
        x1, x2, x3, x4 = levels
        p = x4
        for n, lateral in ((4, x3), (3, x2), (2, x1)):
            p = getattr(self, f"decoder_block{n}")(self._given(n + 1, image, p))
            gradient = getattr(self, f"gdt_convs_{n}")(p)
            p = p * getattr(self, f"gdt_convs_attn_{n}")(gradient).sigmoid()
            p = _up(p, lateral.shape[2:]) + getattr(self, f"lateral_block{n}")(lateral)
        p = _up(self.decoder_block1(self._given(2, image, p)), image.shape[2:])
        return self.conv_out1(self._given(1, image, p))


class BiRefNet(nn.Module):
    def __init__(self, dim: int, depths: list[int], heads: list[int], window: int):
        super().__init__()
        self.bb = Swin(dim, depths, heads, window)
        # Each level's width, deepest first, the picture's and its half's joined.
        ch = [2 * c for c in reversed(self.bb.widths)]
        self.squeeze_module = nn.Sequential(DecoderBlock(sum(ch), ch[0]))
        self.decoder = Decoder(ch)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """The odds, before the sigmoid, of each pixel of `x` (normalized, each side a multiple
        of 32) being the foreground."""
        full = self.bb(x)
        half = self.bb(F.interpolate(x, size=(x.shape[2] // 2, x.shape[3] // 2),
                                     mode="bilinear", align_corners=True))  # fmt: skip
        levels = [torch.cat([a, _up(b, a.shape[2:])], 1) for a, b in zip(full, half, strict=True)]
        x4 = levels[3]
        context = [_up(level, x4.shape[2:]) for level in levels[:3]]
        levels[3] = self.squeeze_module(torch.cat([*context, x4], 1))
        return self.decoder(x, levels)


# ── Built from a file ───────────────────────────────────────────────────────

# What a file holds that only training uses, or that's worked out here.
UNUSED = re.compile(r"(conv_ms_spvn_|gdt_convs_pred_)\d|relative_position_index$")


def shape(sd: dict[str, torch.Tensor]) -> dict[str, Any]:
    """A file's backbone, from its tensors: its width, each stage's depth and heads, and its
    window; a KeyError when it isn't a Swin's."""
    dim = int(sd["bb.patch_embed.proj.weight"].shape[0])
    depths, heads = [], []
    for i in range(4):
        blocks = {m[1] for k in sd if (m := re.match(rf"bb\.layers\.{i}\.blocks\.(\d+)\.", k))}
        depths.append(len(blocks))
        heads.append(int(sd[f"bb.layers.{i}.blocks.0.attn.relative_position_bias_table"].shape[1]))
    table = int(sd["bb.layers.0.blocks.0.attn.relative_position_bias_table"].shape[0])
    window = (round(table**0.5) + 1) // 2
    return {"dim": dim, "depths": depths, "heads": heads, "window": window}
