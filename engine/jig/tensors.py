"""The image nodes' conditionings and latents as references (docs/ai/models/generating-images.md):
`tensor:<id>`, a safetensors file in the cache's `tensors/` that PyTorch's worker wrote, named by
the first 16 characters of its SHA-256 as images are, so each step's result is cached and a later
step changed runs from there. Swept as `references.Kept` sweeps what's kept."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from . import references

PREFIX = "tensor:"
GONE = "The {what} {ref} is gone: run the node that made it again"


def tensor_id(value: str) -> str | None:
    """The id of a reference, `tensor:<id>`, or None if `value` isn't one."""
    return references.ref_id(value, PREFIX)


class Tensors(references.Kept):
    """The conditionings and latents in the cache."""

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        path = self.folder / f"{found}.safetensors"
        return path if path.is_file() else None

    def path(self, ref: str, what: str) -> Path:
        """The file of `ref`, a `what` (a conditioning, a latent), its time set as used; a
        LookupError saying it's gone, or that it isn't a reference."""
        found = tensor_id(ref)
        if found is None:
            raise LookupError(f"That isn't a {what}: link one in")
        path = self.find(found)
        if path is None:
            raise LookupError(GONE.format(what=what, ref=ref))
        self.touch(path)
        return path
