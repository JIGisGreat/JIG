"""The tray's notifications (docs/editors/window/tray.md): tasks once they're due, reminders as
they fire, new mail in an Inbox and chats' replies, each dismissed for all windows and agents."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from email.utils import formatdate

from helpers import OUT, link, node, sock, state
from mail_data import message
from test_agents import client
from test_assets import doc, grp, run
from test_mail_sync import connected, imap_server, nothing_found, sync

from jig.calendar import times

__all__ = ["imap_server", "nothing_found"]


def ok(res):
    assert res.status_code == 200, res.text
    return res.json()


def listed(c) -> dict[str, dict]:
    return {x["id"]: x for x in ok(c.get("/api/notifications"))}


def dismiss(c, *ids: str) -> list[str]:
    return ok(c.post("/api/notifications/dismiss", json={"ids": list(ids)}))["dismissed"]


def test_tasks_once_due_until_finished_or_dismissed(tmp_path):
    now = datetime.now(times.local())
    past = (now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M")
    later = (now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
    yesterday = (now - timedelta(days=1)).date().isoformat()
    with client(tmp_path) as c:
        due = ok(c.post("/api/tasks", json={"title": "Send the report", "due": past}))
        old = ok(c.post("/api/tasks", json={"title": "Call back", "due": yesterday}))
        ok(c.post("/api/tasks", json={"title": "Not yet", "due": later}))
        ok(c.post("/api/tasks", json={"title": "Theirs", "due": past, "assignee": None}))
        got = listed(c)
        assert set(got) == {f"task:{due['id']}", f"task:{old['id']}"}
        assert got[f"task:{old['id']}"]["overdue"] is True
        assert got[f"task:{due['id']}"]["title"] == "Send the report"

        # Dismissed, it stays away until its due date changes.
        assert dismiss(c, f"task:{due['id']}", "task:nothing") == [f"task:{due['id']}"]
        assert set(listed(c)) == {f"task:{old['id']}"}
        ok(c.patch(f"/api/tasks/{due['id']}", json={"due": yesterday}))
        assert f"task:{due['id']}" in listed(c)

        # Finished, it's gone.
        ok(c.patch(f"/api/tasks/{old['id']}", json={"status": "done"}))
        assert set(listed(c)) == {f"task:{due['id']}"}

        # Kept: a new engine on the same folder knows what was dismissed.
        dismiss(c, f"task:{due['id']}")
    with client(tmp_path) as c:
        assert listed(c) == {}


def test_reminders_and_chats_and_the_nodes(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        start = datetime.now(times.local()) + timedelta(minutes=10)
        e = {
            "id": "ev1",
            "calendar": "work",
            "title": "Call",
            "location": "Room 4",
            "all_day": False,
            "start": start.strftime("%Y-%m-%dT%H:%M"),
            "end": (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(minutes=30)).isoformat(),
        }
        ops.notice_reminder(e, False)
        # One whose event is over is dropped.
        ops.notice_reminder(
            {**e, "id": "ev0", "end_at": (start - timedelta(hours=1)).isoformat()}, True
        )
        [reminder] = listed(c).values()
        assert reminder["kind"] == "reminder" and reminder["event"] == "ev1"
        assert reminder["location"] == "Room 4" and "end" not in reminder

        chat = ok(c.post("/api/chats", json={"title": "Plans"}))
        for _ in range(2):
            ops._changed("chats", id=chat["id"], action="replied", run="r")
        got = listed(c)[f"chat:{chat['id']}"]
        assert got["count"] == 2 and got["title"] == "Plans"

        g = grp(
            [node("d", "system.dismiss_notifications", values={"ids": [reminder["id"]]}), OUT],
            [link("d", "dismissed", "out", "v")],
            outputs=[sock("v", "json")],
        )
        out = run(c, doc("r", {"root": g}))
        assert out["status"] == "succeeded", out
        assert out["outputs"]["v"] == [reminder["id"]]
        assert set(listed(c)) == {f"chat:{chat['id']}"}

        # A deleted chat's replies go with it.
        ok(c.delete(f"/api/chats/{chat['id']}"))
        assert listed(c) == {}


def test_new_mail_in_the_inbox_until_seen(tmp_path, imap):
    imap.add("INBOX", message("Already there"), arrived=time.time() - 3600)
    with connected(tmp_path, imap) as c:
        sync(c)
        assert listed(c) == {}
        now = formatdate(time.time())
        imap.add("INBOX", message("Lunch?", sender="Ana Lima <ana@example.com>", date=now))
        imap.add("Sent", message("Mine", date=now))
        sync(c)
        [mail] = listed(c).values()
        assert mail["id"] == "mail:work" and mail["count"] == 1
        assert mail["from"] == "Ana Lima" and mail["subject"] == "Lunch?"

        assert dismiss(c) == []  # none named
        assert ok(c.post("/api/notifications/dismiss", json={}))["dismissed"] == ["mail:work"]
        assert listed(c) == {}
        # Whole seconds: one that comes in the second it was seen in isn't new.
        later = time.time() + 2
        imap.add("INBOX", message("Again", date=formatdate(later)), arrived=later)
        sync(c)
        assert listed(c)["mail:work"]["count"] == 1
