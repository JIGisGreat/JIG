"""The tray's notifications (docs/editors/window/tray.md): new mail in each account's Inbox,
calendar reminders as they fire, tasks assigned to the user once they're due, chats with
replies not seen yet, SSH keys due to be rotated (`ssh_rotation.py`), and what workflows raise
(`notifying.py`). What's been seen and dismissed
is kept in `notifications.json`, so every window and agent agrees, and anything that changes the
list is announced as `notifications`.

Each has an id that says what it's about (`mail:<account>`, `reminder:<event>:<start>`,
`task:<task>`, `chat:<chat>`, `ssh_key:<key>`, `notice:<id>`). Dismissing one sees it: an
account's mail up to now, a chat's replies, a task or a key until its due date changes, a
reminder or a workflow's for good.
Mail and chats from before the tray was first listed don't count, so an install's history
doesn't arrive all at once."""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from typing import Any

from ..calendar import moments, times
from ..storage import read_json, write_json
from ..task_statuses import UNFINISHED
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable, describe, user

# How often tasks coming due are looked for, in seconds.
TICK = 30.0
# New messages counted in an account at most; the tray says "99+" past it.
MOST_MAIL = 100
# How far behind its arrival a message's Date header may be and still be looked at, in seconds.
SKEW = 86400
# Changes that can change what's listed. Chats are heard on their own.
LISTED = (
    "mail",
    "mail_folders",
    "accounts",
    "tasks",
    "calendar_events",
    "calendars",
    "ssh_keys",
)


@dataclass
class Notices:
    """What's kept: since when anything counts, when each account's mail was seen, each chat's
    replies not seen (`{count, at}`), the due date each dismissed task and SSH key had, the
    reminders fired and workflows' notifications; and, not kept, the tasks and keys due when
    they were last looked at."""

    since: float
    mail: dict[str, float] = field(default_factory=dict)
    chats: dict[str, dict[str, float]] = field(default_factory=dict)
    tasks: dict[str, str] = field(default_factory=dict)
    reminders: dict[str, dict[str, Any]] = field(default_factory=dict)
    notes: dict[str, dict[str, Any]] = field(default_factory=dict)
    ssh: dict[str, str] = field(default_factory=dict)
    due: frozenset[str] = frozenset()

    def dump(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "mail": self.mail,
            "chats": self.chats,
            "tasks": self.tasks,
            "reminders": self.reminders,
            "notes": self.notes,
            "ssh": self.ssh,
        }


def _notes(saved: Any) -> dict[str, dict[str, Any]]:
    """Workflows' notifications as kept; one edited by hand into something else is dropped, and
    one without a time is the oldest."""
    notes = saved if isinstance(saved, dict) else {}
    out = {}
    for k, v in notes.items():
        if isinstance(v, dict):
            at = v.get("at")
            out[str(k)] = {**v, "at": float(at) if isinstance(at, (int, float)) else 0.0}
    return out


def came(row: dict[str, Any]) -> float:
    """When a message came: its arrival, or its date without one."""
    return float(row.get("arrived") or row.get("date") or 0)


def due_at(due: str) -> float:
    """When a task's due date comes: its time, or the start of its day."""
    at = datetime.fromisoformat(due if "T" in due else f"{due}T00:00")
    return at.replace(tzinfo=times.local()).timestamp()


