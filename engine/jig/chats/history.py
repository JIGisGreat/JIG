"""A chat's messages, kept as a graph with branches (docs/ai/context.md#history-as-a-graph).

Each message names its branch and follows the one before it (a `follows` edge). A `branch`
record has its chat, the branch it left (`parent`), the `seq` its first message has (`at`), and
`left`, when it stopped being shown. Branches are kept as a tree's segments: a fork splits the
branch it's on, so a branch's children all start just after its last message, and the
conversation shown is whole branches, the chat's `branch` and its ancestors, read a query per
branch rather than a walk per message.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..database import NotFoundError, plain
from .conversations import _Conversations
from .rows import PAGE, branch_json, message_data, message_json, new_key, rid

# Edges written in one statement, when a chat's are made all at once.
EDGES = 500


def path(branches: dict[str, dict[str, Any]], leaf: str | None) -> list[str]:
    """A branch and its ancestors, the branch first."""
    out: list[str] = []
    while leaf is not None and leaf in branches and leaf not in out:
        out.append(leaf)
        leaf = branches[leaf]["parent"]
    return out


class _Shown:
    """A chat as its history is read: the chat, its branches by id, and the path shown."""

    def __init__(self, thing: dict[str, Any], branches: dict[str, dict[str, Any]], leaf: str):
        self.thing = thing
        self.branches = branches
        self.path = path(branches, leaf)

    def on(self, seq: int) -> str:
        """The branch of the conversation shown that its message `seq` is on."""
        return next((k for k in self.path if self.branches[k]["at"] <= seq), self.path[-1])


class _History(_Conversations):
    async def get(self, chat_id: str) -> dict[str, Any] | None:
        chat = await super().get(chat_id)
        if chat is not None:
            chat["messages"] = await self.count(chat_id)
        return chat

    async def _shown(self, chat_id: str) -> _Shown:
        thing = self._thing(chat_id)
        leaf = await self._run("SELECT VALUE branch FROM type::record($table, $key)", thing)
        if not leaf:
            raise NotFoundError("no chat {chat_id}", chat_id=repr(chat_id))
        if leaf[0] is None:
            # A chat from before branches, met before start-up gave it its own.
            await self._link_chat(thing)
            return await self._shown(chat_id)
        rows = await self._run(
            "SELECT * FROM branch WHERE chat = type::record($table, $key) ORDER BY created", thing
        )
        branches = {b["id"]: b for b in (branch_json(r) for r in rows or [])}
        return _Shown(thing, branches, leaf[0])

    async def _page(self, s: _Shown, limit: int, before: int | None) -> list[dict[str, Any]]:
        """The shown conversation's last `limit` messages before `before`, newest first."""
        rows: list[dict[str, Any]] = []
        upper: int | None = None  # where the branch below (shown) starts
        for key in s.path:
            cap = upper if before is None else before if upper is None else min(upper, before)
            starts = s.branches[key]["at"]
            upper = starts
            if cap is not None and cap <= starts:
                continue
            cond = "branch = $b" + (" AND seq < $cap" if cap is not None else "")
            got = await self._run(
                f"SELECT * FROM message WHERE {cond} ORDER BY seq DESC LIMIT {limit - len(rows)}",
                {"b": key, "cap": cap},
            )
            rows += got or []
            if len(rows) >= limit:
                break
        return [message_json(r) for r in rows]

    async def messages(
        self, chat_id: str, limit: int = PAGE, before: int | None = None
    ) -> list[dict[str, Any]]:
        """The conversation shown, in order: the last `limit`, or the last `limit` before
        `before`. A message with versions beside it (a branch's first) lists their branches,
        its own among them (`versions`)."""
        s = await self._shown(chat_id)
        out = list(reversed(await self._page(s, max(1, min(int(limit or PAGE), 5000)), before)))
        await self._versions(s, out)
        return out

    async def _versions(self, s: _Shown, messages: list[dict[str, Any]]) -> None:
        kids: dict[str, list[str]] = {}
        for key, b in s.branches.items():
            if b["parent"] is not None:
                kids.setdefault(b["parent"], []).append(key)
        said: dict[str, bool] = {}  # whether a branch has messages: one waiting for a reply hasn't
        for m in messages:
            b = s.branches.get(m.get("branch") or "")
            if b is None or b["parent"] is None or m["seq"] != b["at"]:
                continue
            versions = []
            for k in kids.get(b["parent"], []):
                if k not in said:
                    said[k] = k == m["branch"] or bool(
                        await self._run(
                            "SELECT VALUE id FROM message WHERE branch = $b LIMIT 1", {"b": k}
                        )
                    )
                if said[k]:
                    versions.append(k)
            if len(versions) > 1:
                m["versions"] = versions

    async def count(self, chat_id: str) -> int:
        """How many messages the conversation shown has."""
        s = await self._shown(chat_id)
        total, upper = 0, None
        for key in s.path:
            rows = await self._run(
                "SELECT count() FROM message WHERE branch = $b"
                + (" AND seq < $cap" if upper is not None else "")
                + " GROUP ALL",
                {"b": key, "cap": upper},
            )
            total += rows[0]["count"] if rows else 0
            upper = s.branches[key]["at"]
        return total

    async def message(self, chat_id: str, message_id: str) -> dict[str, Any] | None:
        rows = await self._run(
            "SELECT * FROM type::record('message', $mkey) WHERE chat = type::record($table, $key)",
            {**self._thing(chat_id), "mkey": str(message_id).removeprefix("message:")},
        )
        return message_json(rows[0]) if rows else None

    async def set_widgets(self, chat_id: str, message_id: str, widgets: list[dict]) -> None:
        """Change what a message's widgets keep, as Keep as Widget does (the rest stays)."""
        data = message_data({"widgets": widgets})
        await self._run(
            "UPDATE type::record('message', $mkey) SET widgets = $w"
            " WHERE chat = type::record($table, $key) RETURN NONE",
            {
                **self._thing(chat_id),
                "mkey": message_id.removeprefix("message:"),
                "w": data["widgets"],
            },
        )

    async def append(self, chat_id: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Add messages after the last one shown, each following the one before, and mark the
        chat used."""
        s = await self._shown(chat_id)
        last = await self._page(s, 1, None)
        prev = rid("message", last[0]["id"]) if last else None
        seq = last[0]["seq"] if last else 0
        chat = rid("chat", s.thing["key"])
        out = []
        for m in messages:
            seq += 1
            data = message_data(m)
            data.update(chat=chat, branch=s.path[0], seq=seq, at=datetime.now(UTC))
            rows = await self._run(
                "LET $m = type::record('message', $mkey); CREATE $m CONTENT $data RETURN NONE; "
                "IF $prev != NONE { RELATE $m->follows->$prev RETURN NONE }; SELECT * FROM $m",
                {"mkey": new_key(), "data": data, "prev": prev},
            )
            out.append(message_json(rows[0]))
            prev = rid("message", out[-1]["id"])
        await self._run("UPDATE type::record($table, $key) SET updated = time::now()", s.thing)
        return out

    async def fork(self, chat_id: str, seq: int, branch: str | None = None) -> str | None:
        """Start a branch beside the shown conversation's message `seq` and what follows it, for
        an edit or a regenerated reply, and show it; the next message appended goes there. With
        `branch`, the message there must be on it. Nothing shown at `seq` (a reply that never
        came) needs no branch. Returns the new branch's id."""
        s = await self._shown(chat_id)
        on = s.on(seq)
        if branch is not None and branch != on:
            raise NotFoundError("that message isn't in the conversation shown")
        last = await self._page(s, 1, None)
        if not last or last[0]["seq"] < seq:
            return None
        leaf = s.path[0]
        b = s.branches[on]
        if seq == b["at"] and b["parent"] is not None:
            parent = b["parent"]  # a version beside this branch's first message
        else:
            # Split the branch: what's from `seq` on, and its branches, go to a branch of their own.
            rest = new_key()
            await self._run(
                "UPDATE branch SET parent = $rest WHERE parent = $on RETURN NONE; "
                "CREATE type::record('branch', $rest) SET chat = $chat, parent = $on, at = $seq, "
                "created = time::now() RETURN NONE; "
                "UPDATE message SET branch = $rest WHERE branch = $on AND seq >= $seq RETURN NONE; "
                # A summary goes with the message it's placed after (`summaries.py`).
                "UPDATE summary SET branch = $rest WHERE branch = $on AND after >= $seq "
                "RETURN NONE",
                {"rest": rest, "on": on, "seq": seq, "chat": rid("chat", s.thing["key"])},
            )
            s.branches[rest] = {"id": rest, "parent": on, "at": seq, "left": None, "created": None}
            for k, kb in s.branches.items():
                if kb["parent"] == on and k != rest:
                    kb["parent"] = rest
            leaf = rest if leaf == on else leaf
            parent = on
        new = new_key()
        await self._run(
            "CREATE type::record('branch', $new) SET chat = $chat, parent = $parent, at = $seq, "
            "created = time::now() RETURN NONE",
            {"new": new, "parent": parent, "seq": seq, "chat": rid("chat", s.thing["key"])},
        )
        s.branches[new] = {"id": new, "parent": parent, "at": seq, "left": None, "created": None}
        await self._switch(s, leaf, new)
        return new

    async def show(self, chat_id: str, branch: str) -> str:
        """Show a branch: the one it ends in that was shown last (docs/ai/context.md#branches).
        Returns the branch shown."""
        s = await self._shown(chat_id)
        key = str(branch or "").strip().removeprefix("branch:")
        if key not in s.branches:
            raise NotFoundError("this chat has no branch {branch}", branch=repr(branch))
        while kids := [k for k, b in s.branches.items() if b["parent"] == key]:
            # Shown now (no `left`), else left last, else made last.
            key = max(kids, key=lambda k: (s.branches[k]["left"] is None, _when(s.branches[k])))
        await self._switch(s, s.path[0], key)
        return key

    async def _switch(self, s: _Shown, was: str, leaf: str) -> None:
        """Show `leaf`: the branches no longer shown start their time, those shown stop it."""
        shown = path(s.branches, leaf)
        gone = [rid("branch", k) for k in path(s.branches, was) if k not in shown]
        await self._run(
            "UPDATE type::record($table, $key) SET branch = $leaf RETURN NONE; "
            "UPDATE $gone SET left = time::now() RETURN NONE; "
            "UPDATE $shown SET left = NONE RETURN NONE",
            {**s.thing, "leaf": leaf, "gone": gone, "shown": [rid("branch", k) for k in shown]},
        )

    async def branches(self, chat_id: str) -> list[dict[str, Any]]:
        """A chat's branches, oldest first."""
        return list((await self._shown(chat_id)).branches.values())

    async def clear_left(self, before: datetime) -> dict[str, int]:
        """Delete the branches that stopped being shown before a time, with their messages,
        summaries and chunks, whose edges go with them (docs/ai/context.md#branches). A branch
        is kept while one that leaves it is. Returns how many went, by chat."""
        rows = await self._run(
            "SELECT id, chat FROM branch WHERE left != NONE AND left < $before", {"before": before}
        )
        by_chat: dict[str, set[str]] = {}
        for r in rows or []:
            r = plain(r)
            by_chat.setdefault(str(r["chat"]), set()).add(str(r["id"]).removeprefix("branch:"))
        out: dict[str, int] = {}
        for chat, old in by_chat.items():
            cid = chat.removeprefix("chat:")
            branches = (await self._shown(cid)).branches
            kept: set[str] = set()
            for key in branches.keys() - old:
                kept.update(path(branches, key))
            gone = sorted(old - kept)
            if not gone:
                continue
            await self._run(
                "FOR $b IN $keys { DELETE message_chunk WHERE message IN "
                "(SELECT VALUE id FROM message WHERE branch = $b) RETURN NONE; "
                "DELETE message_chunk WHERE message IN "
                "(SELECT VALUE id FROM summary WHERE branch = $b) RETURN NONE; "
                "DELETE message WHERE branch = $b RETURN NONE; "
                "DELETE summary WHERE branch = $b RETURN NONE; }; "
                "DELETE $ids RETURN NONE",
                {"keys": gone, "ids": [rid("branch", k) for k in gone]},
            )
            out[cid] = len(gone)
        return out

    # ── Chats from before branches, and backups ──────────────────────────────

    async def link(self) -> int:
        """At start-up: give chats from before branches a branch each, with every message on it
        following the one before. Returns how many were given theirs."""
        rows = await self._run("SELECT VALUE id FROM chat WHERE branch = NONE")
        for found in rows or []:
            await self._link_chat(self._thing(str(plain(found))))
        return len(rows or [])

    async def _link_chat(self, thing: dict[str, Any]) -> None:
        """Put a chat's messages that have no branch on a root branch shown, and link them."""
        root = new_key()
        await self._run(
            "LET $c = type::record($table, $key); "
            "CREATE type::record('branch', $root) SET chat = $c, at = 1, created = time::now() "
            "RETURN NONE; UPDATE message SET branch = $root WHERE chat = $c AND branch = NONE "
            "RETURN NONE; UPDATE $c SET branch = $root RETURN NONE",
            {**thing, "root": root},
        )
        await self._relink(thing)

    async def _relink(self, thing: dict[str, Any]) -> None:
        """Make a chat's `follows` edges from its branches: each message follows the one before
        it on its branch, or on the branch it left."""
        rows = await self._run(
            "SELECT * FROM branch WHERE chat = type::record($table, $key)", thing
        )
        branches = {b["id"]: b for b in (branch_json(r) for r in rows or [])}
        said = await self._run(
            "SELECT id, branch, seq FROM message WHERE chat = type::record($table, $key)", thing
        )
        at = {(m["branch"], m["seq"]): m["id"] for m in said or []}
        edges = []
        for m in said or []:
            b, s = m["branch"], m["seq"] - 1
            while b in branches and s >= 1:
                if s >= branches[b]["at"]:
                    if (b, s) in at:
                        edges.append({"in": m["id"], "out": at[(b, s)]})
                    break
                b = branches[b]["parent"]
        for i in range(0, len(edges), EDGES):
            await self._run(
                "INSERT RELATION INTO follows $edges RETURN NONE", {"edges": edges[i : i + EDGES]}
            )


def _when(b: dict[str, Any]) -> str:
    return str(b["left"] or b["created"] or "")
