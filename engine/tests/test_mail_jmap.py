"""Mail over JMAP (docs/communication/mail/servers-and-syncing.md#jmap): the session found at
`/.well-known/jmap`, Test Account, folders and messages indexed and kept by Email/changes, changes
made in JIG, a body fetched and text searched, sending with EmailSubmission, drafts, folders made,
renamed and deleted, and the event source watched. `jmap_server.py`'s server stands in for the
account's."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from email import message_from_bytes, policy
from typing import Any

import pytest
from helpers import state
from jmap_server import URL, JmapServer
from mail_data import message
from test_operations import client

from jig.accounts import http
from jig.accounts.jmap import session_url


@pytest.fixture(name="jmap")
def jmap_server(monkeypatch) -> JmapServer:
    s = JmapServer()
    monkeypatch.setattr(http, "TRANSPORT", s.transport())
    return s


@contextmanager
def connected(tmp_path, address: str = URL) -> Iterator[Any]:
    with client(tmp_path, environ={"WORK_PASSWORD": "pw"}) as c:
        c.post(
            "/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"}
        )
        res = c.patch("/api/accounts/work", json={"uses": ["mail"], "jmap": address})
        assert res.status_code == 200, res.text
        yield c


def sync(c, **body) -> dict:
    res = c.post("/api/mail-folders/sync", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def found(c, **params) -> list[dict]:
    res = c.get("/api/mail", params=params)
    assert res.status_code == 200, res.text
    return res.json()["messages"]


def subjects(c, folder: str) -> list[str]:
    return [m["subject"] for m in found(c, folder=folder)]


def post(c, path: str, **body) -> dict:
    res = c.post(path, json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_the_address_is_checked_and_the_session_found(tmp_path, jmap):
    assert session_url("https://mail.example.com") == "https://mail.example.com/.well-known/jmap"
    assert session_url("https://api.fastmail.com/jmap/session").endswith("/jmap/session")
    assert session_url("http://127.0.0.1:8080/").startswith("http://127.0.0.1:8080/")
    with connected(tmp_path) as c:
        res = c.patch("/api/accounts/work", json={"jmap": "http://mail.example.com"})
        assert res.status_code == 400 and "https://" in res.text
        tested = post(c, "/api/accounts/work/test")
        assert tested["ok"], tested
        assert tested["folders"] == 5 and "5 folders" in tested["message"]
        assert "GET /.well-known/jmap" in jmap.said


def test_a_password_refused_as_basic_is_tried_as_a_bearer_token(tmp_path, monkeypatch):
    s = JmapServer(bearer=True)
    monkeypatch.setattr(http, "TRANSPORT", s.transport())
    with client(tmp_path, environ={"WORK_PASSWORD": "token"}) as c:
        c.post(
            "/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"}
        )
        c.patch("/api/accounts/work", json={"uses": ["mail"], "jmap": URL})
        assert post(c, "/api/accounts/work/test")["ok"]


def test_fastmail_is_found_with_its_jmap_address(tmp_path, jmap):
    with client(tmp_path) as c:
        made = post(c, "/api/accounts", kind="standard", email="me@fastmail.com", name="Fast")
        assert made["jmap"] == "https://api.fastmail.com/jmap/session"


def test_folders_and_messages_are_indexed_and_kept_by_their_changes(tmp_path, jmap):
    first = jmap.add("Inbox", message("Older", date="Sun, 08 Nov 2026 09:00:00 -0500"))
    jmap.add("Inbox", message("Newer"), ("$seen",))
    jmap.add("All Mail", message("Everything"))
    with connected(tmp_path) as c:
        assert sync(c)["added"] == 2
        listed = {f["path"]: f for f in c.get("/api/mail-folders").json()["folders"]}
        assert {f["role"] for f in listed.values()} >= {"inbox", "drafts", "sent", "trash"}
        assert not listed["All Mail"]["synced"] and listed["Inbox"]["unread"] == 1
        newer, older = found(c, folder="inbox")
        assert (newer["subject"], newer["read"], older["read"]) == ("Newer", True, False)
        assert newer["from"]["address"] == "ana@example.com" and newer["message_id"].startswith("<")
        # Changed on the server: flagged, a new one, one gone, and one in a second mailbox.
        jmap.patch(first, {"keywords/$flagged": True})
        jmap.add("Inbox", message("Newest", date="Tue, 10 Nov 2026 09:00:00 -0500"))
        jmap.destroy(next(e["id"] for e in jmap.in_box("Inbox") if b"Newer" in e["raw"]))
        trash = jmap.box("Trash")
        jmap.patch(first, {f"mailboxIds/{trash}": True})
        assert sync(c) == {"added": 2, "changed": 1, "removed": 1}
        assert subjects(c, "inbox") == ["Newest", "Older"]
        assert found(c, folder="inbox")[1]["flagged"] and subjects(c, "trash") == ["Older"]
        assert "Email/changes" in jmap.said
        # Too long ago to say what changed: each folder read whole and compared.
        jmap.patch(first, {f"mailboxIds/{trash}": None})
        jmap.oldest = jmap.state + 1
        sync(c)
        assert subjects(c, "inbox") == ["Newest", "Older"] and subjects(c, "trash") == []


def test_changes_in_jig_go_to_the_server(tmp_path, jmap):
    one = jmap.add("Inbox", message("Report", text="The numbers are in"))
    with connected(tmp_path) as c:
        sync(c)
        (m,) = found(c, folder="inbox")
        post(c, "/api/mail/update", messages=[m["id"]], read=True, flagged=True)
        assert jmap.emails[one]["keywords"] == {"$seen": True, "$flagged": True}
        moved = post(c, "/api/mail/update", messages=[m["id"]], folder="Trash")
        assert set(jmap.emails[one]["mailboxIds"]) == {jmap.box("Trash")}
        assert subjects(c, "trash") == ["Report"] and found(c, folder="trash")[0]["id"] == m["id"]
        # Put back, then a body read and the server searched.
        post(c, "/api/mail/update", previous=moved["previous"])
        assert set(jmap.emails[one]["mailboxIds"]) == {jmap.box("Inbox")}
        got = c.get(f"/api/mail/{m['id']}").json()
        assert got["text"].strip() == "The numbers are in"
        assert [x["subject"] for x in found(c, text="numbers", folder="inbox")] == ["Report"]
        # Deleted: to the Trash, then for good.
        assert post(c, "/api/mail/delete", messages=[m["id"]])["moved"] == 1
        assert post(c, "/api/mail/delete", messages=[m["id"]])["deleted"] == 1
        assert one not in jmap.emails and found(c) == []


def test_mail_is_sent_with_a_submission_and_kept_in_sent(tmp_path, jmap):
    orig = jmap.add("Inbox", message("Plans", sender="Ana <ana@lima.br>"))
    jmap.refuse = {"nobody@example.org"}
    with connected(tmp_path) as c:
        sync(c)
        (m,) = found(c, folder="inbox")
        done = post(
            c,
            "/api/mail/send",
            reply_to=m["id"],
            bcc="cy@example.org, nobody@example.org",
            text="Sounds good",
        )
        (sent,) = jmap.sent
        assert sent["from"] == "me@example.com"
        assert sent["to"] == ["ana@lima.br", "cy@example.org"]
        assert done["refused"] == ["nobody@example.org"]
        assert b"Bcc:" not in sent["raw"]
        assert message_from_bytes(sent["raw"], policy=policy.default)["Subject"] == "Re: Plans"
        assert jmap.emails[orig]["keywords"].get("$answered")
        (copy,) = jmap.in_box("Sent")
        assert "$draft" not in copy["keywords"] and jmap.in_box("Drafts") == []
        assert done["id"] == found(c, folder="sent")[0]["id"]
        assert found(c, folder="inbox")[0]["answered"]
        res = c.post("/api/mail/send", json={"to": "nobody@example.org", "text": "Hi"})
        assert res.status_code == 400 and "refused" in res.text
        assert len(jmap.in_box("Drafts")) == 0


def test_drafts_are_saved_replaced_and_sent(tmp_path, jmap):
    with connected(tmp_path) as c:
        sync(c)
        draft = post(c, "/api/mail/draft", to="bo@example.org", subject="Idea")
        (kept,) = jmap.in_box("Drafts")
        assert kept["keywords"] == {"$seen": True, "$draft": True}
        second = post(
            c, "/api/mail/draft", to="bo@example.org", subject="Better", draft=draft["id"]
        )
        assert subjects(c, "drafts") == ["Better"] and len(jmap.in_box("Drafts")) == 1
        post(c, "/api/mail/send", draft=second["id"])
        assert jmap.in_box("Drafts") == [] and subjects(c, "sent") == ["Better"]


def test_folders_are_made_renamed_and_deleted(tmp_path, jmap):
    with connected(tmp_path) as c:
        sync(c)
        made = post(c, "/api/mail-folders", account="work", name="Projects")
        assert made["path"] == "Projects" and jmap.box("Projects") == made["id"]
        inner = post(c, "/api/mail-folders", account="work", name="Été", parent="Projects")
        assert inner["path"] == "Projects/Été"
        jmap.add(made["id"], message("Kept"))
        sync(c, folder="Projects")
        renamed = post(
            c, "/api/mail-folders/rename", account="work", folder="Projects", name="Work"
        )
        assert renamed["id"] == made["id"] and renamed["path"] == "Work"
        assert subjects(c, made["id"]) == ["Kept"]
        names = {f["path"] for f in c.get("/api/mail-folders").json()["folders"]}
        assert "Work/Été" in names
        gone = post(c, "/api/mail-folders/delete", account="work", folder="Work/Été")
        assert gone["deleted"] == "Work/Été" and inner["id"] not in jmap.mailboxes


def test_the_event_source_is_watched(tmp_path, jmap):
    with connected(tmp_path) as c:
        sync(c)
        ops = state(c).ops
        assert "PUSH" in ops.mail_states.get("work").capabilities
        jmap.add("Inbox", message("Just now"))
        jmap.pushes = [{"Email": "x"}]
        watching = c.portal.start_task_soon(ops._jmap_watch, "work")  # noqa: SLF001
        try:
            deadline = time.time() + 5
            while not found(c) and time.time() < deadline:
                time.sleep(0.05)
            assert [m["subject"] for m in found(c)] == ["Just now"]
        finally:
            watching.cancel()
