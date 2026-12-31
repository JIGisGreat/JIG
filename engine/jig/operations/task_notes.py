"""What's noted on a task as things happen to it (docs/automation/tasks.md#chats-and-runs): the
chats linked to it, and its history's entries."""

from __future__ import annotations

import contextlib
from typing import Any

from .. import tasks
from ..tasks import Task
from .base import Cause, OperationsBase


class TaskNoteOps(OperationsBase):
    @staticmethod
    def _link_chat(t: Task, cause: Cause | None) -> Task:
        """The task with the chat whose agent changed it among its links, once
        (docs/automation/tasks.md#chats-and-runs)."""
        source = (cause or {}).get("source") or {}
        chat = source.get("id") if source.get("kind") == "chat" else None
        if not chat or any(x.kind == "chat" and x.target == chat for x in t.links):
            return t
        return t.model_copy(update={"links": [*t.links, tasks.Link(kind="chat", target=str(chat))]})

    def _task_chat(self, task_id: str, run_id: str, chat_id: str) -> None:
        """The chat an agent's reply to a task went to: among the task's links, and in its
        history's entry for the run."""
        found = self.tasks.find(task_id)
        if found is None:
            return
        lst, t = found
        if not any(x.kind == "chat" and x.target == chat_id for x in t.links):
            t = t.model_copy(update={"links": [*t.links, tasks.Link(kind="chat", target=chat_id)]})
            order = [t if x.id == t.id else x for x in lst.tasks]
            with contextlib.suppress(OSError):
                self.tasks.save(lst.model_copy(update={"tasks": order}))
        self._task_history(task_id, {"run": run_id, "chat": chat_id})

    def _task_history(self, task_id: str, entry: dict[str, Any]) -> None:
        """Add an entry to a task's history, or update the one for the same run."""
        found = self.tasks.find(task_id)
        if found is None:
            return
        lst, t = found
        history = list(t.history)
        for i, old in enumerate(history):
            if entry.get("run") and old.get("run") == entry["run"]:
                history[i] = {**old, **entry}
                break
        else:
            history = [entry, *history][: tasks.HISTORY_KEPT]
        changed = t.model_copy(update={"history": history})
        lst = lst.model_copy(update={"tasks": [changed if x.id == t.id else x for x in lst.tasks]})
        try:
            self.tasks.save(lst)
        except OSError:
            how: dict[str, Any] = {}  # not saved: the view reads the lists again
        else:
            how = self._patched(lst, [changed])
        self._changed("tasks", list=lst.id, id=t.id, action="ran", **how)
