"""Remove Background's models told from their files before they're loaded
(docs/ai/models/editing-images.md#removing-backgrounds): BiRefNet, as Hugging Face's repositories
save it or as its authors' `.pth` files have it (a compiled model's `_orig_mod.` taken off), its
backbone by its width and depth: Swin-L (BiRefNet itself), Swin-T (BiRefNet Lite), -S or -B. One on
another backbone (PVT's) is a background model JIG doesn't run."""

from __future__ import annotations

import re
from typing import Any

# A tensor every BiRefNet has, its decoder's last.
OUT = "decoder.conv_out1.0.weight"
# A Swin backbone's patch embedding, whose width tells its size.
SWIN = "bb.patch_embed.proj.weight"
SIZES = {192: "Swin-L", 128: "Swin-B", 96: "Swin-T"}
PREFIXES = ("_orig_mod.", "module.")


def background_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A background model's kind and family; ("background_models", "") for one on a backbone
    JIG doesn't run, (None, "") for none."""
    for prefix in PREFIXES:
        if tensors and all(k.startswith(prefix) for k in tensors):
            tensors = {k.removeprefix(prefix): v for k, v in tensors.items()}
    if OUT not in tensors:
        return None, ""
    if SWIN not in tensors:
        return "background_models", ""
    dim = int(tensors[SWIN]["shape"][0])
    # Swin-S's third stage has more than Swin-T's six blocks.
    deep = any(
        int(m[1]) >= 6 for k in tensors if (m := re.match(r"bb\.layers\.2\.blocks\.(\d+)\.", k))
    )
    size = "Swin-S" if dim == 96 and deep else SIZES.get(dim)
    return "background_models", f"BiRefNet {size}" if size else ""
