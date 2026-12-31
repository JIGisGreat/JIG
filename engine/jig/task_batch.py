"""The task lists as a batch of changes leaves them (`operations/task_batches.py`), kept in
memory until the batch is done and each list it changed is written once
(docs/automation/tasks.md#operations-and-nodes)."""

from __future__ import annotations

from .task_store import TaskStore
from .tasks import Task, TaskList


class Batch:
    """The task lists as a batch leaves them: those it changed, and the store's for the rest.
    Where each task is, each changed list's order (its tasks' ids) and each task's subtasks are
    kept as it goes, so a batch of thousands of changes to a list of thousands doesn't go
    through the list for each: a change costs what its task and subtasks do, and a move adds
    only the list's own (C-speed) insert and remove. `built` makes the changed lists once."""

    def __init__(self, store: TaskStore):
        self.store = store
        self._order: dict[str, list[str]] = {}  # the changed lists' tasks' ids, in order
        self._task: dict[str, Task] = {}  # every task as the batch leaves it, by id
        self._where: dict[str, str] = {}  # the list each task is in
        self._kids: dict[str, dict[str, None]] | None = None  # each task's subtasks' ids
        self._read = False
        # The lists whose order or set of tasks the batch changed: a task made, moved or gone.
        self.reordered: set[str] = set()
        # The tasks made or moved into each list, and moved out of it, for its announcement.
        self.placed: dict[str, dict[str, None]] = {}
        self.left: dict[str, dict[str, None]] = {}

    def _index(self) -> None:
        if not self._read:
            self._read = True
            for x in self.store.lists.values():
                for t in x.tasks:
                    self._task[t.id], self._where[t.id] = t, x.id

    def head(self, list_id: str) -> TaskList:
        """A list as the store has it, for what a batch doesn't change: its name, statuses and
        link. Its tasks are `tasks`'."""
        return self.store.lists[list_id]

    def changed(self) -> list[str]:
        return list(self._order)

    def tasks(self, list_id: str) -> list[Task]:
        """A list's tasks as the batch leaves them."""
        order = self._order.get(list_id)
        if order is None:
            return list(self.store.lists[list_id].tasks)
        return [self._task[x] for x in order]

    def built(self) -> dict[str, TaskList]:
        """Each list the batch changed, with its tasks."""
        return {
            k: self.store.lists[k].model_copy(update={"tasks": self.tasks(k)}) for k in self._order
        }

    def saved(self, lst: TaskList) -> None:
        """A changed list as it was written: syncing may have marked some of its tasks."""
        self._task.update((t.id, t) for t in lst.tasks)

    def _ids(self, list_id: str) -> list[str]:
        """A list's order, which the batch now changes."""
        order = self._order.get(list_id)
        if order is None:
            self._index()
            order = self._order[list_id] = [t.id for t in self.store.lists[list_id].tasks]
        return order

    def task(self, task_id: str) -> Task:
        return self._task[task_id]

    def has(self, list_id: str, task_id: str | None) -> bool:
        """Whether a task is in a list as the batch leaves it."""
        self._index()
        return task_id is not None and self._where.get(task_id) == list_id

    def find(self, task_id: str) -> tuple[TaskList, Task] | None:
        self._index()
        list_id = self._where.get(task_id)
        return None if list_id is None else (self.head(list_id), self._task[task_id])

    def put(self, list_id: str, order: list[Task]) -> None:
        """A list's tasks, all of them in a new order (those left out are gone)."""
        self._index()
        here = {t.id for t in order}
        for x in self._ids(list_id):
            if x not in here and self._where.get(x) == list_id:
                del self._where[x], self._task[x]
        self._order[list_id] = [t.id for t in order]
        self.reordered.add(list_id)
        for t in order:
            self._task[t.id], self._where[t.id] = t, list_id
        self._kids = None

    def replace(self, list_id: str, task: Task) -> None:
        """A task changed where it is."""
        self._ids(list_id)
        self._task[task.id] = task

    def insert(self, list_id: str, task: Task, before: str | None) -> None:
        """A new task, at the end of a list or before a task in it."""
        order = self._ids(list_id)
        at = order.index(before) if before and self.has(list_id, before) else len(order)
        order.insert(at, task.id)
        self.reordered.add(list_id)
        self.placed.setdefault(list_id, {})[task.id] = None
        self._task[task.id], self._where[task.id] = task, list_id
        self._adopt(task.id, None, task.parent)

    def subtree(self, list_id: str, task_id: str) -> list[str]:
        """The ids of a task and everything under it in its list, in the list's order."""
        kids = self._children()
        inside: dict[str, None] = {}
        stack = [task_id]
        while stack:
            tid = stack.pop()
            if tid not in inside:
                inside[tid] = None
                stack.extend(k for k in kids.get(tid, ()) if self._where.get(k) == list_id)
        if len(inside) == 1:
            return [task_id]
        order = self._ids(list_id)
        if len(inside) <= 16:
            return sorted(inside, key=order.index)
        return [x for x in order if x in inside]

    def move(self, src: str, dest: str, moved: list[Task], root: str, before: str | None) -> None:
        """A task and its subtasks (`moved`, in order) taken out of `src` and put at the end of
        `dest` or before a task in it, `root` the task, whose parent may be another."""
        out, ids = self._ids(src), [t.id for t in moved]
        if len(ids) <= 16:
            for x in ids:
                out.remove(x)
        else:
            gone = set(ids)
            out[:] = [x for x in out if x not in gone]
        into = self._ids(dest)
        at = into.index(before) if before and self.has(dest, before) else len(into)
        into[at:at] = ids
        self.reordered.update((src, dest))
        self.left.setdefault(src, {}).update(dict.fromkeys(ids))
        self.placed.setdefault(dest, {}).update(dict.fromkeys(ids))
        self._adopt(root, self._task[root].parent, next(t for t in moved if t.id == root).parent)
        for t in moved:
            self._task[t.id], self._where[t.id] = t, dest

    def _children(self) -> dict[str, dict[str, None]]:
        if self._kids is None:
            self._index()
            self._kids = {}
            for t in self._task.values():
                if t.parent:
                    self._kids.setdefault(t.parent, {})[t.id] = None
        return self._kids

    def _adopt(self, task_id: str, was: str | None, parent: str | None) -> None:
        """A task's parent changed, in the subtasks kept."""
        if self._kids is None or was == parent:
            return
        if was:
            self._kids.get(was, {}).pop(task_id, None)
        if parent:
            self._kids.setdefault(parent, {})[task_id] = None
