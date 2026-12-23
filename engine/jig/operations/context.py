"""The context window (docs/ai/context.md#the-context-window): how much a model sees at once,
which compaction measures against and the model runs with."""

from __future__ import annotations

import contextlib
from typing import Any

from .. import providers
from .base import NotFound, OperationsBase, Unavailable

# Where a window was told from, in the order they're asked.
FROM = ("set", "fits", "runtime", "trained")


class ContextOps(OperationsBase):
    async def context_window(self, value: str, length: int = 0) -> dict[str, Any]:
        """A chat model's window, `{window, from}`: `length` when it's set; at 0, what fits on
        this machine for a connection that loads models here, as the model is loaded with it
        (`fits`); else the window its runtime said it ran in last (`runtime`); else its trained
        context (`trained`). A window of 0 when none of them is known, `from` empty."""
        if length > 0:
            return {"window": length, "from": "set"}
        chosen = await self.model(value, "chat")
        provider, name = chosen.provider, chosen.name
        with contextlib.suppress(providers.ProviderError):
            if n := await provider.fitting(name):
                return {"window": n, "from": "fits"}
        with contextlib.suppress(providers.ProviderError):
            if n := await provider.window(name):
                return {"window": n, "from": "runtime"}
        with contextlib.suppress(NotFound, Unavailable):
            if n := (await self.model_info(chosen.value))["context_length"]:
                return {"window": int(n), "from": "trained"}
        return {"window": 0, "from": ""}
