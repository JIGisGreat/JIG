"""Chats embedded for search by meaning (docs/ai/context.md#search-by-meaning): each turn's
messages as it's saved, and the rest a few at a time while nothing runs; and Search Chat
History, by words, meaning or both."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from .. import providers
from ..chunking import split_chunks
from ..runtimes import embedding
from .base import Invalid, NotFound, OperationsBase, Unavailable

# Chunks as Split into Chunks makes them by default, in tokens.
CHUNK_SIZE, CHUNK_OVERLAP = 512, 64
# Messages embedded at a time, before looking again for a run to make way for.
BATCH = 8
# How often to look for chats to embed when nothing says there are new ones, in seconds.
EVERY = 60.0
# How Search Chat History finds messages.
BY = ("words", "meaning", "both")
# Reciprocal rank fusion's constant: by both, a message's score is 1/(RRF + rank) for each way
# that found it, so one found both ways comes first, and the top of either list next.
RRF = 60


class ChatChunkOps(OperationsBase):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        # The messages to embed next and what says there are some, the model every message was
        # found embedded with, and the last failure said.
        self._to_embed: list[str] = []
        self._embed_now = asyncio.Event()
        self._embedded_all: str | None = None
        self._embed_failed = ""

    def embed_soon(self, message_ids: list[str] | None = None) -> None:
        """Embed these messages next, a turn's as it's saved, while runs go on; without any,
        look again for messages not embedded (chats restored from a backup) while nothing runs.
        Named ones aren't a reason to look through the rest, as each way of adding a message
        names it."""
        if message_ids:
            self._to_embed.extend(message_ids)
        else:
            self._embedded_all = None
        self._embed_now.set()

    def _embedder(self) -> str | None:
        """The model chats are embedded with: the default embedding model, or JIG's own once
        it's downloaded, since nothing is downloaded for this. None for none yet."""
        model = self.used_models()["embedding"]
        if model == embedding.VALUE and self.runtime.model(embedding.NAME) is None:
            return None
        return model

    def _idle(self) -> bool:
        return not self.turns and not (self.runs and (self.runs.tasks or self.runs.pending))

    async def embed_chats(self) -> None:
        """Embed chats for as long as the engine runs: the messages `embed_soon` names first,
        then, while nothing runs, those not embedded with the model yet, then JIG's docs. A
        failure, the model's or any other, is said once in the log and tried again later."""
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._embed_now.wait(), EVERY)
            self._embed_now.clear()
            # JIG's docs after chats, a page at a time while nothing runs (`doc_search.py`).
            self.look_at_docs()
            try:
                while await self._embed_some() or await self._embed_docs():
                    await asyncio.sleep(0)
            except Exception as e:
                # Those named and not embedded are found by looking through every message later.
                self._embedded_all = None
                said = str(e) if expected(e) else f"{type(e).__name__}: {e}"
                if said != self._embed_failed:
                    self._embed_failed = said
                    self.log.warning(f"Couldn't embed chats for search: {said}", source="jig")

    async def _embed_some(self) -> int:
        """Embed a few messages: those named first, else, while nothing runs, any not embedded
        with the model. How many were embedded; 0 when there are none to do now."""
        model = self._embedder()
        if model is None:
            if self._to_embed:
                # Found by looking through every message once there's a model.
                self._to_embed.clear()
                self._embedded_all = None
            return 0
        with self._db():
            if self._to_embed:
                named, self._to_embed = self._to_embed[:BATCH], self._to_embed[BATCH:]
                found = await self.chats.unembedded(model, BATCH, named)
            elif self._embedded_all != model and self._idle():
                found = await self.chats.unembedded(model, BATCH)
                if not found:
                    self._embedded_all = model
            else:
                return 0
        for m in found:
            chunks = []
            for text in split_chunks(m["content"], CHUNK_SIZE, CHUNK_OVERLAP):
                chunks.append((text, await self.embed(model, text)))
            with self._db():
                await self.chats.keep_chunks(m["id"], model, chunks)
        self._embed_failed = ""
        return len(found) or len(self._to_embed)

    async def search_chat_history(
        self,
        query: str,
        by: str = "words",
        chat: str = "",
        agent: str = "",
        limit: int = 5,
        around: int = 1,
        within: float = 0.0,
        download: bool = True,
        leave_out: list[str] | None = None,
    ) -> dict[str, Any]:
        """Messages said in chats (not tool traffic or temporary chats, but a temporary `chat`
        searched by itself) found by the words of `query`, its meaning, or both, the best
        `limit`, in one chat, an agent's, or every one: `found`, each hit with its chat and
        `distance` (none for words alone) and up to `around` messages either side, and `chats`,
        the chats they're in, best first. `within` keeps those at most that cosine distance
        (0: any); without `download`, JIG's own embedding model isn't downloaded for it, and
        meaning finds nothing until it is. Messages in `leave_out`, by id, aren't found or
        brought along, such as those a model is already sent."""
        if by not in BY:
            raise Invalid("By is one of {list}, not {by}", list=", ".join(BY), by=repr(by))
        limit = max(1, min(int(limit), 100))
        around = max(0, min(int(around), 10))
        query = query.strip()
        if not query:
            return {"found": [], "chats": []}
        out = set(leave_out or [])
        # More are asked for than wanted: a message has a chunk or more, and some are left out.
        asked = (limit + len(out)) * 4
        with self._db():
            if chat and await self.chats.get(chat) is None:
                raise NotFound("no chat {chat}", chat=repr(chat))
            worded = (
                await self.chats.with_words(query, asked, chat, agent) if by != "meaning" else []
            )
        meant: list[dict[str, Any]] = []
        model = self.used_models()["embedding"] if download else self._embedder()
        if by != "words" and model is not None:
            vector = await self.embed(model, query)
            with self._db():
                meant = await self.chats.near(model, vector, asked, chat, agent)
            if within > 0:
                meant = [m for m in meant if m["distance"] <= within]
        hits = [h for h in fused(worded, meant) if h["id"] not in out][:limit]
        with self._db():
            groups = await self.chats.around(hits, around)
            listed = await self.chats.chats_of(list(dict.fromkeys(h["chat"] for h in hits)))
        names = {a.key: a.name for a, _ in self.agents.list()}
        for c in listed:
            c["agent_name"] = names.get(c["agent"])
            c["running"] = c["id"] in self.turns
        seen: set[str] = set()
        found = []
        for g in groups:
            for m in g:
                if m["id"] not in seen and m["id"] not in out:
                    seen.add(m["id"])
                    found.append({k: v for k, v in m.items() if k != "branch"})
        return {"found": found, "chats": listed}


def expected(e: Exception) -> bool:
    """A failure the user can do something about (a model missing or failing), said as it is;
    any other is a bug, said with its type."""
    return isinstance(e, Unavailable | Invalid | NotFound | providers.ProviderError)


def fused(worded: list[dict[str, Any]], meant: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Both ways' hits, best first: one way's in its order, or both's by reciprocal rank."""
    if not worded or not meant:
        return [{"distance": None, **m} for m in worded or meant]
    score: dict[str, float] = {}
    by_id: dict[str, dict[str, Any]] = {}
    for hits in (meant, worded):
        for rank, m in enumerate(hits):
            score[m["id"]] = score.get(m["id"], 0.0) + 1 / (RRF + rank)
            by_id.setdefault(m["id"], {"distance": None, **m})
    return [by_id[k] for k in sorted(score, key=lambda k: -score[k])]
