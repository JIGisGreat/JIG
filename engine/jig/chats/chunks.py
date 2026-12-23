"""Messages and summaries embedded, for search by meaning (docs/ai/context.md#search-by-meaning).

A `message_chunk` record is a piece of a message's text, or a summary's, with its vector: its
chat, its message or summary (`message`, and a `chunk_of` edge to it), its place in that text
(`n`), the model that embedded it, and the vector in a field named for its dimensions (`v768`),
each such field with an HNSW index of its own, since an index holds vectors of one length. A
message or summary embedded has the model it was embedded with (`embedded`), so one that hasn't
been, or was with another model, is found to embed. A summary is named `summary:<key>` here, a
message by its key alone.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..database import plain
from .rows import new_key, rid
from .summaries import _Summaries

# What's embedded: what the user and the agent said, not tool traffic.
SAID = ["user", "assistant"]


def vector_field(dimensions: int) -> str:
    return f"v{int(dimensions)}"


def _thing(key: str) -> Any:
    """The record a key names: `summary:<key>` a summary, a key alone a message; None for one
    that isn't a key."""
    table, _, k = key.rpartition(":")
    if table not in ("", "summary") or not k.isalnum():
        return None
    return rid(table or "message", k)


class _Chunks(_Summaries):
    async def unembedded(
        self, model: str, limit: int, ids: list[str] | None = None
    ) -> list[dict[str, Any]]:
        """Messages and summaries to embed with `model`, at most `limit`, each `{id, content}`:
        what was said and summarized in chats that aren't temporary, not embedded with it yet,
        messages first; with `ids`, only those, read by their ids rather than found among every
        one."""
        variables: dict[str, Any] = {"model": model, "said": SAID}
        sources = ["message", "summary"]
        if ids is not None:
            keys = [str(i).removeprefix("message:") for i in ids]
            variables["ids"] = [_thing(k) for k in keys if _thing(k) is not None]
            sources = ["$ids"]
        rows: list[Any] = []
        for source in sources:
            left = max(1, int(limit)) - len(rows)
            if left <= 0:
                break
            said = "AND (role IN $said OR record::tb(id) = 'summary') "
            said = "" if source == "summary" else said
            rows += (
                await self._run(
                    f"SELECT id, content FROM {source} WHERE embedded != $model {said}"
                    f"AND chat.temporary = false LIMIT {left}",
                    variables,
                )
                or []
            )
        return [
            {"id": str(plain(r["id"])).removeprefix("message:"), "content": r.get("content") or ""}
            for r in rows
        ]

    async def keep_chunks(
        self, message_id: str, model: str, chunks: list[tuple[str, list[float]]]
    ) -> bool:
        """Keep a message's chunks, or a summary's (`summary:<key>`), each its text and vector,
        embedded with `model`, in place of any it had. False when it's gone (its chat deleted
        meanwhile). One call to the database, as the chunks are kept one at a time (F3aa)."""
        m = _thing(str(message_id).removeprefix("message:"))
        if m is None:
            return False
        by_length: dict[int, list[dict[str, Any]]] = {}
        for i, (text, v) in enumerate(chunks):
            made = {"key": new_key(), "n": i, "text": text, "v": [float(x) for x in v]}
            by_length.setdefault(len(v), []).append(made)
        steps = []
        for d in sorted(by_length):
            field = vector_field(d)
            steps.append(
                f"DEFINE INDEX IF NOT EXISTS message_chunk_{field} ON message_chunk "
                f"FIELDS {field} HNSW DIMENSION {d} DIST COSINE;"
            )
        # A message embedded before has its old chunks deleted, their edges going with them.
        steps.append(
            "LET $chat = $m.chat; IF $chat != NONE { "
            "IF $m.embedded != NONE { DELETE message_chunk WHERE message = $m RETURN NONE; };"
        )
        for d in sorted(by_length):
            steps.append(
                f"FOR $c IN $made{d} {{ LET $k = type::record('message_chunk', $c.key); "
                "CREATE $k SET chat = $chat, message = $m, n = $c.n, text = $c.text, "
                f"model = $model, created = $now, {vector_field(d)} = $c.v RETURN NONE; "
                "RELATE $k->chunk_of->$m RETURN NONE; };"
            )
        steps.append("UPDATE $m SET embedded = $model RETURN NONE; }; RETURN $chat != NONE")
        variables: dict[str, Any] = {"m": m, "model": model, "now": datetime.now(UTC)}
        variables.update({f"made{d}": made for d, made in by_length.items()})
        return bool(await self._run(" ".join(steps), variables))
