"""Making, changing and deleting tasks, one or many at once
(docs/automation/tasks.md#operations-and-nodes). Each change is made to the lists in memory, in
the order given, and then each list it touched is written once and one entry logged, so changing
hundreds of tasks is one request and a write per list. A change that's refused refuses them all,
and nothing is written."""

from __future__ import annotations

import time
from typing import Any

from .. import task_history, task_statuses, tasks
from ..messages import Message
from ..names import named
from ..tasks import Task, TaskList, TaskStore
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user


class _Lists:
    """The task lists as a batch leaves them: those it changed, and the store's for the rest.
    Where each task is, and each changed list's tasks' places, are kept as it goes, so a batch
    of thousands of changes to a list of thousands doesn't go through the list for each."""

    def __init__(self, store: TaskStore):
        self.store = store
        self.changed: dict[str, TaskList] = {}
        self._where: dict[str, str] | None = None
        self._at: dict[str, dict[str, int]] = {}

    def get(self, list_id: str) -> TaskList:
        return self.changed.get(list_id) or self.store.lists[list_id]

    def put(self, list_id: str, order: list[Task]) -> None:
        """A list's tasks in a new order."""
        self.changed[list_id] = self.get(list_id).model_copy(update={"tasks": order})
        self._at.pop(list_id, None)
        if self._where is not None:
            self._where.update((t.id, list_id) for t in order)

    def replace(self, list_id: str, task: Task) -> None:
        """A task changed where it is, in the batch's own copy of its list."""
        if list_id not in self.changed:
            self.put(list_id, list(self.get(list_id).tasks))
        self.changed[list_id].tasks[self.index(list_id, task.id)] = task

    def insert(self, list_id: str, task: Task, before: str | None) -> None:
        """A new task, at the end of a list or before a task in it."""
        if list_id not in self.changed:
            self.put(list_id, list(self.get(list_id).tasks))
        order = self.changed[list_id].tasks
        at = self.index(list_id, before) if before else -1
        if at < 0:
            order.append(task)
            if list_id in self._at:
                self._at[list_id][task.id] = len(order) - 1
        else:
            order.insert(at, task)
            self._at.pop(list_id, None)
        if self._where is not None:
            self._where[task.id] = list_id

    def index(self, list_id: str, task_id: str) -> int:
        """Where a task is in a list as the batch leaves it, or -1."""
        at = self._at.get(list_id)
        if at is None:
            at = self._at[list_id] = {t.id: i for i, t in enumerate(self.get(list_id).tasks)}
        return at.get(task_id, -1)

    def find(self, task_id: str) -> tuple[TaskList, Task] | None:
        if self._where is None:
            self._where = {t.id: x.id for x in self.store.lists.values() for t in x.tasks}
        list_id = self._where.get(task_id)
        if list_id is None:
            return None
        lst = self.get(list_id)
        at = self.index(list_id, task_id)
        return (lst, lst.tasks[at]) if at >= 0 else None


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"


