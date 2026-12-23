"""Consent for a real person's likeness (docs/architecture/safeguards/generated-media.md#consent):
a picture used to keep who's in it in what's made, Wan VACE to Video's Reference Image and Empty
Video Latent's Start Image, asks the user first whether anyone real in it agreed, once per
picture while JIG runs. Asked where every approval is (`ApprovalOps.ask`), and answered only by
the user: no node or operation answers it."""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import agents, references
from .base import Failed, OperationsBase

if TYPE_CHECKING:
    from ..context import NodeContext

# What a picture is used for, as the question says it.
USES = ("reference", "start")


class LikenessOps(OperationsBase):
    # `ImageOps'` and `ApprovalOps'`.
    image_file: Callable[..., Path]
    image_reference: Callable[..., Awaitable[str]]
    ask: Callable[..., Any]

    @functools.cached_property
    def likeness_pending(self) -> dict[str, asyncio.Future]:
        """The pictures being asked about, each question's answer to come, shared."""
        return {}

    async def ask_likeness(self, image: str, use: str, ctx: NodeContext) -> None:
        """Before `image` is used as `use` (one of USES): ask once per picture, by its content,
        whether a real person in it agreed. Go On lets it and every later use of the same picture
        go ahead while JIG runs; Stop, or nobody answering, fails the node. Runs that ask about
        the same picture at once share one question and its answer."""
        if use not in USES:
            raise ValueError(f"use is one of {', '.join(USES)}, not {use!r}")
        path = self.image_file(image, cause=ctx.cause)
        key = await asyncio.to_thread(lambda: references.content_id(path.read_bytes()))
        while key not in self.likeness_given:
            pending = self.likeness_pending.get(key)
            if pending is not None:
                # Another run is asking already: its answer is this one's too.
                answer = await asyncio.shield(pending)
                if answer is None:
                    continue  # its ask ended without one (cancelled): asked again
            else:
                pending = asyncio.get_running_loop().create_future()
                self.likeness_pending[key] = pending
                answer = None
                try:
                    answer = await self._asked_likeness(image, use, ctx)
                finally:
                    del self.likeness_pending[key]
                    if answer == "once":
                        self.likeness_given.add(key)
                    pending.set_result(answer)
            if answer != "once":
                raise Failed(
                    "it wasn't said that the person in the picture agreed"
                    if answer != "timeout"
                    else "nobody answered whether the person in the picture agreed"
                )

    async def _asked_likeness(self, image: str, use: str, ctx: NodeContext) -> str:
        """The question itself, with the picture as a reference the card shows (a file's read
        into the cache, as Load Image reads it)."""
        tool = agents.Tool(
            key="consent:likeness", kind="consent", ref="", label=ctx.label or ctx.node
        )
        picture = await self.image_reference(image, cause=ctx.cause)
        answer, _ = await self.ask(
            tool, {}, ctx, ctx.nested_id(), consent={"use": use, "picture": picture}
        )
        return answer
