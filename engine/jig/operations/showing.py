"""Show (docs/architecture/operations/window.md#show): a workflow, an agent or a script shows one
thing in the window, as the command palette opens it. What a window shows is view state, not the
user's data, so it's an event on `/api/events` for the window the request or run came from, not a
change; only the log keeps it, with its cause.

The windows are the editor tabs with an events socket open, each by its client id
(`x-jig-client`), which runs keep from the request that started them (`Run.window`)."""

from __future__ import annotations

from collections import Counter
from functools import cached_property
from typing import Any

from ..projects.records import is_key, key_kind
from ..storage import read_json
from .base import Cause, Invalid, NotFound, describe, user
from .finding import KINDS, FindOps, _Scope
from .finding_files import FILE_KINDS, file_extras

# A workspace's key: `workspace:<id or name>`, a tab of the window's layout.
WORKSPACE = "workspace:"
# A page of JIG's docs: `doc:<path>`, an anchor after it for a heading
# (`doc:docs/editors/window/forms.md#tooltips`), shown in a Docs editor (docs/editors/docs.md).
DOC = "doc:"

# The editor types and their names, as the editor's `editors.ts` has them (the engine's tests
# keep them to `sharing/views.py`'s), for Show's choices and the log.
EDITORS = {
    "node": "Node Editor",
    "assets": "Resource Manager",
    "agents": "Agents",
    "skills": "Skills",
    "prompts": "Prompts",
    "files": "File Browser",
    "text": "Text Editor",
    "spreadsheet": "Spreadsheet",
    "document": "Document Viewer",
    "image": "Image Viewer",
    "video": "Media Player",
    "view3d": "3D Viewer",
    "sequencer": "Video Sequencer",
    "timeline": "Timeline",
    "docs": "Docs",
    "terminal": "Terminal",
    "containers": "Containers",
    "automations": "Automations",
    "tasks": "Tasks",
    "task": "Task",
    "calendar": "Calendar",
    "event": "Event",
    "contacts": "Contacts",
    "contact": "Contact",
    "mail": "Mail",
    "database": "Database",
    "chats": "Chats",
    "chat": "Chat",
    "dashboard": "Dashboard",
    "layout": "Layout Editor",
    "widgetview": "Widget",
    "theme": "Theme Editor",
    "sites": "Sites",
    "info": "Info",
    "preferences": "Preferences",
}


