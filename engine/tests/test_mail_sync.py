"""Syncing accounts' mail (docs/communication/mail/servers-and-syncing.md#syncing): folders listed
with their roles, messages indexed newest first, flags and deletions taken with QRESYNC, CONDSTORE
or neither, a new UIDVALIDITY indexed again, the Inbox watched with IDLE, and an account's mail
removed with it. `mail_server.py`'s server stands in for the account's."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx2 as httpx
import pytest
from helpers import state
from mail_server import ImapServer, message
from test_operations import client

from jig.accounts import http


@pytest.fixture(autouse=True)
def nothing_found(monkeypatch):
    """Finding servers from the email address finds nothing: the test gives its own."""
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(404)))


@pytest.fixture(name="imap")
def imap_server() -> Iterator[ImapServer]:
    s = ImapServer()
    yield s
    s.stop()


@contextmanager
def connected(tmp_path, server: ImapServer) -> Iterator[Any]:
    """A client with the account Work, used for mail on `server`."""
    with client(tmp_path, environ={"WORK_PASSWORD": "pw"}) as c:
        mail_account(c, server)
        yield c


def mail_account(c, server: ImapServer) -> None:
    c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"})
    res = c.patch(
        "/api/accounts/work",
        json={"uses": ["mail"], "imap": server.url, "smtp": "smtp://127.0.0.1:1"},
    )
    assert res.status_code == 200, res.text


def sync(c, **body) -> dict:
    res = c.post("/api/mail-folders/sync", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def found(c, **params) -> list[dict]:
    res = c.get("/api/mail", params=params)
    assert res.status_code == 200, res.text
    return res.json()["messages"]


def folders(c) -> dict[str, dict]:
    return {f["path"]: f for f in c.get("/api/mail-folders").json()["folders"]}


def test_folders_are_listed_with_their_roles_and_messages_indexed_newest_first(tmp_path, imap):
    imap.add("INBOX", message("Older", date="Sun, 08 Nov 2026 09:00:00 -0500"))
    imap.add("INBOX", message("Newer"), flags=("\\Seen",))
    imap.add(
        "Sent",
        message(
            "Sent one",
            sender="me@example.com",
            to="Bo <bo@example.org>",
            date="Mon, 09 Nov 2026 08:00:00 -0500",
        ),
        ("\\Seen",),
    )
    with connected(tmp_path, imap) as c:
        assert sync(c) == {"added": 3, "changed": 0, "removed": 0}
        listed = folders(c)
        assert {k: v["role"] for k, v in listed.items()} == {
            "Inbox": "inbox",
            "Drafts": "drafts",
            "Sent": "sent",
            "Été": None,
            "[Gmail]/All Mail": None,
        }
        # Gmail's All Mail repeats the others, so it isn't synced.
        assert not listed["[Gmail]/All Mail"]["synced"] and listed["Été"]["synced"]
        assert (listed["Inbox"]["messages"], listed["Inbox"]["unread"]) == (2, 1)
        inbox = found(c, folder="inbox")
        assert [m["subject"] for m in inbox] == ["Newer", "Older"]
        assert inbox[0]["from"] == {"name": "Ana Lima", "address": "ana@example.com"}
        assert inbox[0]["read"] and not inbox[1]["read"]
        assert [m["subject"] for m in found(c, to="bo@example")] == ["Sent one"]
        assert [m["subject"] for m in found(c, unread=True)] == ["Older"]
        assert [m["subject"] for m in found(c, since="2026-11-09")] == ["Newer", "Sent one"]
        # Nothing new: nothing's fetched again.
        assert sync(c) == {"added": 0, "changed": 0, "removed": 0}


@pytest.mark.parametrize(
    ("condstore", "qresync", "asked"),
    [(True, True, "QRESYNC ("), (True, False, "CHANGEDSINCE"), (False, False, "(UID FLAGS)")],
)
def test_flags_and_deletions_are_taken_however_the_server_can_say_them(
    tmp_path, condstore, qresync, asked
):
    imap = ImapServer(condstore=condstore, qresync=qresync)
    try:
        one = imap.add("INBOX", message("One"))
        two = imap.add("INBOX", message("Two"))
        with connected(tmp_path, imap) as c:
            sync(c)
            imap.flag("INBOX", one, ("\\Seen", "\\Flagged", "$Work"))
            imap.expunge("INBOX", two)
            imap.add("INBOX", message("Three"))
            assert sync(c, folder="inbox") == {"added": 1, "changed": 1, "removed": 1}
            got = {m["subject"]: m for m in found(c)}
            assert set(got) == {"One", "Three"}
            assert got["One"]["read"] and got["One"]["flagged"]
            assert got["One"]["keywords"] == ["$Work"]
            assert any(asked in x for x in imap.said)
    finally:
        imap.stop()


def test_a_new_uidvalidity_indexes_the_folder_again(tmp_path, imap):
    imap.add("INBOX", message("Kept"))
    with connected(tmp_path, imap) as c:
        sync(c)
        before = found(c)[0]["id"]
        imap.renumber("INBOX")
        assert sync(c, folder="Inbox") == {"added": 1, "changed": 0, "removed": 1}
        after = found(c)
        assert [m["subject"] for m in after] == ["Kept"] and after[0]["id"] != before


def test_a_message_is_fetched_when_read_and_kept_without_marking_it_read(tmp_path, imap):
    raw = message(
        "Invoice",
        text="Your total is $42.",
        html="<p>Your <b>total</b> is $42.</p><script>x()</script>",
        attachment=("invoice.pdf", b"%PDF-1.4 " * 50),
    )
    imap.add("INBOX", raw)
    with connected(tmp_path, imap) as c:
        sync(c)
        listed = found(c)[0]
        (attached,) = listed["attachments"]
        # Its size as decoded, near enough: the server gives it encoded.
        assert attached["name"] == "invoice.pdf" and attached["type"] == "application/pdf"
        assert abs(attached["size"] - 450) < 20
        assert [m["subject"] for m in found(c, attachments=True)] == ["Invoice"]
        got = c.get(f"/api/mail/{listed['id']}", params={"html": True}).json()
        assert got["text"].strip() == "Your total is $42."
        assert "<b>total</b>" in got["html"]
        assert got["attachments"][0]["name"] == "invoice.pdf"
        assert "html" not in c.get(f"/api/mail/{listed['id']}").json()
        # Fetched once, then kept; never marked read.
        assert sum("BODY.PEEK[]" in x for x in imap.said) == 1
        assert not any(" STORE " in x for x in imap.said)
        assert not found(c)[0]["read"]
        assert c.get("/api/mail/nothing").status_code == 404


def test_text_is_looked_for_in_the_index_the_bodies_read_and_on_the_server(tmp_path, imap):
    imap.add("INBOX", message("Lunch", text="Shall we try the ramen place?"))
    imap.add("INBOX", message("Report", text="Numbers attached"))
    with connected(tmp_path, imap) as c:
        sync(c)
        assert [m["subject"] for m in found(c, text="lunch")] == ["Lunch"]
        # Only the server has the body: it's asked.
        assert [m["subject"] for m in found(c, text="ramen")] == ["Lunch"]
        assert any('TEXT "ramen"' in x for x in imap.said)
        # A quoted string can't hold a line break: the words are asked for on one line.
        found(c, text="the ramen\r\nplace")
        assert any('TEXT "the ramen place"' in x for x in imap.said)
        # A body read is matched in the index, even when the server can't be reached.
        report = found(c, subject="report")[0]
        c.get(f"/api/mail/{report['id']}")
        imap.stop()
        assert [m["subject"] for m in found(c, text="numbers")] == ["Report"]


def test_messages_with_someone_are_found_by_their_whole_address(tmp_path, imap):
    imap.add("INBOX", message("From Ana", sender="Ana Lima <Ana@Lima.br>"))
    imap.add("INBOX", message("From Hana", sender="Hana <hana@lima.br>"))
    imap.add("INBOX", message("Copied", sender="bo@x.org", to="me@example.com, ana@lima.br"))
    imap.add("INBOX", message("Other", sender="bo@x.org"))
    with connected(tmp_path, imap) as c:
        sync(c)
        # From, to or copied to her, in any case, and not an address ending in hers.
        assert {m["subject"] for m in found(c, address="ana@lima.br")} == {"From Ana", "Copied"}
        both = found(c, address="Ana <ana@lima.br>, hana@lima.br", limit=2)
        assert len(both) == 2
        assert found(c, address="lima.br") == []
        # Messages indexed before their addresses were kept are given them, once.
        store = state(c).ops.mail

        async def forget() -> None:
            await store.db.one("root", "UPDATE mail UNSET addresses; DELETE mail_count:addressed")
            store._defined = -1  # noqa: SLF001 - as a new connection would

        assert c.portal is not None
        c.portal.call(forget)
        assert {m["subject"] for m in found(c, address="ana@lima.br")} == {"From Ana", "Copied"}


def test_the_inbox_is_watched_with_idle(tmp_path, imap):
    with connected(tmp_path, imap) as c:
        sync(c)
        ops = state(c).ops
        watching = c.portal.start_task_soon(ops._watch_inbox, "work")  # noqa: SLF001
        try:
            deadline = time.time() + 5
            while not any(x.endswith("IDLE") for x in imap.said) and time.time() < deadline:
                time.sleep(0.02)
            imap.add("INBOX", message("Just now"))
            while not found(c) and time.time() < deadline:
                time.sleep(0.05)
            assert [m["subject"] for m in found(c)] == ["Just now"]
        finally:
            watching.cancel()


def test_the_loop_syncs_whats_due_and_removes_an_accounts_mail_with_it(tmp_path, imap):
    imap.add("INBOX", message("Hello"))
    with connected(tmp_path, imap) as c:
        ops = state(c).ops
        c.portal.call(ops._mail_due)  # noqa: SLF001
        assert [m["subject"] for m in found(c)] == ["Hello"]
        assert "IDLE" in ops.mail_states.get("work").capabilities
        c.get(f"/api/mail/{found(c)[0]['id']}")
        assert list(ops.mail_bodies.folder.glob("*.eml"))
        # Mail turned off: its index, bodies and folders go.
        c.patch("/api/accounts/work", json={"uses": []})
        c.portal.call(ops._mail_due)  # noqa: SLF001
        assert not ops.mail_states.accounts()
        assert not list(ops.mail_bodies.folder.glob("*.eml"))
        assert c.portal.call(ops.mail.accounts) == set()


def test_what_goes_wrong_is_kept_on_the_account(tmp_path, imap):
    with connected(tmp_path, imap) as c:
        sync(c)
        assert c.post("/api/mail-folders/sync", json={"folder": "Nowhere"}).status_code == 404
        c.patch("/api/accounts/work", json={"imap": "imap://127.0.0.1:1"})
        res = c.post("/api/mail-folders/sync", json={"account": "work"})
        assert res.status_code == 400
        assert "Can't reach" in folders(c)["Inbox"]["error"]
