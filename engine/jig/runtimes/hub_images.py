"""A hub's image model files (docs/ai/models/image-runtime.md#image-model-files): which of a
repository's safetensors files may be one, and the name each is saved as. Where they come from is
`hub.py`'s."""

from __future__ import annotations

import re
from typing import Any

from .hub import Source

# The most image model files of a repository whose headers are read, to list them.
MAX_IMAGE_FILES = 24
# A sharded file's part, which isn't a model alone: `model-00001-of-00003.safetensors`.
SHARD = re.compile(r"-\d{5}-of-\d{5}\.safetensors$")
# What transformers and diffusers name a model's file, saying nothing of which model it is.
GENERIC = ("model", "diffusion_pytorch_model", "pytorch_model")


def image_files(src: Source, listed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The safetensors files among a repository's files that may be image models, each whole in
    one file (not a sharded model's parts): those within the folder or file pasted."""
    found = []
    for f in listed:
        path = f["path"]
        if not path.lower().endswith(".safetensors") or SHARD.search(path):
            continue
        if src.path and not (path == src.path or path.startswith(src.path.rstrip("/") + "/")):
            continue
        found.append(f)
    return sorted(found, key=lambda f: f["path"])[:MAX_IMAGE_FILES]


def image_file_name(src: Source, path: str) -> str:
    """The name a repository's image model file is saved as: its own, or for one named for what
    it is alone (`model.safetensors`), the repository's, with the folders it's in
    (`Depth-Anything-V2-Small-hf.safetensors`, `FLUX.1-dev-vae.safetensors`), so two don't
    clash."""
    base = path.rsplit("/", 1)[-1]
    stem, dot, suffix = base.rpartition(".")
    if stem.lower() not in GENERIC or not src.repo:
        return base
    return "-".join([src.repo.rsplit("/", 1)[-1], *path.split("/")[:-1]]) + dot + suffix
