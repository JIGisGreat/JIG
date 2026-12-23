"""Images in messages (docs/ai/models/replies-and-embeddings.md#images-in-messages): whether a model
can see, the model an empty field uses when there are pictures, and a conversation's pictures read
from the cache as it's sent. In the conversation a message's pictures are references (`"images":
["image:…"]`); only what's sent has them as base64, made to fit by `images.for_model`, so a
history carries them without their bytes."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import images, providers
from ..database import NotFoundError
from ..providers.ollama_answers import same_model
from .base import Cause, Invalid, OperationsBase

if TYPE_CHECKING:
    from .model_value import Chosen

CANT_SEE = (
    "{model} can't see pictures: choose a model that can (Vision, in the model list), or set a "
    "default vision model in Preferences › AI"
)


class VisionOps(OperationsBase):
    def chat_images(self, chat: str | None) -> list[Path]:
        """Where a chat keeps the images its messages name, to look in after the cache; none for
        an id that can't name a chat."""
        try:
            return [self.chats.files(chat) / "images"] if chat else []
        except NotFoundError:
            return []

    def keep_chat_images(self, chat: str, texts: Iterable[str]) -> None:
        """Keep a copy in a chat's folder of each image its messages name, so a reference a chat
        holds still works after the cache has let it go
        (docs/graph/images/image-values.md#kept-while-used)."""
        found = set().union(*(images.ids_in(t) for t in texts))
        if found:
            self.images.copy(found, self.chat_images(chat)[0])

    async def sees(self, chosen: Chosen) -> bool | None:
        """Whether a model can see: `vision` among its kinds, as its connection's list says.
        None when that can't be told: an OpenAI-compatible server's list doesn't say, and a
        list that can't be had or doesn't have the model."""
        if not chosen.provider.tells_vision:
            return None
        try:
            listed = await self._listed(chosen.connection)
        except providers.ProviderError:
            return None
        found = next((m for m in listed if same_model(m["name"], chosen.name)), None)
        return None if found is None else "vision" in found["kinds"]

    async def seeing_model(self, value: str, pictures: bool) -> Chosen:
        """The chat model a model value names. Empty and given pictures, the default chat model
        when it can see, else the default vision model when one is set."""
        chosen = await self.model(value, "chat")
        if (value or "").strip() or not pictures or not self.default_models()["vision"]:
            return chosen
        return chosen if await self.sees(chosen) is not False else await self.model("", "vision")

    async def check_sees(self, chosen: Chosen, messages: list[dict[str, Any]]) -> None:
        """Fail, saying so, when pictures are sent to a model that can't see them, rather than
        have it answer without them."""
        if any(m.get("images") for m in messages) and await self.sees(chosen) is False:
            raise Invalid(CANT_SEE.format(model=chosen.name))

    async def image_references(
        self, value: Any, chat: str | None = None, cause: Cause | None = None
    ) -> list[str]:
        """An Images input's value as references: one image or a list, a path read into the
        cache (for a run or an agent, never one of JIG's own); empty ones left out."""
        given = value if isinstance(value, list) else [value]
        also = self.chat_images(chat)
        refs = (str(v) for v in given if v and str(v).strip())
        return [await self.image_reference(v, also, cause=cause) for v in refs]

    async def with_pictures(
        self, messages: list[dict[str, Any]], chat: str | None = None, cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """Messages as they're sent: each image reference read from the cache, or the folder of
        the chat the run is for, and made to fit, as base64 (Ollama's form, which each provider
        turns into its service's). A tool's result's pictures go in a user's message after the
        results, naming them, as not every service takes pictures in a result. A message's id,
        which the chat knows it by, and a summary's `summary` aren't sent
        (docs/ai/context.md#history-as-a-graph)."""
        also = self.chat_images(chat)

        def read(refs: list[str]) -> list[str]:
            out = []
            for ref in refs:
                path = self.image_file(ref, also, cause)
                try:
                    data = images.for_model(path)
                except images.NotAnImage as e:
                    raise Invalid(str(e)) from e
                out.append(base64.b64encode(data).decode())
            return out

        sent: list[dict[str, Any]] = []
        shown: list[str] = []  # the pictures of the tool results just before

        def show() -> None:
            if shown:
                named = ", ".join(shown)
                text = f"The pictures in the results above, in order: {named}"
                sent.append({"role": "user", "content": text, "images": list(shown)})
                shown.clear()

        for m in messages:
            refs = [r for r in m.get("images") or [] if isinstance(r, str)]
            m = {k: v for k, v in m.items() if k not in ("id", "summary")}
            if m.get("role") == "tool":
                shown += refs
                sent.append({k: v for k, v in m.items() if k != "images"})
                continue
            show()
            sent.append(m)
        show()
        for m in sent:
            if m.get("images"):
                m["images"] = await asyncio.to_thread(read, m["images"])
        return sent
