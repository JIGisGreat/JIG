"""Task lists (docs/automation/tasks.md)."""

from __future__ import annotations

import contextlib
import time
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from .. import agents, automations, names, task_filters, task_history, task_statuses, tasks
from ..messages import said_of
from ..runs import INTERACTIVE, Run
from ..task_statuses import Status, Statuses
from ..tasks import Task, TaskList
from .base import TASK_MESSAGE, Cause, Invalid, NotFound, OperationsBase, describe, user


class TaskOps(OperationsBase):
    # ── Tasks (docs/automation/tasks.md) ──────────────────────────────────────

    def _task(self, task_id: str) -> tuple[TaskList, Task]:
        found = self.tasks.find(str(task_id).strip())
        if found is None:
            raise NotFound("no task {task_id}", task_id=repr(task_id))
        return found

    def _task_list(self, ref: str | None) -> TaskList:
        """A list by id, or by name (for nodes); the Inbox when none is given."""
        ref = (ref or tasks.INBOX).strip()
        lst = self.tasks.lists.get(ref)
        if lst is not None:
            return lst
        for x in self.tasks.lists.values():
            if x.name.lower() == ref.lower():
                return x
        why = self.tasks.broken.get(ref)
        if why:
            raise NotFound("list {ref} can't be read: {why}", ref=repr(ref), why=why)
        raise NotFound("no task list {ref}", ref=repr(ref))

    def _validate_task(self, data: dict[str, Any]) -> Task:
        try:
            return Task.model_validate(data)
        except ValidationError as e:
            raise Invalid(tasks.message(e)) from e

    @staticmethod
    def _named_status(lst: TaskList, ref: Any, own: Statuses | None = None) -> str:
        """The id of the status of `lst` a request or a node names: by id, name or category."""
        found = (own or lst.set).find(ref)
        if found is None:
            names = ", ".join(s.name for s in (own or lst.set).items)
            raise Invalid(
                "“{name}” has no status {ref}: it has {names}",
                name=lst.name,
                ref=repr(ref),
                names=names,
            )
        return found.id

    def task_info(self, lst: TaskList, t: Task, own: Statuses | None = None) -> dict[str, Any]:
        """A task as the editor shows it: the document, its list, its status's name and category,
        and what its workflow runs."""
        own = own or lst.set
        data = t.dump()
        remote = data.pop("remote", None)
        info = {
            **data,
            "not_synced": bool(remote and remote.get("pending")),
            "list": lst.id,
            "status_name": own.name(t.status),
            "category": own.category(t.status),
        }
        if t.run and t.run.agent:
            info["target"] = self.agent_target_info(t.run)
        elif t.run and t.run.workflow:
            info["target"] = self.target_info(t.run.workflow)
        return info

    def _list_info(self, lst: TaskList, with_tasks: bool = True) -> dict[str, Any]:
        """A list as the editor and List Task Lists show it, with its statuses, and whether
        they're its own (`own_statuses`) or the default set, whose names the editor translates."""
        own = lst.set
        out: dict[str, Any] = {
            "id": lst.id,
            "name": lst.name,
            "chat": lst.chat,
            "icon": lst.icon,
            "icon_colour": lst.icon_colour,
            "statuses": [s.dump() for s in own.items],
            "own_statuses": lst.statuses is not None,
            "open": sum(own.category(t.status) in task_statuses.UNFINISHED for t in lst.tasks),
            "count": len(lst.tasks),
            **self._list_link(lst),
        }
        if with_tasks:
            out["tasks"] = [self.task_info(lst, t, own) for t in lst.tasks]
        return out

    def _list_link(self, lst: TaskList) -> dict[str, Any]:
        """A synced list's account and address, whether it can only be read, what went wrong
        when it was last synced, and how many of its changes are still to send."""
        link = lst.sync
        if link is None:
            return {"account": None}
        a = next((a for a in self.accounts.items if a.id == link.account), None)
        unsent = sum(bool(t.remote and t.remote.pending) for t in lst.tasks) + len(link.deleted)
        return {
            "account": link.account,
            "account_name": a.name if a else link.account,
            "url": link.url,
            "read_only": not link.writable,
            "error": link.error,
            "error_said": link.error_said,
            "fetched": link.fetched,
            "unsent": unsent,
        }

    def list_tasks(self) -> dict[str, Any]:
        """Every list (the Inbox first) with its tasks in order, the files that couldn't be
        read, and the default set, which the status editor's Copy From offers."""
        return {
            "lists": [self._list_info(lst) for lst in self.tasks.ordered()],
            "broken": [
                {"id": k, "error": str(v), "error_said": said_of(v)}
                for k, v in self.tasks.broken.items()
            ],
            "events": tasks.EVENT_FIELDS,
            "default_statuses": [s.dump() for s in task_statuses.DEFAULT],
        }

    def find_tasks(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Tasks passing a filter (`task_filters.matches`, and `list`: an id or name), each
        followed by its subtasks, with their `depth`."""
        f = filters or {}
        lists = [self._task_list(f["list"])] if f.get("list") else self.tasks.ordered()
        now = datetime.now()
        out = []
        for lst in lists:
            own = lst.set
            out += [
                {**self.task_info(lst, t, own), "depth": depth}
                for t, depth in lst.tree()
                if task_filters.matches(t, f, now, own)
            ]
        return out

    def get_task(self, task_id: str) -> dict[str, Any]:
        return self.task_info(*self._task(task_id))

    def list_task_lists(self) -> list[dict[str, Any]]:
        return [self._list_info(lst, with_tasks=False) for lst in self.tasks.ordered()]

    def _tasks_changed(
        self, lst: TaskList, message: str, cause: Cause | None, action: str, **fields: Any
    ) -> None:
        self._done(message, cause, task_list={"id": lst.id, "name": lst.name})
        self._changed("tasks", list=lst.id, action=action, by=describe(cause or user()), **fields)

    def run_task(self, task_id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Run the workflow that does a task (its Run button): an interactive run, with the task
        as its event data. Returns `run` or `error`; the run goes in the task's history."""
        lst, t = self._task(task_id)
        via = self._run_via(cause, "task", t.id, t.title)
        source = {"kind": "task", "id": t.id, "title": t.title, "list": lst.id, **via}
        event = {"task": t.id, "title": t.title, "notes": t.notes, "due": t.due}
        target = t.run
        if (target is None or not (target.workflow or target.agent)) and (
            t.assignee or ""
        ).startswith(agents.AGENT_PREFIX):
            # A task given to an agent, with nothing else to do it: the agent is asked to.
            target = automations.Target(agent=t.assignee, message=TASK_MESSAGE)
        asked = cause or user()
        run, error = self.start_target(
            target, t.inputs, event, source, INTERACTIVE, asked, self._window_of(asked)
        )
        if run is None:
            message = f"“{t.title}” couldn't run: {error}"
            self.log.error(message, origin=source, notify=True)
            return {"run": None, "error": str(error), "error_said": said_of(error)}
        run.notify = "failures"
        self._task_history(
            t.id,
            {
                "run": run.id,
                "at": time.time(),
                "by": self._by(cause),
                "text": f"Ran “{run.name}”",
                "said": task_history.Message("Ran “{name}”", name=run.name).said(),
                "status": "queued",
            },
        )

        def finished(r: Run) -> None:
            said = task_history.ran(r.name, r.status, r.error)
            entry = {"run": r.id, "status": r.status, "text": str(said), "said": said.said()}
            self._task_history(t.id, entry)

        run.on_done.append(finished)
        return {"run": run.id}

    @staticmethod
    def _link_chat(t: Task, cause: Cause | None) -> Task:
        """The task with the chat whose agent changed it among its links, once
        (docs/automation/tasks.md#chats-and-runs)."""
        source = (cause or {}).get("source") or {}
        chat = source.get("id") if source.get("kind") == "chat" else None
        if chat and not any(x.kind == "chat" and x.target == chat for x in t.links):
            return t.model_copy(
                update={"links": [*t.links, tasks.Link(kind="chat", target=str(chat))]}
            )
        return t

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
        order = [changed if x.id == t.id else x for x in lst.tasks]
        with contextlib.suppress(OSError):
            self.tasks.save(lst.model_copy(update={"tasks": order}))
        self._changed("tasks", list=lst.id, id=t.id, action="ran")

    def create_task_list(self, data: dict[str, Any], cause: Cause | None = None) -> dict[str, Any]:
        """A new list. Undo brings a deleted one back with its `id` and `tasks`. With `account`
        and `url`, it's linked to a calendar of tasks on the account's server and synced
        (docs/communication/calendar.md#tasks-over-caldav), its tasks the server's."""
        data = names.named({k: v for k, v in data.items() if k != "sync"})
        if data.get("account"):
            data = self._linked_list(data)
        if data.get("id") and (data["id"] in self.tasks.lists or data["id"] in self.tasks.broken):
            raise Invalid("there's already a list {id}", id=repr(data["id"]))
        try:
            lst = TaskList.model_validate(data)
        except ValidationError as e:
            raise Invalid(tasks.message(e)) from e
        taken = [t.id for t in lst.tasks if self.tasks.find(t.id)]
        if taken:
            raise Invalid("there's already a task {id}", id=repr(taken[0]))
        self.tasks.save(lst)
        self._tasks_changed(lst, f"Created the task list “{lst.name}”", cause, "list")
        self._join_made(cause, keys=[f"task_list:{lst.id}"])
        if lst.sync is not None:
            self._send_list_soon(lst.id)
        return self._list_info(lst)

    def update_task_list(
        self, list_id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a list's `name`, `icon` (an Iconify name), `icon_colour` (primary, accent or
        #rrggbb) or `statuses`; an empty or null icon or colour removes it, and an empty name keeps
        its own. `statuses` is its whole set in order (docs/automation/tasks.md#statuses-per-list),
        each `{id, name, icon, colour, category}`, a new one without an id; null or empty is the
        default set. A gone status's tasks move to the one `moves` names for its id (`find`'s way),
        else to the same name or its category's first; `task_moves` gives some tasks' own by task
        id, as undo puts them back."""
        lst = self._task_list(list_id)
        changes = changes or {}
        moves = changes.get("moves") or {}
        each = changes.get("task_moves") or {}
        fields = ("name", "icon", "icon_colour", "statuses")
        changes = names.named({k: v for k, v in changes.items() if k in fields}, lst.name)
        if not str(changes.get("name") or "").strip():
            changes.pop("name", None)
        added: set[str] = set()
        if "statuses" in changes:
            changes["statuses"], added = self._new_statuses(lst, changes["statuses"])
        try:
            kept = TaskList.model_validate({**lst.model_dump(exclude={"tasks"}), **changes})
        except ValidationError as e:
            raise Invalid(tasks.message(e)) from e
        if not isinstance(moves, dict) or not isinstance(each, dict):
            raise Invalid("moves is an object of a status's id and where its tasks go")
        order, moved = self._moved_tasks(lst, kept, moves, each, added, cause)
        changed = self._tasks_outgoing(kept.model_copy(update={"tasks": order}))
        self.tasks.save(changed)
        text = (
            f"Renamed the task list “{lst.name}” to “{changed.name}”"
            if changed.name != lst.name
            else f"Changed the task list “{lst.name}”"
        )
        if moved:
            text += f", and moved {moved} task{'s' if moved != 1 else ''} to other statuses"
        self._tasks_changed(changed, text, cause, "list")
        return self._list_info(changed)

    @staticmethod
    def _new_statuses(lst: TaskList, given: Any) -> tuple[list[dict[str, Any]] | None, set[str]]:
        """A set as given, each new status given an id from its name, and those ids; None for the
        default."""
        if not given:
            return None, set()
        if not isinstance(given, list) or not all(isinstance(s, dict) for s in given):
            raise Invalid("statuses are a list of objects: id, name, icon, colour and category")
        taken = {s.id for s in lst.set.items} | {str(s["id"]) for s in given if s.get("id")}
        out, added = [], set()
        for s in given:
            if not s.get("id"):
                s = {**s, "id": task_statuses.new_id(str(s.get("name") or ""), taken)}
                taken.add(s["id"])
                added.add(s["id"])
            out.append(s)
        return out, added

    def _moved_tasks(
        self,
        lst: TaskList,
        kept: TaskList,
        moves: dict[str, Any],
        each: dict[str, Any],
        added: set[str],
        cause: Cause | None,
    ) -> tuple[list[Task], int]:
        """The list's tasks with the statuses it no longer has moved, and those `each` names, each
        in its history; a status added without an id named by its name, though it's another's id."""
        was, now = lst.set, kept.set

        def target(ref: Any) -> Status:
            if (found := now.find(ref, added)) is None:
                raise Invalid("there's no status {ref} to move tasks to", ref=repr(ref))
            return found

        targets = {str(old_id): target(ref) for old_id, ref in moves.items()}
        per_task = {str(task_id): target(ref) for task_id, ref in each.items()}
        at, by = time.time(), self._by(cause)
        order: list[Task] = []
        for t in lst.tasks:
            to = per_task.get(t.id)
            if (to.id if to else t.status) == t.status and now.get(t.status) is not None:
                order.append(t)
                continue
            order.append(task_history.carried(t, was, now, at, by, to or targets.get(t.status)))
        return order, sum(a is not b for a, b in zip(order, lst.tasks, strict=True))

    async def delete_task_list(
        self, list_id: str, cause: Cause | None = None, discard: bool = False
    ) -> str:
        """Delete a list and its tasks. The Inbox stays. A synced one is only left out of JIG,
        kept on its server, and isn't added again, once its changes are sent (`_unlinked_list`)."""
        lst = self._task_list(list_id)
        if lst.id == tasks.INBOX:
            raise Invalid("the Inbox can't be deleted")
        lst = await self._unlinked_list(lst, discard)
        self.tasks.delete(lst.id)
        n = len(lst.tasks)
        count = f" and its {n} task{'s' if n != 1 else ''}" if n else ""
        self._tasks_changed(lst, f"Deleted the task list “{lst.name}”{count}", cause, "list")
        self._forget(f"task_list:{lst.id}", *(f"task:{t.id}" for t in lst.tasks), cause=cause)
        return lst.id

    # A chat's own list, for its agent's working steps (docs/automation/tasks.md#chats-lists).

    async def chat_task_list(
        self, chat_id: str, cause: Cause | None = None, make: bool = True
    ) -> str:
        """A chat's list's id, made and named after the chat the first time it's used; without
        `make`, empty until then."""
        cid = str(chat_id).removeprefix("chat:")
        lst = self.tasks.of_chat(cid)
        if lst is not None or not make:
            return lst.id if lst else ""
        chat = await self.get_chat(cid, messages=False)
        # Another node of the turn may have made it while the chat was read.
        if lst := self.tasks.of_chat(cid):
            return lst.id
        made = {"id": f"chat-{chat['id']}", "name": chat["title"] or "New chat", "chat": chat["id"]}
        return self.create_task_list(made, cause)["id"]

    def _chat_renamed_tasks(self, chat_id: str, title: str, cause: Cause | None) -> None:
        if (lst := self.tasks.of_chat(chat_id)) and lst.name != title:
            self.tasks.save(lst.model_copy(update={"name": title}))
            self._changed("tasks", list=lst.id, action="list", by=describe(cause or user()))

    def _chat_deleted_tasks(self, chat_id: str, cause: Cause | None) -> None:
        if lst := self.tasks.of_chat(chat_id):
            self.tasks.delete(lst.id)
            self._forget(f"task_list:{lst.id}", *(f"task:{t.id}" for t in lst.tasks), cause=cause)
            self._changed("tasks", list=lst.id, action="list", by=describe(cause or user()))
