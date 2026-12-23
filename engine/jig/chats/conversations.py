"""Chats and their pictures; their messages are `history.py`'s."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import matching
from ..database import Database, Kept, NotFoundError, plain, writes
from ..storage import copy_picture, picture_in, sweep_pictures
from .rows import DEFINE, PICTURES, _key, chat_json, new_key


class _Conversations:
    def __init__(self, db: Database, folder: Path):
        self.db = db
        # A folder per chat for its pictures, made when it gets one.
        self.folder = folder
        self._defined = -1
        self._titles = Kept(db)

    def forget_tables(self) -> None:
        """Its tables were removed (Delete Everything): define them again on the next call."""
        self._defined = -1
        self._titles.changed()

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        """Run SurrealQL in `system` as root, defining the tables first on a new connection."""
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
        try:
            return await self.db.one("root", text, variables)
        finally:
            if writes(text):
                self._titles.changed()

    @staticmethod
    def _thing(chat_id: str) -> dict[str, Any]:
        return {"table": "chat", "key": _key(chat_id)}

    async def create(
        self, agent: str, title: str = "", temporary: bool = False, project: str | None = None
    ) -> dict[str, Any]:
        rows = await self._run(
            "CREATE type::record('branch', $root) SET chat = type::record($table, $key), at = 1, "
            "created = time::now() RETURN NONE; "
            "CREATE type::record($table, $key) SET title = $title, agent = $agent, branch = $root, "
            "pinned = false, temporary = $temporary, project = $project, created = time::now(), "
            "updated = time::now()",
            {
                "table": "chat",
                "key": new_key(),
                "root": new_key(),
                "title": title,
                "agent": agent,
                "temporary": temporary,
                "project": project,
            },
        )
        return chat_json(rows[0], 0)

    async def titles(self) -> list[dict[str, Any]]:
        """Every chat's id and title but temporary ones', for Find Anything
        (`operations/finding.py`), which scores them itself; kept between changes."""

        async def read() -> list[dict[str, Any]]:
            rows = await self._run("SELECT id, title FROM chat WHERE temporary = false")
            return [
                {
                    "id": str(plain(r.get("id", ""))).removeprefix("chat:"),
                    "title": r.get("title") or "",
                }
                for r in rows or []
            ]

        return await self._titles.rows(read)

    async def get(self, chat_id: str) -> dict[str, Any] | None:
        rows = await self._run("SELECT * FROM type::record($table, $key)", self._thing(chat_id))
        return chat_json(rows[0]) if rows else None

    async def list(
        self,
        search: str = "",
        pinned: bool = False,
        agent: str = "",
        temporary: bool = False,
        limit: int = 100,
        start: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Chats, newest first: not temporary ones unless asked, matching `search` in their
        titles or messages, as the editor's search matches (`matching.py`). Each word is found
        in the title or a message, or the title matches as a whole, typos and all."""
        cond = ["temporary = $temporary"]
        variables: dict[str, Any] = {"temporary": temporary}
        if pinned:
            cond.append("pinned = true")
        if agent:
            cond.append("agent = $agent")
            variables["agent"] = agent
        where = " AND ".join(cond)
        limit = max(1, min(int(limit or 100), 1000))
        start = max(0, int(start or 0))
        if words := matching.query_words(search):
            found = await self._found(search, words, where, variables)
            page = [r["id"] for r in found[start : start + limit]]
            rows = await self._run("SELECT * FROM $page", {"page": page}) if page else []
            order = {str(rid): i for i, rid in enumerate(page)}
            rows = sorted(rows or [], key=lambda r: order[str(r["id"])])
            return [chat_json(r) for r in rows], len(found)
        rows = await self._run(
            f"SELECT * FROM chat WHERE {where} ORDER BY updated DESC LIMIT {limit} START {start}",
            variables,
        )
        counted = await self._run(f"SELECT count() FROM chat WHERE {where} GROUP ALL", variables)
        total = counted[0].get("count", 0) if counted else 0
        return [chat_json(r) for r in rows or []], total

    async def _found(
        self, search: str, words: list[str], where: str, variables: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """The chats `search` finds, newest first: the title matched as a whole, or each word
        in the title or a message. Messages are too many to fetch and score, so their words
        are found as typed, a query each (as a subquery of the chats' it ran once per chat),
        and the chats found are counted and paged here (`id IN` a long list is as slow)."""
        titles = await self._run(
            f"SELECT id, title, updated FROM chat WHERE {where} ORDER BY updated DESC", variables
        )
        chats = {str(r["id"]): r for r in titles or []}
        said = []
        for w in words:
            hits = await self._run(
                "SELECT VALUE chat FROM message WHERE string::lowercase(content ?? '') CONTAINS $w",
                {"w": w},
            )
            said.append({str(c) for c in hits or []})
        found = []
        for key, r in chats.items():
            title = (r.get("title") or "").lower()
            if matching.matches(search, title) or all(
                w in title or key in hits for w, hits in zip(words, said, strict=True)
            ):
                found.append(r)
        return found

    async def update(self, chat_id: str, fields: dict[str, Any], touch: bool = False) -> dict:
        allowed = {
            k: v
            for k, v in fields.items()
            if k
            in (
                "title",
                "pinned",
                "temporary",
                "agent",
                "folder",
                "project",
                "background",
                "background_dim",
                "background_blur",
            )
        }
        if touch:
            allowed["updated"] = datetime.now(UTC)
        rows = await self._run(
            "UPDATE type::record($table, $key) MERGE $data RETURN AFTER",
            {**self._thing(chat_id), "data": allowed},
        )
        if not rows:
            raise NotFoundError("no chat {chat_id}", chat_id=repr(chat_id))
        return chat_json(rows[0])

    async def delete(self, chat_id: str) -> dict[str, Any]:
        thing = self._thing(chat_id)
        rows = await self._run(
            "LET $c = type::record($table, $key); DELETE message WHERE chat = $c; "
            "DELETE summary WHERE chat = $c; DELETE message_chunk WHERE chat = $c; "
            "DELETE branch WHERE chat = $c; DELETE $c RETURN BEFORE",
            thing,
        )
        if not rows:
            raise NotFoundError("no chat {chat_id}", chat_id=repr(chat_id))
        # A delete isn't undone (the editor asks first), so its pictures go with it.
        shutil.rmtree(self.files(thing["key"]), ignore_errors=True)
        return chat_json(rows[0])

    # ── Pictures ─────────────────────────────────────────────────────────────

    def files(self, chat_id: str) -> Path:
        """The chat's own folder, for its pictures."""
        return self.folder / _key(chat_id)

    def add_picture(self, chat_id: str, source: Path) -> str:
        return copy_picture(self.files(chat_id), "background", source)

    def picture(self, chat_id: str, name: str) -> Path | None:
        return picture_in(self.files(chat_id), name)

    async def sweep(self) -> None:
        """At start-up: forget the folders of chats that are gone and pictures no chat shows
        any more, which were kept only for undo."""
        if not self.folder.is_dir():
            return
        rows = await self._run("SELECT id, background FROM chat")
        shown = {str(plain(r["id"])).removeprefix("chat:"): r.get("background") for r in rows or []}
        for d in self.folder.iterdir():
            if not d.is_dir():
                continue
            if d.name not in shown:
                shutil.rmtree(d, ignore_errors=True)
            else:
                sweep_pictures(d, PICTURES, {shown[d.name]})

    async def temporary_before(self, before: datetime) -> list[str]:
        """Temporary chats last used before a time."""
        rows = await self._run(
            "SELECT VALUE id FROM chat WHERE temporary = true AND updated < $before",
            {"before": before},
        )
        return [str(plain(r)).removeprefix("chat:") for r in rows or []]