class ShowOps(FindOps):
    @cached_property
    def _windows(self) -> Counter[str]:
        """The editor tabs with an events socket open, by client id: a tab can have two for a
        moment as it reconnects."""
        return Counter()

    @cached_property
    def _used(self) -> dict[str, None]:
        """The open editor tabs in the order they were last used, the latest last: opened, or
        focused (docs/architecture/operations/window.md#play-media)."""
        return {}

    def window_opened(self, client: str) -> None:
        """An editor tab's events socket opened. Not an operation on the user's data."""
        if client:
            self._windows[client] += 1
            self.window_used(client)

    def window_used(self, client: str) -> None:
        """An open editor tab was used, as it says when it's focused: the one an automation's
        Play Media plays in, until another is."""
        if client and self._windows[client] > 0:
            self._used.pop(client, None)
            self._used[client] = None

    def window_closed(self, client: str) -> None:
        if client and self._windows[client] > 0:
            self._windows[client] -= 1
            if not self._windows[client]:
                del self._windows[client]
                self._used.pop(client, None)

    def _last_used(self) -> str | None:
        """The open editor tab used most recently, or None with none open."""
        return next(reversed(self._used), None)

    @cached_property
    def _unsaved_open(self) -> dict[str, frozenset[str]]:
        """The workflows each window has open with unsaved changes, by its events socket
        (docs/ai/building-workflows.md#open-workflows)."""
        return {}

    def unsaved_shown(self, window: str, workflows: list[str]) -> None:
        """What a window has open with unsaved changes, in place of what it said before; none
        once its socket closes. View state, not an operation on the user's data."""
        if workflows:
            self._unsaved_open[window] = frozenset(workflows)
        else:
            self._unsaved_open.pop(window, None)

    def _open_unsaved(self, wf_id: str) -> bool:
        """Whether a window has the workflow open with unsaved changes."""
        return any(wf_id in ids for ids in self._unsaved_open.values())

    async def show(self, what: str = "", editor: str = "", cause: Cause | None = None) -> dict:
        """Show one thing in the window, where the command palette opens it: `what`, a key as
        Find Anything gives it (`agent:<id>`, `task:<id>`, a workflow's `lib:<id>:<group>`), a
        workspace (`workspace:<id or name>`), or a file's or folder's path; or `editor`, an
        editor type, an area of it found or made as Preferences › Interface › Open Editors says.
        It goes to the window of the request or the run that asks: none for an automation's
        run, so it isn't shown, and a run's is offered in the tray instead (`notifying.py`).
        Returns what it is, as Find Anything gives it, and `shown`."""
        cause = cause or user()
        target = await self._show_target(what.strip(), editor.strip())
        window = self._window_of(cause)
        shown = window is not None and self._windows[window] > 0
        named = _named(target)
        if shown:
            for listener in list(self.listeners):
                listener({"type": "show", "window": window, "target": target})
            self.log.info(f"Showed {named}", by=describe(cause))
        else:
            self.log.info(f"Didn't show {named}: no window to show it in", by=describe(cause))
            self._offer_show(target, cause)
        return {**target, "shown": shown}

    async def _show_target(self, what: str, editor: str) -> dict[str, Any]:
        if bool(what) == bool(editor):
            raise Invalid("Show takes one thing: a key or a path, or an editor type")
        if editor:
            if editor not in EDITORS:
                raise Invalid(
                    "{editor} isn't an editor type: one of {types}",
                    editor=repr(editor),
                    types=", ".join(EDITORS),
                )
            return {"kind": "editor", "key": editor, "id": editor, "name": EDITORS[editor]}
        # A workspace's name may have spaces, which no other key has.
        if what.startswith(WORKSPACE):
            return self._show_workspace(what.removeprefix(WORKSPACE).strip())
        if what.startswith(DOC):
            return self._show_doc(what.removeprefix(DOC).strip())
        if not is_key(what):
            return self._show_path(what)
        kind = key_kind(what)
        if kind not in KINDS or kind in FILE_KINDS:
            raise Invalid("{key} isn't a key Find Anything gives", key=repr(what))
        # A workflow's link key is a behaviour's too.
        for k in ("workflow", "behaviour") if kind == "workflow" else (kind,):
            for t in await self._find_things(k, _Scope()):
                if t[1] == what:
                    found = self._find_result(t, 0)
                    del found["score"], found["description"]
                    return found
        raise NotFound("nothing has the key {key}", key=repr(what))

    def _show_workspace(self, ref: str) -> dict[str, Any]:
        """A workspace of the saved layout, by its id or its name in any case."""
        spaces = read_json(self.paths.layout).get("workspaces")
        for ws in spaces if isinstance(spaces, list) else []:
            if not isinstance(ws, dict):
                continue
            wid, name = str(ws.get("id") or ""), str(ws.get("name") or "")
            if ref in (wid, name) or ref.casefold() == name.casefold():
                return {"kind": "workspace", "key": f"{WORKSPACE}{wid}", "id": wid, "name": name}
        raise NotFound("no workspace {ref}", ref=repr(ref))

    def _show_doc(self, ref: str) -> dict[str, Any]:
        """A page of JIG's docs, or a heading on it, as Read Doc names them."""
        got = self.read_doc(ref)
        place = got["page"] + (f"#{got['heading']}" if got["heading"] else "")
        heading = next((h["text"] for h in got["headings"][:1] if got["heading"]), "")
        name = f"{got['title']} › {heading}" if heading else got["title"]
        return {"kind": "doc", "key": f"{DOC}{place}", "id": place, "name": name}

    def _show_path(self, what: str) -> dict[str, Any]:
        p = self.path(what)
        if not p.exists():
            raise NotFound("no file or folder at {path}", path=str(p))
        kind = "folder" if p.is_dir() else "file"
        key = str(p)
        name = p.name or key
        return {"kind": kind, "key": key, "id": key, "name": name, **file_extras(kind, key)}


def _named(target: dict[str, Any]) -> str:
    """What's shown, for the log: “the agent “Researcher””, “the Text Editor”."""
    kind = target["kind"]
    if kind == "editor":
        return f"the {target['name']}"
    return f"the {kind.replace('_', ' ')} “{target['name']}”"