class NotificationOps(OperationsBase):
    @cached_property
    def notices(self) -> Notices:
        saved = read_json(self.paths.notifications)
        n = Notices(
            since=float(saved.get("since") or time.time()),
            mail=dict(saved.get("mail") or {}),
            chats=dict(saved.get("chats") or {}),
            tasks=dict(saved.get("tasks") or {}),
            reminders=dict(saved.get("reminders") or {}),
            notes=_notes(saved.get("notes")),
            ssh=dict(saved.get("ssh") or {}),
        )
        if not saved:
            self._save_notices(n)

        def heard(event: dict[str, Any]) -> None:
            what, action = event.get("what"), event.get("action")
            if what == "chats" and action == "replied" and event.get("run"):
                self._chat_replied(str(event.get("id") or ""))
            elif (
                what == "chats" and action == "deleted" and n.chats.pop(str(event.get("id")), None)
            ):
                self._save_notices(n)
                self._changed("notifications")
            elif what == "reset":
                # Everything's gone: they start again from now, as on a first start.
                n.__init__(since=time.time())
                self._save_notices(n)
                self._changed("notifications")
            elif what in LISTED or what == "*":
                self._changed("notifications")

        self.listeners.add(heard)
        return n

    def _save_notices(self, n: Notices) -> None:
        # A full disk costs what's been seen after a restart, not the notifications.
        with contextlib.suppress(OSError):
            write_json(self.paths.notifications, n.dump())

    def _chat_replied(self, chat: str) -> None:
        if not chat:
            return
        n = self.notices
        was = n.chats.get(chat) or {"count": 0}
        n.chats[chat] = {"count": int(was["count"]) + 1, "at": time.time()}
        self._save_notices(n)
        self._changed("notifications")

    def notice_reminder(self, e: dict[str, Any], missed: bool) -> None:
        """A reminder as it fires (`reminders.py`), listed until it's dismissed or its event
        ends."""
        start, end = moments.bounds(e)
        key = f"reminder:{e['id']}:{start:.0f}"
        self.notices.reminders[key] = {
            "event": e["id"],
            "title": e["title"],
            "calendar": e["calendar"],
            "start": e["start"],
            "start_at": None if e["all_day"] else e["start_at"],
            "all_day": e["all_day"],
            "location": e["location"],
            # Whose event it is, so an invitation's title read by an agent counts as outside.
            "organizer": str((e.get("organizer") or {}).get("email") or ""),
            "missed": missed,
            "at": time.time(),
            "end": end,
        }
        self._save_notices(self.notices)
        self._changed("notifications")

    # ── Listing ──────────────────────────────────────────────────────────────

    async def list_notifications(self) -> list[dict[str, Any]]:
        """The tray's notifications, newest first: each one's id, kind (mail, reminder, task,
        chat, ssh_key or notice, a workflow's), when, and what it's about."""
        found = [*self._reminder_notices(), *self._task_notices()]
        found += self._ssh_key_notices(time.time())
        found += [{"id": k, "kind": "notice", **x} for k, x in self.notices.notes.items()]
        with contextlib.suppress(Invalid, NotFound, Unavailable, OSError):
            found += await self._mail_notices()
        with contextlib.suppress(Invalid, NotFound, Unavailable, OSError):
            found += await self._chat_notices()
        return sorted(found, key=lambda x: x["at"], reverse=True)

    def _reminder_notices(self) -> list[dict[str, Any]]:
        n, now = self.notices, time.time()
        ended = [k for k, r in n.reminders.items() if float(r.get("end") or 0) <= now]
        for k in ended:
            del n.reminders[k]
        if ended:
            self._save_notices(n)
        return [
            {"id": k, "kind": "reminder", **{f: v for f, v in r.items() if f != "end"}}
            for k, r in n.reminders.items()
        ]

    def _due_tasks(self, now: float) -> list[tuple[Any, Any, float]]:
        """The open tasks assigned to the user whose due date has come, with when it came."""
        out = []
        for lst, t in self.tasks.all():
            if t.assignee != "user" or not t.due or lst.set.category(t.status) not in UNFINISHED:
                continue
            with contextlib.suppress(ValueError):
                at = due_at(t.due)
                if at <= now:
                    out.append((lst, t, at))
        return out

    def _task_notices(self) -> list[dict[str, Any]]:
        n, now = self.notices, time.time()
        due = self._due_tasks(now)
        # A dismissed task that's gone, or whose due date changed, is forgotten.
        kept = {t.id: n.tasks[t.id] for _, t, _ in due if n.tasks.get(t.id) == t.due}
        if kept != n.tasks:
            n.tasks = kept
            self._save_notices(n)
        today = datetime.fromtimestamp(now, times.local()).date().isoformat()
        return [
            {
                "id": f"task:{t.id}",
                "kind": "task",
                "task": t.id,
                "list": lst.id,
                "list_name": lst.name,
                "title": t.title,
                "due": t.due,
                "overdue": t.due[:10] < today,
                "at": at,
            }
            for lst, t, at in due
            if t.id not in kept
        ]

    async def _mail_notices(self) -> list[dict[str, Any]]:
        n, out = self.notices, []
        for a in self._mail_accounts():
            inbox = self.mail_states.get(a.id).by_role("inbox")
            if inbox is None:
                continue
            # Counted by when they came, which a Date header can be behind; times are whole
            # seconds, so the tray's start counts the second it's in, and being seen doesn't.
            seen = float(n.mail.get(a.id) or 0)
            since = max(int(n.since), seen)
            with self._db():
                rows = await self.mail.find(
                    [{"account": a.id, "folders": [inbox.path]}],
                    unread=True,
                    since=since - SKEW,
                    limit=MOST_MAIL,
                )
            rows = [r for r in rows if came(r) >= int(n.since) and came(r) > seen]
            if not rows:
                continue
            latest = rows[0]
            sender = (latest.get("from") or [{}])[0]
            out.append(
                {
                    "id": f"mail:{a.id}",
                    "kind": "mail",
                    "account": a.id,
                    "name": a.name,
                    "folder": inbox.path,
                    "count": len(rows),
                    "from": sender.get("name") or sender.get("address") or "",
                    "subject": latest.get("subject") or "",
                    "at": max(came(r) for r in rows),
                }
            )
        return out

    async def _chat_notices(self) -> list[dict[str, Any]]:
        n, out = self.notices, []
        if not n.chats:
            return out
        names = {a.key: a.name for a, _ in self.agents.list()}
        gone = []
        for cid, c in list(n.chats.items()):
            with self._db():
                chat = await self.chats.get(cid)
            if chat is None:
                gone.append(cid)
                continue
            out.append(
                {
                    "id": f"chat:{cid}",
                    "kind": "chat",
                    "chat": cid,
                    "title": chat["title"],
                    "agent": names.get(chat["agent"], ""),
                    "count": int(c["count"]),
                    "at": float(c["at"]),
                }
            )
        for cid in gone:
            n.chats.pop(cid, None)
        if gone:
            self._save_notices(n)
        return out

    # ── Dismissing ───────────────────────────────────────────────────────────

    async def dismiss_notifications(
        self, ids: list[str] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """See notifications by id, or every one listed with none given: an account's mail up
        to now, a chat's replies, a task until its due date changes, a reminder or a workflow's
        for good. The ids dismissed; one that isn't listed is left out."""
        listed = {x["id"]: x for x in await self.list_notifications()}
        wanted = list(listed) if ids is None else [i.strip() for i in ids if i.strip()]
        n, now, done = self.notices, time.time(), []
        for nid in wanted:
            x = listed.get(nid)
            if x is None:
                continue
            kind = x["kind"]
            if kind == "mail":
                n.mail[x["account"]] = now
            elif kind == "chat":
                n.chats.pop(x["chat"], None)
            elif kind == "task":
                n.tasks[x["task"]] = x["due"]
            elif kind == "ssh_key":
                n.ssh[x["key"]] = x["due"]
            elif kind == "notice":
                n.notes.pop(nid, None)
            else:
                n.reminders.pop(nid, None)
            done.append(nid)
        if done:
            self._save_notices(n)
            self._changed(
                "notifications", action="dismissed", ids=done, by=describe(cause or user())
            )
        return {"dismissed": done}

    # ── Watching ─────────────────────────────────────────────────────────────

    async def watch_notifications(self) -> None:
        """Announce tasks coming due as their time comes, and SSH keys due to be rotated, from
        start-up for as long as the engine runs."""
        n = self.notices
        while True:
            now = time.time()
            due = frozenset(t.id for _, t, _ in self._due_tasks(now))
            due |= {f"ssh_key:{k.id}" for k, _ in self._ssh_due(now)}
            if due != n.due:
                n.due = due
                self._changed("notifications")
            await asyncio.sleep(TICK)
