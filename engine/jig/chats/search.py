"""Search Chat History's finding (docs/ai/context.md#search-by-meaning): messages and summaries
found by their words or by their chunks' vectors, in the conversations shown (not a branch left),
and each message's neighbours along its `follows` edges. A summary found is as the conversation
shows it (`summary_json`), with none around it, as it stands for what came before."""

from __future__ import annotations

from typing import Any

from .. import matching
from ..database import plain
from .chunks import SAID, _Chunks, vector_field
from .rows import _key, chat_json, rid
from .summaries import summary_json

# Steps taken past tool traffic for each neighbour said, before giving up on finding one.
STEPS_PER = 10
# The most words of a query looked for: each is a condition, and a long message as the query
# (Dynamic Context's) would nest them deeper than the database allows.
MOST_WORDS = 32
FIELDS = "id, chat, seq, branch, role, content"
SUMMARY_FIELDS = "id, chat, after, branch, content, covers, created"


def _found_json(r: dict[str, Any]) -> dict[str, Any]:
    r = plain(r)
    return {
        "id": str(r["id"]).removeprefix("message:"),
        "chat": str(r.get("chat") or "").removeprefix("chat:"),
        "seq": r.get("seq", 0),
        "role": r.get("role") or "user",
        "content": r.get("content") or "",
        "branch": r.get("branch"),
    }


def _summary_found(r: dict[str, Any]) -> dict[str, Any]:
    found = summary_json(r)
    del found["at"]
    return {**found, "chat": str(plain(r.get("chat")) or "").removeprefix("chat:")}


def _keys(ids: Any) -> list[str]:
    return [str(plain(x)).removeprefix("message:") for x in ids or []]


