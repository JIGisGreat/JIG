"""A synced task list taking its server's changes
(docs/communication/calendar.md#tasks-over-caldav): what changed since its sync token, else every
task's ETag compared, fetched many to a request. A task changed there keeps what JIG keeps of it
alone (assignee, links, workflow, icon, history) and says what changed in its history; one still
to send is a conflict, the server's copy kept."""

from __future__ import annotations

import time
from typing import Any

from .. import task_history, task_ical
from ..accounts.syncing import Adapter
from ..calendar.ical import EventError
from ..messages import Message
from ..storage import ID_PATTERN
from ..tasks import HISTORY_KEPT, Remote, Task, TaskList, new_id
from .base import OperationsBase


class TaskTakingOps(OperationsBase):
    async def _take_tasks(self, list_id: str, server: Adapter, account: str) -> dict[str, int]:
        """The server's changes to a list: since its sync token, else every resource's ETag
        compared. Returns how many tasks were added, changed and removed, and the conflicts."""
        lst = self.tasks.lists[list_id]
        assert lst.sync is not None
        url = lst.sync.url
        got = await server.changes(url, lst.sync.token)
        lst = self.tasks.lists[list_id]
        by_href = {t.remote.href: t for t in lst.tasks if t.remote and t.remote.href}
        if got.full:
            gone = [h for h, t in by_href.items() if h not in got.etags and not _pending(t)]
        else:
            gone = [h for h in got.removed if h in by_href]
        wanted = [h for h, e in got.etags.items() if (h not in by_href or _etag(by_href[h]) != e)]
        fetched = await server.fetch(url, wanted) if wanted else {}
        # The list as it is now, after the requests.
        lst = self.tasks.lists[list_id]
        assert lst.sync is not None
        order, counts = self._tasks_taken(lst, fetched, set(gone), account)
        link = lst.sync.model_copy(update={"token": got.token})
        self.tasks.save(lst.model_copy(update={"tasks": order, "sync": link}))
        if counts["added"] or counts["changed"] or counts["removed"]:
            self._changed("tasks", list=lst.id, action="synced")
        return counts

    def _tasks_taken(
        self,
        lst: TaskList,
        fetched: dict[str, tuple[str | None, str]],
        gone: set[str],
        account: str,
    ) -> tuple[list[Task], dict[str, int]]:
        """The list's tasks with the server's in: new ones at the end, a UID kept as the id
        where it will do and isn't taken; changed ones keeping JIG's own fields; removed ones
        gone, their subtasks moved to the top. Parents are found by UID once all are in."""
        own = lst.set
        now = time.time()
        by: dict[str, Any] = {"kind": "account", "text": account}
        order = list(lst.tasks)
        at_href = {t.remote.href: i for i, t in enumerate(order) if t.remote and t.remote.href}
        taken = {t.id for x in self.tasks.lists.values() for t in x.tasks}
        removed_ids = {order[at_href[h]].id for h in gone}
        read: list[tuple[str, str | None, str, Any, dict[str, Any], str | None]] = []
        for href, (etag, text) in fetched.items():
            try:
                found = task_ical.parsed(text)
            except EventError as e:
                self.log.warning(f"A task in “{lst.name}” can't be read: {e}", source="jig")
                continue
            if found is None:
                continue  # an event, in a calendar of both
            uid, todo = found
            tid = None
            if href not in at_href:
                tid = uid if ID_PATTERN.fullmatch(uid) and uid not in taken else new_id()
                taken.add(tid)
            fields = task_ical.read(todo, own)
            if own.category(fields["status"]) != "done":
                fields["completed"] = None
            elif fields["completed"] is None:
                old = order[at_href[href]] if href in at_href else None
                fields["completed"] = (old.completed if old else None) or now
            read.append((href, etag, text, todo, fields, tid))
        # Parents by UID, among the tasks here and those coming.
        ids = {t.uid: t.id for t in order if t.id not in removed_ids}
        for _, _, _, todo, _, tid in read:
            if tid:
                ids[str(todo.get("uid") or "").strip()] = tid
        added = changed = conflicts = 0
        for href, etag, text, todo, fields, tid in read:
            parent = ids.get(fields.pop("parent_uid") or "")
            at = at_href.get(href)
            if tid is not None:
                uid = str(todo.get("uid") or "").strip()
                created = todo.get("created")
                order.append(
                    Task(
                        **fields,
                        id=tid,
                        parent=parent if parent != tid else None,
                        created=created.dt.timestamp() if hasattr(created, "dt") else now,
                        updated=now,
                        by=by,
                        history=[{"at": now, "by": by, "text": "Added on the server"}],
                        remote=Remote(
                            uid=None if tid == uid else uid, href=href, etag=etag, ics=text
                        ),
                    )
                )
                added += 1
                continue
            assert at is not None
            old = order[at]
            history = list(old.history)
            if _pending(old):
                conflicts += 1
                history = self._task_conflict(lst, old, "changed")
            uid = old.remote.uid if old.remote else None
            new = old.model_copy(
                update={
                    **fields,
                    "parent": parent if parent != old.id else None,
                    "remote": Remote(uid=uid, href=href, etag=etag, ics=text),
                    "history": history,
                }
            )
            if said := task_history.change_text(old, new, None, own, own):
                entry = task_history.entry(now, by, Message("{done} on the server", done=said))
                new = new.model_copy(
                    update={"history": [entry, *new.history][:HISTORY_KEPT], "updated": now}
                )
                changed += 1
            order[at] = new
        for h in gone:
            if _pending(order[at_href[h]]):
                conflicts += 1
                self._task_conflict(lst, order[at_href[h]], "changed")
        order = [
            t if t.parent not in removed_ids else t.model_copy(update={"parent": None})
            for t in order
            if t.id not in removed_ids
        ]
        counts = {"added": added, "changed": changed, "removed": len(removed_ids)}
        return order, {**counts, "conflicts": conflicts}


def _pending(t: Task) -> bool:
    return bool(t.remote and t.remote.pending)


def _etag(t: Task) -> str | None:
    return t.remote.etag if t.remote else None
