"""A chat's summaries (docs/ai/context.md#summaries).

A `summary` record stands for the messages before it: its chat, its text, the ids it covers
(`covers`, messages and earlier summaries, each with a `summarizes` edge too), and its place,
after the message `after` on `branch`, the branch that message is on. A fork that moves that
message to a branch of its own moves the summary with it, so a summary is seen wherever what it
covers is. The conversation shown has each one after the message it's placed after.
"""

from __future__ import annotations

from typing import Any

from ..database import plain
from .history import _History
from .rows import PAGE, new_key, rid


def summary_json(row: dict[str, Any]) -> dict[str, Any]:
    """A summary as the conversation lists it: a user's message that says it's a summary, with
    the ids it covers, its `seq` the message's it's placed after."""
    r = plain(row)
    return {
        "id": str(r.get("id", "")).removeprefix("summary:"),
        "seq": r.get("after", 0),
        "branch": r.get("branch") or None,
        "at": r.get("created"),
        "role": "user",
        "content": r.get("content") or "",
        "summary": {"covers": list(r.get("covers") or [])},
    }


class _Summaries(_History):
    async def messages(
        self, chat_id: str, limit: int = PAGE, before: int | None = None
    ) -> list[dict[str, Any]]:
        """The conversation shown, as `_History.messages`, with its summaries placed among
        the messages listed: each after the message it's placed after."""
        out = await super().messages(chat_id, limit, before)
        if not out:
            return out
        s = await self._shown(chat_id)
        rows = await self._run(
            "SELECT * FROM summary WHERE chat = type::record($table, $key) AND after >= $lo "
            "AND after <= $hi ORDER BY created",
            {**s.thing, "lo": out[0]["seq"], "hi": out[-1]["seq"]},
        )
        placed: dict[int, list[dict[str, Any]]] = {}
        for r in rows or []:
            got = summary_json(r)
            if got["branch"] == s.on(got["seq"]):
                placed.setdefault(got["seq"], []).append(got)
        if not placed:
            return out
        listed: list[dict[str, Any]] = []
        for m in out:
            listed.append(m)
            listed += placed.pop(m["seq"], [])
        return listed

    async def summarize(
        self, chat_id: str, content: str, covers: list[str]
    ) -> dict[str, Any] | None:
        """Keep a summary of the shown conversation's messages and summaries with the ids
        `covers`, placed after the last message it covers. One that covers none of this chat's
        has no place and isn't kept."""
        s = await self._shown(chat_id)
        keys = [str(c).removeprefix("message:").removeprefix("summary:") for c in covers]
        chat = rid("chat", s.thing["key"])
        said = await self._run(
            "SELECT id, seq FROM message WHERE chat = $chat AND id IN $ids",
            {"chat": chat, "ids": [rid("message", k) for k in keys if k.isalnum()]},
        )
        earlier = await self._run(
            "SELECT id, after FROM summary WHERE chat = $chat AND id IN $ids",
            {"chat": chat, "ids": [rid("summary", k) for k in keys if k.isalnum()]},
        )
        ends = [m["seq"] for m in said or []] + [e["after"] for e in earlier or []]
        if not ends:
            return None
        after = max(ends)
        targets = [m["id"] for m in said or []] + [e["id"] for e in earlier or []]
        found = {str(plain(t)).split(":", 1)[1] for t in targets}
        rows = await self._run(
            "LET $s = type::record('summary', $skey); "
            "CREATE $s SET chat = $chat, branch = $branch, after = $after, content = $content, "
            "covers = $covers, created = time::now() RETURN NONE; "
            "FOR $t IN $targets { RELATE $s->summarizes->$t RETURN NONE; }; SELECT * FROM $s",
            {
                "skey": new_key(),
                "chat": chat,
                "branch": s.on(after),
                "after": after,
                "content": content,
                "covers": [k for k in dict.fromkeys(keys) if k in found],
                "targets": targets,
            },
        )
        return summary_json(rows[0])

    async def summaries(self, chat_id: str) -> list[dict[str, Any]]:
        """All of a chat's summaries, on every branch, oldest first."""
        rows = await self._run(
            "SELECT * FROM summary WHERE chat = type::record($table, $key) ORDER BY created",
            self._thing(chat_id),
        )
        return [summary_json(r) for r in rows or []]
