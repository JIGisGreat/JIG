"""An image step's working memory (docs/ai/models/runtime.md#loading-by-demand): the GPU memory a
part's step needs beyond its weights, a first guess until the worker says what it took, then the
most it has taken, kept by the parts run beside it (Sample's ControlNets)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

# A first guess at the GPU memory a step needs beyond its weights, in bytes a pixel of its picture
# (Encode Prompt's in bytes; Upscale's a tile, Faces' a face, VACE's a frame, Transcribe a sample,
# Generate Music's a latent frame, a 25th of a second, and its prompt's and sound's in bytes;
# Generate Geometry's in bytes, its decoding's a lattice point).
WORKING = {"/encode": 1 << 30, "/sample": 1000, "/decode": 3000, "/encode_image": 2000}
WORKING |= {"/vace": 8000, "/music_prompt": 1 << 28, "/music": 1 << 18, "/music_decode": 1 << 30}
WORKING |= {"/upscale": 8000, "/detect_faces": 1000, "/restore_faces": 4000, "/depth": 4000}
WORKING |= {"/background": 4000, "/segment": 4000, "/transcribe": 2000, "/speak": 1 << 28}
WORKING |= {"/shape_condition": 1 << 29, "/shape": 1 << 30, "/shape_decode": 16}
# What's asked for beyond that: PyTorch's memory comes in blocks, and a prompt can be longer.
MARGIN = 1.25


class Working:
    """The most GPU memory each part's step has taken a pixel, by part, step and the parts run
    beside it, for as long as the engine runs."""

    def __init__(self) -> None:
        self._taken: dict[tuple[str, str, tuple[str, ...]], float] = {}

    def need(self, name: str, step: str, pixels: int = 1, beside: Iterable[str] = ()) -> int:
        """The GPU memory part `name`'s step `step` (`/decode`) will need beside its weights, for
        a picture of `pixels` pixels, with the parts `beside` it (Sample's ControlNets): the most
        it's taken a pixel with them, or else the more of a first guess and what it took alone."""
        alone = max(WORKING[step], self._taken.get((name, step, ()), 0.0))
        per = self._taken.get((name, step, tuple(sorted(set(beside)))), alone)
        return int(per * pixels * MARGIN)

    def took(
        self,
        name: str,
        step: str,
        done: dict[str, Any],
        pixels: int = 1,
        beside: Iterable[str] = (),
    ) -> None:
        """What the worker said part `name`'s step took (`working`) with the parts `beside` it,
        kept for its next with them, as theirs is in it, not asked for by one without them."""
        if isinstance(used := done.get("working"), int) and used > 0:
            key = (name, step, tuple(sorted(set(beside))))
            self._taken[key] = max(self._taken.get(key, 0.0), used / max(pixels, 1))
