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
from ..task_batch import Batch
from ..tasks import Task, TaskList
from . import tasks as task_ops
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user
from .errors import ForGood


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
        lists = Batch(self.tasks)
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
        return [self.task_info(*(lists.find(t.id) or (lists.head(lid), t))) for lid, t in made]

    def _create(
        self, lists: Batch, doc: dict[str, Any], cause: Cause | None, now: float
    ) -> tuple[str, Task]:
        data = named({k: v for k, v in doc.items() if k != "remote"}, key="title")
        lst = lists.head(self._task_list(data.pop("list", None)).id)
        before = data.pop("before", None)
        if data.get("id") and lists.find(str(data["id"])):
            raise ForGood("there's already a task {id}", id=repr(data["id"]))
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
        t = self._link_chat(t, cause)
        if t.parent and not lists.has(lst.id, t.parent):
            raise Invalid(
                "its parent {parent} isn't in “{name}”", parent=repr(t.parent), name=lst.name
            )
        if own.category(t.status) == "done" and t.completed is None:
            t = t.model_copy(update={"completed": now})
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
        lists = Batch(self.tasks)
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
        self, lists: Batch, item: dict[str, Any], cause: Cause | None, note: str, now: float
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
        dest = lists.head(self._task_list(dest_ref).id) if dest_ref else lst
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
            new = new.model_copy(update={"parent": None})
        moved: list[Task] = []
        if moving:
            subtree = lists.subtree(lst.id, old.id)
            inside = set(subtree)
            if new.parent and (new.parent in inside or not lists.has(dest.id, new.parent)):
                why = (
                    "inside itself"
                    if new.parent in inside
                    else f"under a task not in “{dest.name}”"
                )
                raise Invalid("a task can't go {why}", why=why)
            if before and (before in inside or not lists.has(dest.id, before)):
                before = None
            moved = [new if x == old.id else lists.task(x) for x in subtree]
            if dest.id != lst.id:
                # Carried to the other list's statuses; and where they were on a server is the
                # old list's, which deletes them there.
                by = self._by(cause)
                for i, t in enumerate(moved):
                    if t is not new:  # each a copy of its own, changed here
                        t = task_history.carried(t, was, now_set, now, by)
                    moved[i] = t.model_copy(update={"remote": None})
        said: Message | str | None = task_history.change_text(
            old, new, dest.name if dest.id != lst.id else None, was, now_set
        )
        if note:
            said = Message("{done}: {note}", done=said, note=note) if said else note
        if not said and not moving:
            return None
        new = self._link_chat(moved_new(moved, new) if moving else new, cause)
        done: dict[str, Any] = {"updated": now}
        finished = now_set.category(new.status) == "done"
        if finished != (was.category(old.status) == "done"):
            done["completed"] = now if finished else None
        if said:
            entry = (
                task_history.entry(now, self._by(cause), said)
                if isinstance(said, Message)
                else {"at": now, "by": self._by(cause), "text": said}
            )
            done["history"] = [entry, *old.history][: tasks.HISTORY_KEPT]
        new = new.model_copy(update=done)
        if moving:
            moved = [new if t.id == new.id else t for t in moved]
            lists.move(lst.id, dest.id, moved, new.id, before)
        else:
            lists.replace(lst.id, new)
        self.written(f"task:{new.id}", cause)
        return str(said or ""), dest.id, new

    def _save_lists(self, lists: Batch) -> None:
        """Write each list a batch changed, each synced one's changes marked to send first, so
        a list that can only be read refuses the batch before anything is written."""
        built = lists.built()
        marked = {k: self._tasks_outgoing(v) for k, v in built.items()}
        for k, lst in marked.items():
            self.tasks.save(lst)
            if lst is not built[k]:
                lists.saved(lst)

    def _batch_done(
        self, lists: Batch, done: list[tuple[str, str, Task]], cause: Cause | None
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
        lists: Batch,
        into: set[str],
        message: str,
        cause: Cause | None,
        action: str,
        ids: list[str],
        gone: dict[str, str] | None = None,
    ) -> None:
        """Logged, and announced per list changed, with what a view needs to follow it without
        reading the lists again: the tasks changed in place; the ids deleted (`gone`, each task's
        list); or, where tasks were made or moved, those and the tasks changed with their places,
        and the ids moved out."""
        one = lists.head(next(iter(into))) if len(into) == 1 else None
        where = {"task_list": {"id": one.id, "name": one.name}} if one else {}
        self._done(message, cause, **where)
        by = describe(cause or user())
        which = {"id": ids[0]} if len(ids) == 1 else {"ids": ids}
        for list_id in lists.changed():
            lst = self.tasks.lists[list_id]
            if gone is not None:
                how = self._removed(lst, [x for x, there in gone.items() if there == list_id])
            elif list_id in lists.reordered:
                here = [x for x in ids if lists.has(list_id, x)]
                how = self._put_in_place(lst, [*here, *lists.placed.get(list_id, ())], lists.left)
            else:  # changed in place: the tasks, for a view to put in place of its own
                how = self._patched(lst, [lists.task(x) for x in ids if lists.has(list_id, x)])
            self._changed("tasks", list=list_id, action=action, by=by, **which, **how)

    def _put_in_place(
        self, lst: TaskList, changed: list[str], left: dict[str, dict[str, None]]
    ) -> dict[str, Any]:
        """What a `tasks` announcement carries when tasks were made or moved in `lst` as it's
        saved: those and the others `changed` there, in its order, each with the task before it
        (`after`, null for the first), and the ids moved out of it (`removed`), for a view to put
        them in place of its own; only `order` when there are more than `PATCHED_MOST`."""
        at = {t.id: i for i, t in enumerate(lst.tasks)}
        places = sorted({at[x] for x in changed if x in at})
        gone = [x for x in left.get(lst.id, ()) if x not in at]
        if len(places) + len(gone) > task_ops.PATCHED_MOST:
            return {"order": True}
        own, order = lst.set, lst.tasks
        return {
            "order": True,
            "tasks": [self.task_info(lst, order[i], own) for i in places],
            "after": {order[i].id: order[i - 1].id if i else None for i in places},
            "removed": gone,
            **self._counts(lst),
        }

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
        lists = Batch(self.tasks)
        gone: dict[str, str] = {}  # in order, each one's list
        roots: list[tuple[str, Task]] = []
        for raw in ids:
            task_id = str(raw).strip()
            if task_id in gone:
                continue
            found = lists.find(task_id)
            if found is None:
                raise NotFound("no task {task_id}", task_id=repr(task_id))
            lst, t = found
            # The lists are left as they were until every task is found.
            gone.update((x, lst.id) for x in lists.subtree(lst.id, t.id) if x not in gone)
            roots.append((lst.id, t))
        for list_id in dict.fromkeys(x[0] for x in roots):
            lists.put(list_id, [x for x in lists.tasks(list_id) if x.id not in gone])
        if not roots:
            return []
        self._save_lists(lists)
        subs = len(gone) - len(roots)
        more = f" and {_plural(subs, 'subtask')}" if subs else ""
        what = f"the task “{roots[0][1].title}”" if len(roots) == 1 else f"{len(roots)} tasks"
        into = {x[0] for x in roots}
        ids_out = [t.id for _, t in roots]
        self._logged(lists, into, f"Deleted {what}{more}", cause, "deleted", ids_out, gone)
        self._forget(*(f"task:{t}" for t in gone), cause=cause)
        return list(gone)


def moved_new(moved: list[Task], new: Task) -> Task:
    """The task changed, as the subtree moved with it holds it (its `remote` cleared there)."""
    return next(t for t in moved if t.id == new.id)
