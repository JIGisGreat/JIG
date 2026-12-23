"""The worker's devices (docs/ai/models/image-runtime.md): the GPU it found (CUDA's, or Apple's
by MPS, whose memory is the system's), what every part computes in, and its memory: what a step
used beyond its part's, given back after it, and whether an error is the GPU running out."""

from __future__ import annotations

import contextlib
import gc
from typing import Any

import networks
import torch

CPU = torch.device("cpu")
if torch.cuda.is_available():
    GPU: torch.device | None = torch.device("cuda")
elif torch.backends.mps.is_available():
    GPU = torch.device("mps")
else:
    GPU = None
# Apple's GPU, whose memory is the system's.
MPS = GPU is not None and GPU.type == "mps"
# What every part computes in: bf16 on a GPU that has it, else fp32.
DTYPE = networks.compute_type(GPU)


def gpu_name() -> str | None:
    if GPU is None:
        return None
    return "Apple GPU (MPS)" if MPS else torch.cuda.get_device_name(GPU)


def give_back() -> None:
    """Let go of what's no longer held, the GPU's memory too, which PyTorch keeps otherwise."""
    gc.collect()
    if MPS:
        torch.mps.empty_cache()
    elif GPU:
        torch.cuda.empty_cache()


def out_of_memory(e: BaseException) -> bool:
    """Whether `e` is the GPU running out of memory: CUDA's own error, and MPS's RuntimeError
    saying so."""
    if isinstance(e, torch.OutOfMemoryError):
        return True
    return MPS and isinstance(e, RuntimeError) and "out of memory" in str(e)


@contextlib.contextmanager
def measured(done: dict[str, Any]) -> Any:
    """Around a step: the most GPU memory it used beyond what was held before it, put in `done`
    as `working`, and what PyTorch kept afterwards given back, so the engine counts the GPU's
    free memory as it is. MPS keeps no peak, so a step there says nothing (the engine's first
    guess stands)."""
    if GPU is None or MPS:
        try:
            yield
        finally:
            give_back()
        return
    torch.cuda.reset_peak_memory_stats(GPU)
    before = torch.cuda.memory_allocated(GPU)
    try:
        yield
        done["working"] = torch.cuda.max_memory_allocated(GPU) - before
    finally:
        give_back()
