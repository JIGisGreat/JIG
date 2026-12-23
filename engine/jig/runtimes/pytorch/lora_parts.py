"""A LoRA's family told from its header (docs/ai/models/generating-images.md#loras), for
`headers.py`: from the layers it changes and how wide they are, or failing that what its trainer
wrote of its base model."""

from __future__ import annotations

import re
from typing import Any

# Flux.2's LoRAs by their layers' width.
FLUX2_LORAS = {3072: "Flux.2 Klein 4B", 4096: "Flux.2 Klein 9B", 6144: "Flux.2 Dev"}


def lora_family(t: dict[str, Any], meta: dict[str, Any]) -> str:
    """The family a LoRA is for, from the layers it changes and how wide they are, or failing
    that what its trainer wrote of its base model."""

    def width(*marks: str, out: bool = False) -> int | None:
        half = r"lora\.(B|up)\b" if out else r"lora\.(A|down)\b"
        for name, v in t.items():
            low = name.replace("_", ".")
            if all(m in low for m in marks) and re.search(half, low):
                return int(v["shape"][0 if out else -1])
        return None

    names = " ".join(t)
    if (
        "txtfusion" in names
        or "text_fusion" in names
        or 6144
        in (
            width("attn.to.gate"),
            width("attn.wq"),
        )
    ):
        return "Krea 2"  # its text fusion, or its attention's gate in the model 6,144 wide
    if "double_blocks" in names or "single_blocks" in names:
        return _flux_lora(width)
    if "input_blocks" in names or "down_blocks" in names:
        if "lora_te2_" in names:
            return "Stable Diffusion XL"
        context = width("attn2", "to.k")
        return {768: "Stable Diffusion 1.5", 1024: "Stable Diffusion 2"}.get(
            context or 0, "Stable Diffusion XL" if context == 2048 else ""
        )
    if width("attention", "to.k") == 3840 or width("attention", "qkv") == 3840:
        return "Z-Image"
    base = str(meta.get("ss_base_model_version") or meta.get("modelspec.architecture") or "")
    for mark, family in (
        ("sdxl", "Stable Diffusion XL"),
        ("sd_v1", "Stable Diffusion 1.5"),
        ("flux", "Flux.1"),
        ("zimage", "Z-Image"),
        ("z-image", "Z-Image"),
        ("krea2", "Krea 2"),
        ("krea-2", "Krea 2"),
    ):
        if mark in base.lower():
            return family
    return ""


def _flux_lora(width: Any) -> str:
    """A Flux LoRA's family: Flux.2's MLPs are SwiGLU, six times as wide as the model inside
    (and its single blocks' first layer nine), Flux.1's four (and seven); failing those, by how
    wide the model is."""
    inner = width("img", "attn", "qkv") or width("linear1")
    if not inner:
        return ""
    wider = width("img", "mlp.0", out=True) or width("linear1", out=True)
    flux2 = wider / inner in (6, 9) if wider else inner != 3072
    return FLUX2_LORAS.get(inner, "Flux.2") if flux2 else "Flux.1"