class _Search(_Chunks):
    async def _scope(self, chat: str, agent: str, variables: dict[str, Any]) -> str:
        """The condition for the chats searched: one chat, an agent's (found first, since
        following each record's chat to its agent is slow), or every one kept."""
        if chat:
            variables["chat"] = rid("chat", _key(chat))
            return "chat = $chat"
        if agent:
            variables["chats"] = await self._run(
                "SELECT VALUE id FROM chat WHERE agent = $agent AND temporary = false",
                {"agent": agent},
            )
            return "chat IN $chats"
        return "chat.temporary = false"

    async def _shown_only(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Those on the conversations shown: a branch left (an earlier version) isn't searched."""
        chats = [rid("chat", k) for k in {r["chat"] for r in rows if r["chat"]}]
        if not chats:
            return rows
        left = await self._run(
            "SELECT VALUE id FROM branch WHERE chat IN $chats AND left != NONE", {"chats": chats}
        )
        gone = {str(plain(b)).removeprefix("branch:") for b in left or []}
        return [r for r in rows if r["branch"] not in gone]

    async def with_words(
        self, query: str, limit: int, chat: str = "", agent: str = ""
    ) -> list[dict[str, Any]]:
        """Messages said (not tool traffic) and summaries with every word of `query` in them, its
        first `MOST_WORDS` different ones, newest first."""
        words = list(dict.fromkeys(matching.query_words(query)))[:MOST_WORDS]
        if not words:
            return []
        variables: dict[str, Any] = {"said": SAID}
        cond = [await self._scope(chat, agent, variables)]
        for i, w in enumerate(words):
            variables[f"w{i}"] = w
            cond.append(f"string::lowercase(content ?? '') CONTAINS $w{i}")
        where, most = " AND ".join(cond), max(1, int(limit))
        said = await self._run(
            f"SELECT {FIELDS}, at FROM message WHERE role IN $said AND {where} "
            f"ORDER BY at DESC LIMIT {most}",
            variables,
        )
        summed = await self._run(
            f"SELECT {SUMMARY_FIELDS} FROM summary WHERE {where} ORDER BY created DESC "
            f"LIMIT {most}",
            variables,
        )
        dated = [(r["at"], _found_json(r)) for r in said or []]
        dated += [(r["created"], _summary_found(r)) for r in summed or []]
        dated.sort(key=lambda d: d[0], reverse=True)
        return await self._shown_only([f for _, f in dated[:most]])

    async def near(
        self, model: str, vector: list[float], limit: int, chat: str = "", agent: str = ""
    ) -> list[dict[str, Any]]:
        """Messages and summaries whose chunks embedded with `model` are nearest `vector`,
        nearest first, each with its nearest chunk's cosine `distance`. None before any chunk of
        its length."""
        field = vector_field(len(vector))
        info = await self._run("INFO FOR TABLE message_chunk") or {}
        if f"message_chunk_{field}" not in (info.get("indexes") or {}):
            return []
        variables: dict[str, Any] = {"model": model, "q": [float(x) for x in vector]}
        scope = await self._scope(chat, agent, variables)
        # A message has a chunk or more, so more are asked for than messages wanted.
        k = max(1, int(limit)) * 4
        rows = await self._run(
            f"SELECT message, vector::distance::knn() AS distance FROM message_chunk "
            f"WHERE model = $model AND {scope} AND {field} <|{k},{max(40, k)}|> $q "
            f"ORDER BY distance",
            variables,
        )
        best: dict[str, float] = {}
        for r in rows or []:
            m = str(plain(r["message"]))
            best.setdefault(m, float(r.get("distance") or 0.0))
        if not best:
            return []
        tables = [m.partition(":") for m in best]
        said = [rid(t, k) for t, _, k in tables if t == "message"]
        summed = [rid(t, k) for t, _, k in tables if t == "summary"]
        got: dict[str, dict[str, Any]] = {}
        if said:
            rows = await self._run(f"SELECT {FIELDS} FROM $ids", {"ids": said})
            got.update({f"message:{f['id']}": f for f in map(_found_json, rows or [])})
        if summed:
            rows = await self._run(f"SELECT {SUMMARY_FIELDS} FROM $ids", {"ids": summed})
            got.update({f"summary:{f['id']}": f for f in map(_summary_found, rows or [])})
        out = []
        for m, d in best.items():
            if (f := got.get(m)) is not None:
                out.append({**f, "distance": d})
        return await self._shown_only(out)

    async def around(self, found: list[dict[str, Any]], n: int) -> list[list[dict[str, Any]]]:
        """Each found message with up to `n` said before and after it along its `follows`
        edges, on the conversation shown, in order: a reply comes with what it answered."""
        if n <= 0 or not found:
            return [[f] for f in found]
        rows = {f["id"]: f for f in found}
        summaries = {f["id"] for f in found if "summary" in f}
        # Each message's neighbours before and after (versions beside each other share one
        # before), and which are on the conversation shown.
        links: dict[str, tuple[list[str], list[str]]] = {}
        shown: set[str] = set()

        async def fetch(keys: list[str]) -> None:
            keys = [k for k in dict.fromkeys(keys) if k not in links]
            if not keys:
                return
            got = await self._run(
                f"SELECT {FIELDS}, ->follows->message AS before, <-follows<-message AS after "
                "FROM $ids",
                {"ids": [rid("message", k) for k in keys]},
            )
            listed = [_found_json(r) for r in got or []]
            shown.update(f["id"] for f in await self._shown_only(listed))
            for r, f in zip(got or [], listed, strict=True):
                rows.setdefault(f["id"], f)
                ids = [_keys(r.get(k)) for k in ("before", "after")]
                links[f["id"]] = (ids[0], ids[1])

        def said(key: str) -> bool:
            return rows[key]["role"] in SAID and bool(rows[key]["content"])

        await fetch([k for k in rows if k not in summaries])
        # Each hit's chain back and ahead, and how many said each side has.
        chains = [([f["id"]], [f["id"]]) for f in found]
        counts = [[0, 0] for _ in found]
        for _ in range(n * STEPS_PER):
            ends = [
                (c, i)
                for c, k in zip(chains, counts, strict=True)
                for i in (0, 1)
                if k[i] < n and c[i][-1] in links
            ]
            await fetch([x for c, i in ends for x in links[c[i][-1]][i]])
            moved = False
            for c, k in zip(chains, counts, strict=True):
                for i in (0, 1):
                    if k[i] >= n or c[i][-1] not in links:
                        continue
                    nxt = next((x for x in links[c[i][-1]][i] if x in shown), None)
                    if nxt is None or nxt in c[i]:
                        k[i] = n
                        continue
                    c[i].append(nxt)
                    k[i] += said(nxt)
                    moved = True
            if not moved:
                break
        return [[rows[x] for x in [*reversed(b[1:]), *a] if said(x)] for b, a in chains]

    async def chats_of(self, chat_ids: list[str]) -> list[dict[str, Any]]:
        """These chats, in this order, those gone left out."""
        if not chat_ids:
            return []
        rows = await self._run(
            "SELECT * FROM $ids", {"ids": [rid("chat", _key(c)) for c in chat_ids]}
        )
        by = {c["id"]: c for c in (chat_json(r) for r in rows or [])}
        return [by[c] for c in chat_ids if c in by]