class TaskBatchOps(OperationsBase):
    def create_task(self, data: dict[str, Any], cause: Cause | None = None) -> dict[str, Any]:
        """A new task (docs/automation/tasks.md#model) in `list` (the Inbox by default), at the end
        or `before` a task in that list. An `id` that's taken is refused. A task brought back by
        undo keeps the `created`, `by` and `history` it's given, and a status since deleted is
        carried by its `status_name` and `category` as a move to another list is."""
        return self.create_tasks([data], cause)[0]

    def create_tasks(
        self, docs: list[dict[str, Any]], cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """New tasks, each as `create_task` makes one, in order, so a task can go before or under
        one made before it: what undoing a delete of many brings back at once."""
        lists = _Lists(self.tasks)
        now = time.time()
        made: list[tuple[str, Task]] = []
        for doc in docs:
            if not isinstance(doc, dict):
                raise Invalid("each task is an object")
            made.append(self._create(lists, doc, cause, now))
        self._save_lists(lists)
        if not made:
            return []
        first = made[0][1].title
        what = f"the task “{first}”" if len(made) == 1 else f"{len(made)} tasks"
        ids = [t.id for _, t in made]
        self._logged(lists, {x[0] for x in made}, f"Created {what}", cause, "saved", ids)
        self._join_made(cause, keys=[f"task:{i}" for i in ids])
        return [self.task_info(*(lists.find(t.id) or (lists.get(lid), t))) for lid, t in made]

    def _create(
        self, lists: _Lists, doc: dict[str, Any], cause: Cause | None, now: float
    ) -> tuple[str, Task]:
        data = named({k: v for k, v in doc.items() if k != "remote"}, key="title")
        lst = lists.get(self._task_list(data.pop("list", None)).id)
        before = data.pop("before", None)
        if data.get("id") and lists.find(str(data["id"])):
            raise Invalid("there's already a task {id}", id=repr(data["id"]))
        by = self._by(cause)
        data.setdefault("by", by)
        data.setdefault("history", [{"at": now, "by": by, "text": "Created"}])
        data.pop("updated", None)
        own, ref = lst.set, data.get("status") or "open"
        said = data.pop("status_name", None), data.pop("category", None)
        if data.get("id") and own.find(ref) is None:
            # Brought back by undo after its status was deleted: carried as the delete moved those.
            data["status"] = own.carry(task_statuses.lost(ref, *said)).id
            if own.category(data["status"]) != "done":
                data["completed"] = None
        else:
            data["status"] = self._named_status(lst, ref, own)
        t = self._validate_task(data)
        if not data.get("id"):  # one with its id is brought back by undo
            self._check_target(t.run)
        self._link_chat(t, cause)
        if t.parent and lists.index(lst.id, t.parent) < 0:
            raise Invalid(
                "its parent {parent} isn't in “{name}”", parent=repr(t.parent), name=lst.name
            )
        if own.category(t.status) == "done" and t.completed is None:
            t.completed = now
        lists.insert(lst.id, t, before)
        self.written(f"task:{t.id}", cause)  # made after reading: its runs start so too
        return lst.id, t

    def update_task(
        self,
        task_id: str,
        changes: dict[str, Any],
        cause: Cause | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        """Change a task: the fields given replace its own. `list`, `parent` and `before` move it,
        with its subtasks: into another list (at the end, or before a task there), under another
        task, or before a sibling. Changing the workflow clears its inputs unless they're given."""
        return self.update_tasks([{**changes, "id": task_id}], cause, note)[0]

    def update_tasks(
        self, changes: list[dict[str, Any]], cause: Cause | None = None, note: str = ""
    ) -> list[dict[str, Any]]:
        """Change many tasks, each as `update_task` does: a list of changes, each with the `id` of
        the task it changes, made in order, so tasks moved before the same task keep the order
        they're given in. Returns each task as it's left, in the same order."""
        lists = _Lists(self.tasks)
        now = time.time()
        done: list[tuple[str, str, Task]] = []
        for item in changes:
            if not isinstance(item, dict):
                raise Invalid("each change is an object with the id of the task it changes")
            if made := self._change(lists, item, cause, note, now):
                done.append(made)
        self._save_lists(lists)
        if done:
            self._batch_done(lists, done, cause)
        out = []
        for item in changes:
            lst, t = lists.find(str(item.get("id") or "").strip()) or (None, None)
            if lst and t:
                out.append(self.task_info(lst, t))
        return out

    def _change(
        self, lists: _Lists, item: dict[str, Any], cause: Cause | None, note: str, now: float
    ) -> tuple[str, str, Task] | None:
        """One task's change, to the lists in memory: what it was, in words, the list it's left
        in and the task; None when nothing changed."""
        changes = dict(item)
        task_id = str(changes.pop("id", "") or "").strip()
        found = lists.find(task_id)
        if found is None:
            raise NotFound("no task {task_id}", task_id=repr(task_id))
        lst, old = found
        named(changes, old.title, "title")
        dest_ref = changes.pop("list", None)
        before = changes.pop("before", None)
        for k in ("created", "updated", "completed", "by", "history", "remote"):
            changes.pop(k, None)
        dest = lists.get(self._task_list(dest_ref).id) if dest_ref else lst
        was, now_set = lst.set, dest.set
        if "status" in changes:
            changes["status"] = self._named_status(dest, changes["status"], now_set)
        elif dest.id != lst.id:
            changes["status"] = now_set.carry(was.get(old.status)).id
        data = {**old.dump(), **changes}
        if "run" in changes and "inputs" not in changes:
            new_key = (changes.get("run") or {}).get("workflow")
            if new_key != (old.run.workflow if old.run else None):
                data["inputs"] = {}
        new = self._validate_task(data)
        self._check_target(new.run, old.run)
        moving = dest.id != lst.id or "parent" in changes or before is not None
        if dest.id != lst.id and "parent" not in changes:
            new.parent = None
        sources: dict[str, list[Task]] = {}
        if moving:
            subtree = lst.subtree(old.id)
            inside = {t.id for t in subtree}
            if new.parent and (new.parent in inside or lists.index(dest.id, new.parent) < 0):
                why = (
                    "inside itself"
                    if new.parent in inside
                    else f"under a task not in “{dest.name}”"
                )
                raise Invalid("a task can't go {why}", why=why)
            if before and (before in inside or lists.index(dest.id, before) < 0):
                before = None
            moved = [
                new
                if t.id == old.id
                else t
                if dest.id == lst.id
                else task_history.carried(t, was, now_set, now, self._by(cause))
                for t in subtree
            ]
            if dest.id != lst.id:
                # Where they were on a server is the old list's, which deletes them there.
                moved = [t.model_copy(update={"remote": None}) for t in moved]
            sources[lst.id] = [t for t in lst.tasks if t.id not in inside]
            target = sources[lst.id] if dest.id == lst.id else list(dest.tasks)
            at = next((i for i, t in enumerate(target) if t.id == before), len(target))
            target[at:at] = moved
            sources[dest.id] = target
        said: Message | str | None = task_history.change_text(
            old, new, dest.name if dest.id != lst.id else None, was, now_set
        )
        if note:
            said = Message("{done}: {note}", done=said, note=note) if said else note
        if not said and not moving:
            return None
        self._link_chat(new, cause)
        new.updated = now
        finished = now_set.category(new.status) == "done"
        if finished != (was.category(old.status) == "done"):
            new.completed = now if finished else None
        if said:
            entry = (
                task_history.entry(now, self._by(cause), said)
                if isinstance(said, Message)
                else {"at": now, "by": self._by(cause), "text": said}
            )
            new.history = [entry, *old.history][: tasks.HISTORY_KEPT]
        if moving:
            for lid, order in sources.items():
                lists.put(lid, [new if t.id == new.id else t for t in order])
        else:
            lists.replace(lst.id, new)
        self.written(f"task:{new.id}", cause)
        return str(said or ""), dest.id, new

    def _save_lists(self, lists: _Lists) -> None:
        """Write each list a batch changed, each synced one's changes marked to send first, so
        a list that can only be read refuses the batch before anything is written."""
        marked = {k: self._tasks_outgoing(v) for k, v in lists.changed.items()}
        for k, lst in marked.items():
            self.tasks.save(lst)
            lists.changed[k] = lst

    def _batch_done(
        self, lists: _Lists, done: list[tuple[str, str, Task]], cause: Cause | None
    ) -> None:
        """One entry in the log for a batch of changes, and an announcement per list changed."""
        text, dest, t = done[0]
        texts = {x[0] for x in done}
        if len(done) == 1:
            message = f"Changed the task “{t.title}”: {text}" if text else ""
            message = message or f"Moved the task “{t.title}”"
        elif texts == {""}:
            message = f"Moved {len(done)} tasks"
        else:
            common = f": {text}" if len(texts) == 1 else ""
            message = f"Changed {len(done)} tasks{common}"
        self._logged(lists, {x[1] for x in done}, message, cause, "saved", [x[2].id for x in done])

    def _logged(
        self,
        lists: _Lists,
        into: set[str],
        message: str,
        cause: Cause | None,
        action: str,
        ids: list[str],
    ) -> None:
        one = lists.get(next(iter(into))) if len(into) == 1 else None
        where = {"task_list": {"id": one.id, "name": one.name}} if one else {}
        self._done(message, cause, **where)
        by = describe(cause or user())
        which = {"id": ids[0]} if len(ids) == 1 else {"ids": ids}
        for list_id in lists.changed:
            self._changed("tasks", list=list_id, action=action, by=by, **which)

    def complete_task(
        self, task_id: str, note: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Mark a task done (its list's first done status, unless it's in one), with an optional
        note in its history."""
        lst, t = self._task(task_id)
        status = t.status if lst.set.category(t.status) == "done" else "done"
        return self.update_task(task_id, {"status": status}, cause, note=note.strip())

    def delete_task(self, task_id: str, cause: Cause | None = None) -> list[str]:
        """Delete a task and its subtasks. Returns their ids."""
        return self.delete_tasks([task_id], cause)

    def delete_tasks(self, ids: list[str], cause: Cause | None = None) -> list[str]:
        """Delete tasks and their subtasks, each list written once. A task that went with one
        given before it is passed over. Returns the ids of every task deleted."""
        lists = _Lists(self.tasks)
        gone: dict[str, None] = {}  # in order
        roots: list[tuple[str, Task]] = []
        kids: dict[str, dict[str | None, list[Task]]] = {}
        for raw in ids:
            task_id = str(raw).strip()
            if task_id in gone:
                continue
            found = lists.find(task_id)
            if found is None:
                raise NotFound("no task {task_id}", task_id=repr(task_id))
            lst, t = found
            # The lists are left as they were until every task is found, so each list's
            # subtasks are worked out once.
            if lst.id not in kids:
                kids[lst.id] = lst.children()
            inside = [x for x in lst.subtree_ids(t.id, kids[lst.id]) if x not in gone]
            gone.update((x, None) for x in sorted(inside, key=lambda x: lists.index(lst.id, x)))
            roots.append((lst.id, t))
        for list_id in dict.fromkeys(x[0] for x in roots):
            lists.put(list_id, [x for x in lists.get(list_id).tasks if x.id not in gone])
        if not roots:
            return []
        self._save_lists(lists)
        subs = len(gone) - len(roots)
        more = f" and {_plural(subs, 'subtask')}" if subs else ""
        what = f"the task “{roots[0][1].title}”" if len(roots) == 1 else f"{len(roots)} tasks"
        into = {x[0] for x in roots}
        ids_out = [t.id for _, t in roots]
        self._logged(lists, into, f"Deleted {what}{more}", cause, "deleted", ids_out)
        self._forget(*(f"task:{t}" for t in gone), cause=cause)
        return list(gone)
