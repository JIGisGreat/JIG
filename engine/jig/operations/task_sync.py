"""Task lists synced over CalDAV (docs/communication/calendar/tasks-over-caldav.md): linked to a
calendar of tasks on an account's server, found as calendars are, and synced by their loop
(`caldav.py`) in the same way: JIG's changes first, each with the ETag it was read at, then the
server's (`task_taking.py`), the server's copy kept in a conflict.

The list stays a file, changed through the task operations. A change to what a VTODO carries
marks its task `pending` (*Not Synced*) until it's sent; a task deleted, or moved to another
list, leaves `{id, href, etag, title, uid, ics}` in its list's `deleted` until the server's is."""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

from .. import accounts, change_history, task_ical
from ..accounts.dav import Collection
from ..accounts.syncing import Adapter, Conflict, Unfinished
from ..messages import message_of
from ..tasks import HISTORY_KEPT, ListSync, Remote, Task, TaskList
from .base import Cause, Invalid, Unsent
from .errors import UNSENT
from .looping import step
from .online import OnlineOps

# Every five minutes, as an account's calendars.
SYNC_EVERY = 5 * 60.0
ICON = "lucide:list-checks"


def _key(list_id: str) -> str:
    """A list's place among the loop's calendars (`Syncing.soon` and `locks`)."""
    return f"task_list:{list_id}"


def _unsent(lst: TaskList) -> int:
    """How many of a synced list's changes are still to send: deletions and tasks."""
    gone = len(lst.sync.deleted) if lst.sync else 0
    return gone + sum(1 for t in lst.tasks if t.remote and t.remote.pending)


def _differs(a: Task, b: Task) -> bool:
    return any(getattr(a, k) != getattr(b, k) for k in task_ical.FIELDS)


