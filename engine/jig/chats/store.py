"""The `ChatStore`: chats with their folders, and what backups read and restore."""

from __future__ import annotations

from typing import Any

from ..database import NotFoundError, plain
from .rows import (
    BLUR,
    DIM,
    _key,
    branch_json,
    chat_json,
    folder_json,
    message_data,
    message_json,
    new_key,
    rid,
    shown,
)
from .search import _Search


class ChatStore(_Search):
    """Chats and their messages, folders, and backups."""

    # ── Folders ──────────────────────────────────────────────────────────────

    async def folders(self) -> list[dict[str, Any]]:
        rows = await self._run("SELECT * FROM chat_folder ORDER BY created")
        return [folder_json(r) for r in rows or []]

    async def create_folder(
        self, name: str, parent: str | None = None, key: str | None = None
    ) -> dict[str, Any]:
        """A new folder, inside `parent` if given; `key` brings one back with its old id."""
        rows = await self._run(
            "CREATE type::record('chat_folder', $key) SET name = $name, parent = $parent, "
            "created = time::now()",
            {
                "key": _key(key, "chat_folder") if key else new_key(),
                "name": name,
                "parent": parent,
            },
        )
        return folder_json(rows[0])

    async def update_folder(self, folder_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {k: v for k, v in fields.items() if k in ("name", "parent")}
        rows = await self._run(
            "UPDATE type::record('chat_folder', $key) MERGE $data RETURN AFTER",
            {"key": _key(folder_id, "chat_folder"), "data": allowed},
        )
        if not rows:
            raise NotFoundError("no folder {folder_id}", folder_id=repr(folder_id))
        return folder_json(rows[0])

    async def delete_folder(self, folder_id: str) -> dict[str, Any]:
        """Delete a folder. What was in it (chats and folders) moves to its parent; returns the
        folder with the ids of what moved, `chats` and `folders`."""
        key = _key(folder_id, "chat_folder")
        rows = await self._run("SELECT * FROM type::record('chat_folder', $key)", {"key": key})
        if not rows:
            raise NotFoundError("no folder {folder_id}", folder_id=repr(folder_id))
        folder = folder_json(rows[0])
        moved = {"key": key, "parent": folder["parent"]}
        chats = await self._run(
            "UPDATE chat SET folder = $parent WHERE folder = $key RETURN VALUE id", moved
        )
        folders = await self._run(
            "UPDATE chat_folder SET parent = $parent WHERE parent = $key RETURN VALUE id", moved
        )
        await self._run("DELETE type::record('chat_folder', $key)", {"key": key})
        folder["chats"] = [str(plain(c)).removeprefix("chat:") for c in chats or []]
        folder["folders"] = [str(plain(f)).removeprefix("chat_folder:") for f in folders or []]
        return folder

    # ── Backups (docs/library/sharing/exporting.md#backups-and-shared-packages) ─────────

    async def everything(self) -> dict[str, Any]:
        """What a backup carries: the folders, and every chat that isn't temporary with all its
        branches, messages and summaries, as JSON (times as ISO text)."""
        folders = await self.folders()
        rows = await self._run("SELECT * FROM chat WHERE temporary = false ORDER BY created")
        out = []
        for r in rows or []:
            chat = chat_json(r)
            msgs = await self._run(
                "SELECT * FROM message WHERE chat = $chat ORDER BY seq", {"chat": r["id"]}
            )
            chat["messages"] = [message_json(m) for m in msgs or []]
            branches = await self._run(
                "SELECT * FROM branch WHERE chat = $chat ORDER BY created", {"chat": r["id"]}
            )
            chat["branches"] = [branch_json(b) for b in branches or []]
            chat["summaries"] = await self.summaries(chat["id"])
            out.append(chat)
        return {"folders": folders, "chats": out}

    async def exists(self, chat_id: str) -> bool:
        return bool(
            await self._run("SELECT VALUE id FROM type::record($table, $key)", self._thing(chat_id))
        )

    async def folder_exists(self, folder_id: str) -> bool:
        return bool(
            await self._run(
                "SELECT VALUE id FROM type::record('chat_folder', $key)",
                {"key": _key(folder_id, "chat_folder")},
            )
        )

    async def restore_folder(self, f: dict[str, Any]) -> None:
        """Put back a folder from a backup, with its id."""
        await self._run(
            "UPSERT type::record('chat_folder', $key) CONTENT { name: $name, parent: $parent, "
            "created: <datetime>($created ?? time::now()) }",
            {
                "key": _key(f["id"], "chat_folder"),
                "name": str(f.get("name") or "Folder"),
                "parent": f.get("parent") or None,
                "created": f.get("created"),
            },
        )

    async def restore(self, chat: dict[str, Any]) -> None:
        """Put back a chat from a backup, with its id, branches, messages and summaries; one with
        its id goes first. Its branches get new ids, so a copy kept beside the chat doesn't share
        them; a backup from before branches has its messages put on one."""
        thing = self._thing(chat["id"])
        await self._run(
            "LET $c = type::record($table, $key); DELETE message WHERE chat = $c; "
            "DELETE summary WHERE chat = $c; DELETE message_chunk WHERE chat = $c; "
            "DELETE branch WHERE chat = $c; DELETE $c",
            thing,
        )
        given = [b for b in chat.get("branches") or [] if isinstance(b, dict) and b.get("id")]
        keys = {str(b["id"]): new_key() for b in given}
        await self._run(
            "CREATE type::record($table, $key) CONTENT { title: $title, agent: $agent, "
            "pinned: $pinned, temporary: false, folder: $folder, branch: $branch, "
            "background: $background, "
            "background_dim: $dim, background_blur: $blur, "
            "created: <datetime>($created ?? time::now()), "
            "updated: <datetime>($updated ?? time::now()) }",
            {
                **thing,
                "title": str(chat.get("title") or ""),
                "agent": str(chat.get("agent") or ""),
                "pinned": bool(chat.get("pinned")),
                "folder": chat.get("folder") or None,
                "branch": keys.get(str(chat.get("branch"))),
                "background": chat.get("background") or None,
                "dim": shown(chat.get("background_dim"), DIM),
                "blur": shown(chat.get("background_blur"), BLUR),
                "created": chat.get("created"),
                "updated": chat.get("updated"),
            },
        )
        parent = rid("chat", thing["key"])
        for b in given:
            await self._run(
                "CREATE type::record('branch', $bkey) CONTENT { chat: $chat, parent: $parent, "
                "at: $at, left: IF $left THEN <datetime>$left END, "
                "created: <datetime>($created ?? time::now()) }",
                {
                    "bkey": keys[str(b["id"])],
                    "chat": parent,
                    "parent": keys.get(str(b.get("parent"))),
                    "at": int(b.get("at") or 1),
                    "left": b.get("left"),
                    "created": b.get("created"),
                },
            )
        # Each message's and summary's id in the backup, and the record it is now.
        ids: dict[str, tuple[str, str]] = {}
        for i, m in enumerate(chat.get("messages") or []):
            ids[str(m.get("id"))] = ("message", mkey := new_key())
            data = message_data(m)
            data.update(chat=parent, seq=m.get("seq") or i + 1)
            if branch := keys.get(str(m.get("branch"))):
                data["branch"] = branch
            await self._run(
                "CREATE type::record('message', $mkey) CONTENT $data "
                "RETURN NONE; UPDATE type::record('message', $mkey) "
                "SET at = <datetime>($at ?? time::now()) RETURN NONE",
                {"mkey": mkey, "data": data, "at": m.get("at")},
            )
        if keys:
            await self._relink(thing)
        else:
            await self._link_chat(thing)
        for s in chat.get("summaries") or []:
            if isinstance(s, dict) and (branch := keys.get(str(s.get("branch")))):
                ids[str(s.get("id"))] = ("summary", skey := new_key())
                await self._restore_summary(parent, branch, skey, s, ids)

    async def _restore_summary(
        self,
        chat: Any,
        branch: str,
        skey: str,
        s: dict[str, Any],
        ids: dict[str, tuple[str, str]],
    ) -> None:
        """Put back a summary from a backup, covering what it covered under their new ids."""
        old = (s.get("summary") or {}).get("covers") or []
        covered = [ids[str(c)] for c in old if str(c) in ids]
        await self._run(
            "LET $s = type::record('summary', $skey); "
            "CREATE $s CONTENT { chat: $chat, branch: $branch, after: $after, content: $content, "
            "covers: $covers, created: <datetime>($created ?? time::now()) } RETURN NONE; "
            "FOR $t IN $targets { RELATE $s->summarizes->$t RETURN NONE; }",
            {
                "skey": skey,
                "chat": chat,
                "branch": branch,
                "after": int(s.get("seq") or 0),
                "content": str(s.get("content") or ""),
                "covers": [key for _, key in covered],
                "created": s.get("at"),
                "targets": [rid(table, key) for table, key in covered],
            },
        )
