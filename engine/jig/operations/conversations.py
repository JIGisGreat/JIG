"""Chats and their folders (docs/ai/agents/chats.md)."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

from .. import chats, database, projects
from ..chats.titles import chat_title
from ..names import clean_name
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    describe,
    user,
)
from .turn_events import _quiet


class ChatOps(OperationsBase):
    # ── Chats (docs/ai/agents/chats.md) ───────────────────────────────────────

    def _chat_where(self, chat: dict[str, Any]) -> dict[str, Any]:
        return {"chat": {"id": chat["id"], "title": chat.get("title") or "New chat"}}

    def _chat_changed(self, chat_id: str, action: str, cause: Cause | None = None, **f: Any):
        self._changed("chats", id=chat_id, action=action, by=describe(cause or user()), **f)

    async def list_chats(
        self,
        search: str = "",
        pinned: bool = False,
        agent: str = "",
        temporary: bool = False,
        limit: int = 100,
        start: int = 0,
    ) -> dict[str, Any]:
        """Chats, newest first, with each one's agent's name; temporary ones only if asked."""
        with self._db():
            found, total = await self.chats.list(search, pinned, agent, temporary, limit, start)
        names = {a.key: a.name for a, _ in self.agents.list()}
        for c in found:
            c["agent_name"] = names.get(c["agent"])
            c["running"] = c["id"] in self.turns
        return {"chats": found, "total": total}

    async def get_chat(
        self, chat_id: str, messages: bool = True, limit: int = 200, before: int | None = None
    ) -> dict[str, Any]:
        """A chat, its messages (the last `limit`, or those before `before`), its agent, and
        the turn running in it, if any."""
        with self._db():
            chat = await self.chats.get(chat_id)
            if chat is None:
                raise NotFound("no chat {chat_id}", chat_id=repr(chat_id))
            if messages:
                chat["messages_list"] = await self.chats.messages(chat_id, limit, before)
        a = self.agents.get(chat["agent"]) if chat["agent"] else None
        chat["agent_name"] = a.name if a else None
        turn = self.turns.get(chat["id"])
        # Held until a finished turn's reply is saved, as well as while it runs.
        chat["running"] = turn is not None
        run = self.runs.get(turn["run"]) if self.runs and turn and turn["run"] else None
        chat["turn"] = {**turn, "status": run.status} if turn and run and not run.finished else None
        return chat

    async def chat_markdown(self, chat_id: str) -> str:
        """The whole chat as Markdown, what Export as Markdown writes: its title, then what the
        user and the agent said, each under their name, the files attached and the widgets shown,
        named. Tool traffic, summaries and empty replies are left out
        (docs/editors/chat/chats-list.md)."""
        chat = await self.get_chat(chat_id, messages=False)
        listed: list[dict[str, Any]] = []
        before: int | None = None
        while True:
            with self._db():
                page = await self.chats.messages(chat_id, 5000, before)
            listed[:0] = page
            if len(page) < 5000:
                break
            before = page[0]["seq"]
        agent = chat.get("agent_name") or "Agent"
        lines = [f"# {chat.get('title') or 'Chat'}", ""]
        for m in listed:
            said = [m["content"]] if m.get("content") else []
            for w in m.get("widgets") or []:
                said.append(f"*Widget: {self.widget_name(w)}*")
            if m.get("files"):
                said.append("*Attached: " + ", ".join(f"`{p}`" for p in m["files"]) + "*")
            if m["role"] in ("user", "assistant") and said and "summary" not in m:
                lines += [f"**{'You' if m['role'] == 'user' else agent}:**", "", *said, ""]
        return "\n".join(lines)

    async def new_chat(
        self,
        agent: str = "",
        title: str = "",
        temporary: bool = False,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new, empty chat with an agent (the first one, if none is named), its turns running
        in the project it's made in; a kept one joins that project."""
        a = self.agents.get(agent) if agent else None
        if agent and a is None:
            raise NotFound("no agent {agent}", agent=repr(agent))
        if a is None:
            listed = self.agents.list()
            a = listed[0][0] if listed else None
        project = self._place(cause or user()).get("project")
        with self._db():
            chat = await self.chats.create(
                a.key if a else "", chat_title(title), temporary, project
            )
        if not temporary:
            self._done("Started a chat", cause, **self._chat_where(chat))
            self._join_made(cause, keys=[f"chat:{chat['id']}"])
        self._chat_changed(chat["id"], "created", cause)
        return chat

    def _in_naming_call(self, cause: Cause | None) -> bool:
        """Whether the cause is a node inside JIG's own naming call (`_quiet`), so a title its
        Update Chat sets is the model's suggestion, cleaned as one
        (docs/ai/agents/chats.md#titles)."""
        run_id, node = str((cause or {}).get("run") or ""), str((cause or {}).get("node") or "")
        run = self.runs.get(run_id) if self.runs and run_id else None
        return run is not None and any(node.startswith(f"{q}/") for q in _quiet(run.plan))

    async def update_chat(
        self, chat_id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Rename, pin or unpin a chat, keep a temporary one (`temporary: false`), switch it to
        another agent, file it in a folder (`folder`: its id, or empty or null for none), or
        show one of the pictures in its folder behind it (`background`: a file name there, or
        empty or null for its agent's; new pictures come through `set_chat_picture`), or say how
        its picture is shown (`background_dim`, 0–100 %, and `background_blur`, 0–40 px), or
        show another branch of it (`branch`, docs/ai/context.md#branches), or run its turns in
        another project (`project`: its key, or empty or null for none). A temporary chat kept
        joins its project. A title from JIG's own naming call is cleaned as a suggested one
        (`chat_title`, `_in_naming_call`)."""
        folder = (changes or {}).get("folder", ...)
        project = (changes or {}).get("project", ...)
        background = (changes or {}).get("background", ...)
        changes = {
            k: v
            for k, v in (changes or {}).items()
            if v is not None and k not in ("folder", "background", "project")
        }
        if project is not ...:
            try:
                changes["project"] = projects.project_key(project)
            except ValueError as e:
                raise Invalid(str(e)) from e
        if folder is not ...:
            changes["folder"] = await self._chat_folder(folder)
        if background is not ...:
            name = str(background or "") or None
            with self._db():
                if name and self.chats.picture(chat_id, name) is None:
                    raise NotFound("the chat has no picture {name}", name=repr(name))
            changes["background"] = name
        for k, (_, most) in (("background_dim", chats.DIM), ("background_blur", chats.BLUR)):
            if k in changes:
                v = changes[k]
                if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= most:
                    raise Invalid("{key} must be a number from 0 to {most}", key=k, most=most)
                changes[k] = round(v)
        if "agent" in changes:
            a = self.agents.get(str(changes["agent"]))
            if a is None:
                raise NotFound("no agent {agent}", agent=repr(changes["agent"]))
            changes["agent"] = a.key
        if "title" in changes:
            suggested = self._in_naming_call(cause)
            changes["title"] = chat_title(str(changes["title"]), suggested)
        if "temporary" in changes and changes["temporary"]:
            raise Invalid("a kept chat can't become temporary again")
        branch = changes.pop("branch", None)
        with self._db():
            if branch:
                if str(chat_id).removeprefix("chat:") in self.turns:
                    raise Invalid("a reply is still running: wait for it, or stop it first")
                await self.chats.show(chat_id, str(branch))
            chat = await self.chats.update(chat_id, changes)
        title = chat["title"] or "New chat"
        if "title" in changes:
            self._chat_renamed_tasks(chat["id"], title, cause)
        what = (
            "Kept a temporary chat"
            if changes.get("temporary") is False
            else f"Moved the chat “{title}” to a folder"
            if list(changes) == ["folder"] and changes["folder"]
            else f"Took the chat “{title}” out of its folder"
            if list(changes) == ["folder"]
            else f"Showed another version of the chat “{title}”"
            if branch and not changes
            else f"Changed the background of the chat “{title}”"
            if set(changes) <= {"background", "background_dim", "background_blur"}
            else f"Changed the chat “{title}”"
        )
        if changes.get("temporary") is False:
            self.embed_soon()  # its messages, left out while it was temporary
            self._join_made({"project": chat["project"]}, keys=[f"chat:{chat['id']}"])
        self._done(what, cause, **self._chat_where(chat))
        self._chat_changed(chat["id"], "updated", cause)
        return chat

    async def set_chat_picture(
        self,
        chat_id: str,
        path: str | None,
        cause: Cause | None = None,
        shown: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Copy a picture, a file or an image reference (a resource's), into the chat's folder and
        show it behind the chat, over its agent's chat background
        (docs/editors/chat/chat-editor.md); no path removes it. It can come with how it's shown
        (`shown`: `dim` and `blur`)."""
        with self._db():
            if not await self.chats.exists(chat_id):
                raise NotFound("no chat {chat_id}", chat_id=repr(chat_id))
        name = None
        if path:
            with self._fs():
                source = self.image_file(path, cause=cause)
                name = self.chats.add_picture(chat_id, source)
        changes = {"background": name or ""} | {
            f"background_{k}": v for k, v in (shown or {}).items()
        }
        return await self.update_chat(chat_id, changes, cause)

    def chat_picture(self, chat_id: str, name: str) -> Path:
        """Where one of a chat's pictures is, to show it."""
        with self._db():
            path = self.chats.picture(chat_id, name)
        if path is None:
            raise NotFound("no picture {name}", name=repr(name))
        return path

    async def delete_chat(self, chat_id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete a chat and its messages, stopping a turn that's still running in it."""
        turn = self.turns.pop(str(chat_id).removeprefix("chat:"), None)
        if turn and self.runs:
            self.runs.cancel(turn["run"])
        with self._db():
            chat = await self.chats.delete(chat_id)
        self._chat_deleted_tasks(chat["id"], cause)
        if not chat["temporary"]:
            self._done(f"Deleted the chat “{chat['title'] or 'New chat'}”", cause)
        self._chat_changed(chat["id"], "deleted", cause)
        self._forget(f"chat:{chat['id']}", cause=cause)
        self.untrusted.forget(f"chat:{chat['id']}")
        return chat

    # Folders the user files chats in (docs/editors/chat/chats-list.md): nested, a chat in one at
    # most.

    async def _chat_folder(self, ref: Any) -> str | None:
        """A folder's id from its id or name, or None for none."""
        ref = str(ref or "").strip().removeprefix("chat_folder:")
        if not ref:
            return None
        with self._db():
            found = await self.chats.folders()
        hit = next((f for f in found if f["id"] == ref), None) or next(
            (f for f in found if f["name"].lower() == ref.lower()), None
        )
        if hit is None:
            raise NotFound("no chat folder {ref}", ref=repr(ref))
        return hit["id"]

    async def list_chat_folders(self) -> dict[str, Any]:
        """The chat folders, each with its parent's id (None at the top)."""
        with self._db():
            return {"folders": await self.chats.folders()}

    async def create_chat_folder(
        self,
        name: str,
        parent: str = "",
        cause: Cause | None = None,
        folder_id: str | None = None,
    ) -> dict[str, Any]:
        """A new chat folder, inside `parent` (an id or name) if given. `folder_id` brings a
        deleted one back with its id, as undo does."""
        name = clean_name(name or "", "New Folder")
        parent_id = await self._chat_folder(parent)
        with self._db():
            folder = await self.chats.create_folder(name, parent_id, folder_id)
        self._done(f"Made the chat folder “{name}”", cause)
        self._changed(
            "chat_folders", id=folder["id"], action="created", by=describe(cause or user())
        )
        return folder

    async def update_chat_folder(
        self, folder_id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Rename a chat folder (`name`) or move it (`parent`: a folder's id or name, or empty
        for the top). A folder can't go inside itself."""
        fid = await self._chat_folder(folder_id)
        if fid is None:
            raise NotFound("no chat folder given")
        data: dict[str, Any] = {}
        if changes.get("name") is not None:
            data["name"] = clean_name(str(changes["name"]), "Folder")
        if "parent" in changes:
            parent = await self._chat_folder(changes["parent"])
            with self._db():
                parents = {f["id"]: f["parent"] for f in await self.chats.folders()}
            # Walk up from the new parent: meeting the folder means it would be inside itself.
            at = parent
            while at is not None:
                if at == fid:
                    raise Invalid("a folder can't go inside itself")
                at = parents.get(at)
            data["parent"] = parent
        with self._db():
            folder = await self.chats.update_folder(fid, data)
        self._done(f"Changed the chat folder “{folder['name']}”", cause)
        self._changed("chat_folders", id=fid, action="updated", by=describe(cause or user()))
        return folder

    async def delete_chat_folder(
        self, folder_id: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Delete a chat folder. Its chats and folders move to its parent, so nothing is lost;
        returns the folder with what moved (`chats`, `folders`)."""
        fid = await self._chat_folder(folder_id)
        if fid is None:
            raise NotFound("no chat folder given")
        with self._db():
            gone = await self.chats.delete_folder(fid)
        self._done(f"Deleted the chat folder “{gone['name']}”", cause)
        self._changed("chat_folders", id=fid, action="deleted", by=describe(cause or user()))
        if gone["chats"]:
            self._changed("chats", action="updated", by=describe(cause or user()))
        return gone

    async def append_to_chat(
        self, chat_id: str, role: str, content: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Add a message to a chat without running its agent (a workflow leaving a note the
        user finds later). Never a system message: in the middle of the history it would be
        sent to the agent as a stronger instruction than the user's own
        (docs/ai/agents/chats.md)."""
        if role == "system":
            raise Invalid(
                "a message added to a chat can't be a system message: its agent would take it as "
                "an instruction. Add it as the user's or the agent's"
            )
        if role not in ("user", "assistant"):
            raise Invalid("a message's role is user or assistant")
        with self._db():
            (m,) = await self.chats.append(chat_id, [{"role": role, "content": content}])
        if run := (cause or {}).get("run"):  # what the run read is in the chat (untrusted.py)
            self.carry_reads(self.scope_for(run), "chat:" + str(chat_id).removeprefix("chat:"))
        self.embed_soon([m["id"]])
        self._chat_changed(str(chat_id).removeprefix("chat:"), "message", cause)
        return m

    async def clear_temporary_chats(
        self, hours: float = 24.0, cause: Cause | None = None
    ) -> list[str]:
        """Delete temporary chats unused for more than `hours`, except any with a turn running
        (docs/ai/agents/chats.md#temporary-chats). Returns the ids deleted."""
        with self._db():
            old = await self.chats.temporary_before(chats.hours_ago(hours))
        gone = []
        for cid in old:
            if cid in self.turns:
                continue
            with self._db(), contextlib.suppress(database.NotFoundError):
                await self.chats.delete(cid)
                gone.append(cid)
                self._chat_deleted_tasks(cid, cause)
                self._chat_changed(cid, "deleted", cause)
        if gone:
            self._forget(*(f"chat:{cid}" for cid in gone), cause=cause)
            self.untrusted.forget(*(f"chat:{cid}" for cid in gone))
            self._done(f"Cleared {len(gone)} temporary chats", cause)
        return gone

    async def clear_old_branches(self, cause: Cause | None = None) -> int:
        """Delete chats' branches not shown for longer than Keep Old Branches, with their
        messages; at 0 they're kept until the chat is deleted (docs/ai/context.md#branches).
        Returns how many went."""
        days = self.engine_settings().keep_branches
        if days <= 0:
            return 0
        with self._db():
            gone = await self.chats.clear_left(chats.hours_ago(days * 24))
        for cid in gone:
            self._chat_changed(cid, "updated", cause)
        total = sum(gone.values())
        if total:
            self._done(f"Cleared {total} old branches of {len(gone)} chats", cause)
        return total