class TaskSyncOps(OnlineOps):
    # ── Changes in JIG, marked to send ───────────────────────────────────────

    def _tasks_outgoing(self, lst: TaskList) -> TaskList:
        """`lst`, about to be saved by a task operation, as syncing needs it: each task whose
        VTODO changed marked to send, one put back by undo where its deletion hasn't gone yet
        found there again, and each one gone left to delete on the server. A list the server
        lets only be read refuses such a change."""
        link = lst.sync
        if link is None:
            return lst
        old = self.tasks.lists.get(lst.id)
        before = {t.id: t for t in old.tasks} if old else {}
        deleted = list(link.deleted)
        order: list[Task] = []
        changed = False
        for t in lst.tasks:
            was = before.get(t.id)
            if was is not None and not _differs(was, t):
                order.append(t)
                continue
            if was is not None:
                remote = (was.remote or Remote()).model_copy(update={"pending": True})
            elif back := next((d for d in deleted if d.get("id") == t.id), None):
                deleted.remove(back)
                fields = {k: back.get(k) for k in ("uid", "href", "etag", "ics")}
                remote = Remote(**fields, pending=True)
            else:
                remote = Remote(pending=True)
            order.append(t.model_copy(update={"remote": remote}))
            changed = True
        here = {t.id for t in lst.tasks}
        for t in before.values():
            if t.id not in here and t.remote and t.remote.href:
                gone = {"id": t.id, "title": t.title, **t.remote.model_dump(exclude={"pending"})}
                deleted.append(gone)
                changed = True
        if not changed:
            return lst
        if not link.writable:
            raise Invalid(
                "“{name}” is kept on its account's server, which lets it only be read: its tasks "
                "can be given assignees, links and workflows in JIG, but not changed",
                name=lst.name,
            )
        self._send_list_soon(lst.id)
        return lst.model_copy(
            update={"tasks": order, "sync": link.model_copy(update={"deleted": deleted})}
        )

    def _send_list_soon(self, list_id: str) -> None:
        self.syncing.soon.add(_key(list_id))
        self._wake_sync()

    # ── Linking a list ───────────────────────────────────────────────────────

    def _linked_list(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create Task List's `account` and `url` as a list's link: the account's, at an address
        on its server not linked already, shown again if it was left out. Its tasks come with its
        first sync, in a moment; whether it can be changed, as its account's calendars are next
        looked for."""
        account, url = str(data.pop("account", "") or ""), str(data.pop("url", "") or "").strip()
        a = next((a for a in self.accounts.items if a.id == account), None)
        if a is None:
            raise Invalid(
                "no account {account}: a synced task list names its account", account=repr(account)
            )
        if not url:
            raise Invalid("a synced task list needs its calendar's address on the server (url)")
        if any(
            x.sync and (x.sync.account, x.sync.url) == (a.id, url)
            for x in self.tasks.lists.values()
        ):
            raise Invalid(
                "“{name}”'s calendar at {url} is a task list in JIG already", name=a.name, url=url
            )
        if any(x.get("url") == url and x.get("what") == "tasks" for x in a.left_out):
            self.accounts.leave_out(a.id, url, "", out=False, what="tasks")
            self._changed("accounts", id=a.id)
        self.syncing.found.pop(a.id, None)
        data.pop("tasks", None)  # they're the server's
        return {**data, "icon": data.get("icon") or ICON, "sync": {"account": a.id, "url": url}}

    async def _unlinked_list(self, lst: TaskList, discard: bool) -> TaskList:
        """A synced list deleted in JIG: its changes sent first, refused (`Unsent`) when they
        can't be unless `discard`; then left out, kept on its server, and not added again.
        Returns it as it is now."""
        if lst.sync is not None and not discard and _unsent(lst):
            try:
                await self._sync_task_list(lst.id)
            except Invalid as e:
                n = _unsent(self._task_list(lst.id))
                raise Unsent(UNSENT, n, name=lst.name, error=e) from e
            lst = self._task_list(lst.id)
        if lst.sync is not None:
            with contextlib.suppress(LookupError):
                self.accounts.leave_out(lst.sync.account, lst.sync.url, lst.name, what="tasks")
                self._changed("accounts", id=lst.sync.account)
        return lst

    def _found_task_list(self, account: str, col: Collection) -> None:
        """A calendar of tasks on an account's server: its list in JIG kept up to date with
        whether it can be changed, or added, unless the user left it out. One of events too is
        offered in Preferences rather than added, so a server whose every calendar takes tasks
        doesn't fill the Tasks editor."""
        a = self.accounts.get(account)
        mine = next(
            (
                x
                for x in self.tasks.lists.values()
                if x.sync and (x.sync.account, x.sync.url) == (a.id, col.url)
            ),
            None,
        )
        if mine is not None:
            assert mine.sync is not None
            if mine.sync.writable != col.writable:
                link = mine.sync.model_copy(update={"writable": col.writable})
                self.tasks.save(mine.model_copy(update={"sync": link}))
                self._changed("tasks", list=mine.id, action="list")
            return
        if any(x.get("url") == col.url and x.get("what") == "tasks" for x in a.left_out):
            return
        if "VEVENT" in col.components:
            self.accounts.leave_out(a.id, col.url, col.name, what="tasks")
            self._changed("accounts", id=a.id)
            return
        lst = TaskList(
            name=col.name or a.name,
            icon=ICON,
            sync=ListSync(account=a.id, url=col.url, writable=col.writable),
        )
        self.tasks.save(lst)
        self._tasks_changed(lst, f"Added the task list “{lst.name}” from “{a.name}”", None, "list")
        self._send_list_soon(lst.id)

    # ── The loop ─────────────────────────────────────────────────────────────

    async def _sync_due_task_lists(self, accounts_here: set[str], now: float) -> None:
        """Called by the calendars' loop: a synced list whose account is gone removed, and each
        one due, or changed in JIG, synced."""
        s = self.syncing
        for lst in list(self.tasks.lists.values()):
            if lst.sync is None:
                continue
            if lst.sync.account not in accounts_here:
                self.tasks.delete(lst.id)
                text = f"Removed the task list “{lst.name}” with its account"
                self._tasks_changed(lst, text, None, "list")
                self._forget(f"task_list:{lst.id}", *(f"task:{t.id}" for t in lst.tasks))
                continue
            due = _key(lst.id) in s.soon or (lst.sync.fetched or 0) + SYNC_EVERY <= now
            if due:
                s.soon.discard(_key(lst.id))
                with step(self.log, f"Syncing the task list “{lst.name}”"):
                    await self._sync_task_list(lst.id)

    # ── Syncing one list ─────────────────────────────────────────────────────

    async def sync_task_list(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Sync a list linked to an account's calendar now: how many changes were sent, how many
        tasks were added, changed and removed, and how many conflicts kept the server's copy."""
        lst = self._task_list(ref)
        if lst.sync is None:
            raise Invalid("“{name}” is kept only in JIG, so there's nothing to sync", name=lst.name)
        return {"list": lst.id, **await self._sync_task_list(lst.id)}

    def _save_link(self, list_id: str, **fields: Any) -> TaskList:
        lst = self.tasks.lists[list_id]
        assert lst.sync is not None
        now = lst.model_copy(update={"sync": lst.sync.model_copy(update=fields)})
        self.tasks.save(now)
        return now

    async def _sync_task_list(self, list_id: str) -> dict[str, Any]:
        lock = self.syncing.locks.setdefault(_key(list_id), asyncio.Lock())
        async with lock:
            lst = self._task_list(list_id)
            assert lst.sync is not None
            a = next((x for x in self.accounts.items if x.id == lst.sync.account), None)
            try:
                if a is None:
                    raise Invalid("Its account ({account}) is gone", account=lst.sync.account)
                server = await self.account_adapter(a.id, "tasks")
                sent, conflicts = await self._send_tasks(lst.id, server)
                counts = await self._take_tasks(lst.id, server, a.name)
            except (Invalid, accounts.DavError) as e:
                why = str(e)
                if lst.id in self.tasks.lists:
                    was = self.tasks.lists[lst.id].sync
                    self._save_link(
                        lst.id, error=why, error_said=message_of(e), fetched=time.time()
                    )
                    said = f"Couldn't sync the task list “{lst.name}”: {why}"
                    fresh = was is not None and was.error != why
                    self.online.failed(lst.sync.url, f"tasks:{lst.id}", e, said if fresh else None)
                    self._changed("tasks", list=lst.id, action="list")
                raise Invalid(why) from e
            self.online.reached(lst.sync.url, f"tasks:{lst.id}")
            if lst.id in self.tasks.lists:
                self._save_link(lst.id, error=None, error_said=None, fetched=time.time())
                self._changed("tasks", list=lst.id, action="list")
            counts["conflicts"] += conflicts
            return {**counts, "sent": sent}

    async def _send_tasks(self, list_id: str, server: Adapter) -> tuple[int, int]:
        """Deletions, then changed and new tasks, each sent with the ETag it was read at."""
        lst = self.tasks.lists[list_id]
        assert lst.sync is not None
        url, sent, conflicts = lst.sync.url, 0, 0
        done: list[str] = []
        try:
            for gone in lst.sync.deleted:
                try:
                    await server.delete(url, gone["href"], gone.get("etag"))
                    sent += 1
                except Conflict:
                    conflicts += 1
                    self._task_conflict(lst, gone.get("title") or "", "deleted")
                done.append(gone["href"])
        finally:
            if done and list_id in self.tasks.lists:
                now = self.tasks.lists[list_id].sync
                assert now is not None
                self._save_link(list_id, deleted=[d for d in now.deleted if d["href"] not in done])
        uids = {t.id: t.uid for t in lst.tasks}
        for t in [t for t in lst.tasks if t.remote and t.remote.pending]:
            assert t.remote is not None
            href = t.remote.href or server.new_href(url, t.uid)
            text = task_ical.written(t, lst.set, uids.get(t.parent or ""))
            history, unfinished = None, None
            try:
                href, etag = await server.put(
                    url, href, text, t.remote.etag if t.remote.href else None
                )
                sent += 1
            except Conflict:
                # The server's copy comes in next, over this one; the change is in its history.
                conflicts += 1
                etag, text = t.remote.etag, t.remote.ics
                history = self._task_conflict(lst, t, "changed")
            except Unfinished as e:  # kept where it was made, the rest sent next time
                href, etag, unfinished = e.href, e.etag, e
            self._task_sent(list_id, t, href, etag, text, history, unfinished is None)
            if unfinished is not None:
                raise unfinished
        return sent, conflicts

    def _task_sent(
        self,
        list_id: str,
        t: Task,
        href: str,
        etag: str | None,
        text: str | None,
        history: list[dict[str, Any]] | None,
        done: bool = True,
    ) -> None:
        """A task sent (or not, `history` saying why): where it is on the server, and no longer
        pending unless it changed again meanwhile or isn't `done` (made there, the rest to send).
        One deleted meanwhile is deleted there too."""
        lst = self.tasks.lists.get(list_id)
        if lst is None or lst.sync is None:
            return
        at = lst.index(t.id)
        if at < 0:
            gone = {"id": t.id, "title": t.title, "href": href, "etag": etag, "uid": t.uid}
            self._save_link(list_id, deleted=[*lst.sync.deleted, gone])
            return
        now = lst.tasks[at]
        again = now.updated != t.updated
        remote = Remote(
            uid=t.remote.uid if t.remote else None,
            href=href,
            etag=etag,
            ics=text,
            pending=again or not done,
        )
        update: dict[str, Any] = {"remote": remote}
        if history is not None:
            update["history"] = history
        order = list(lst.tasks)
        order[at] = now.model_copy(update=update)
        self.tasks.save(lst.model_copy(update={"tasks": order}))

    def _task_conflict(self, lst: TaskList, t: Task | str, what: str) -> list[dict[str, Any]]:
        """Both changed: the server's copy is kept, and JIG's change is said in Info and, for a
        task still here, its history (returned)."""
        title = t if isinstance(t, str) else t.title
        history = [] if isinstance(t, str) else list(t.history)
        change = history[0]["text"] if history else ""
        said = f" ({change})" if change and what == "changed" else ""
        yours = "deletion" if what == "deleted" else "change"
        self.log.warning(
            f"“{title or 'A task'}” changed in “{lst.name}” on the server too, so the server's "
            f"copy was kept and your {yours}{said} wasn't sent",
            notify=True,
            task_list={"id": lst.id, "name": lst.name},
        )
        entry = change_history.entry(
            time.time(), {"kind": "jig", "text": "JIG"}, change_history.not_sent(history, what)
        )
        return [entry, *history][:HISTORY_KEPT]
