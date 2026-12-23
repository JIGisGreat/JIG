"""Sending mail (docs/communication/mail/changing-and-sending.md#sending): recipients by address or
contact, text with HTML beside it and attachments, replies and forwards threaded and quoted, the
copy in Sent and the message replied to marked answered, and drafts saved, replaced and sent.
`mail_server.py`'s IMAP server and `smtp_server.py`'s SMTP server stand in for the account's."""

from __future__ import annotations

import json
from collections.abc import Iterator
from email import message_from_bytes, policy

import pytest
from helpers import state
from mail_server import ImapServer, message
from smtp_server import SmtpServer
from test_contacts import contact
from test_mail_sync import connected, found, imap_server, nothing_found, sync
from test_operations import one

__all__ = ["imap_server", "nothing_found"]


@pytest.fixture(name="smtp")
def smtp_server() -> Iterator[SmtpServer]:
    s = SmtpServer()
    yield s
    s.stop()


def sending(c, smtp: SmtpServer) -> None:
    assert c.patch("/api/accounts/work", json={"smtp": smtp.url}).is_success


def send(c, **body) -> dict:
    res = c.post("/api/mail/send", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_a_message_goes_to_addresses_and_contacts_with_a_copy_in_sent(tmp_path, imap, smtp):
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        contact(c, name="Ana Lima", emails=["ana@lima.br"])
        files = state(c).ops.paths.files
        files.mkdir(parents=True, exist_ok=True)
        (files / "notes.txt").write_text("café")
        done = send(
            c,
            to='ana lima, "Bo, B." <bo@example.org>',
            bcc=["hidden@example.net"],
            subject="Lunch",
            text="Noon?",
            html="<p>Noon?</p>",
            attachments=["notes.txt"],
        )
        assert [p["address"] for p in done["recipients"]] == [
            "ana@lima.br",
            "bo@example.org",
            "hidden@example.net",
        ]
        (got,) = smtp.sent
        assert got.sender == "me@example.com"
        assert sorted(got.recipients) == ["ana@lima.br", "bo@example.org", "hidden@example.net"]
        m = got.message
        assert "Bcc" not in m and m["To"] == 'Ana Lima <ana@lima.br>, "Bo, B." <bo@example.org>'
        assert m["Message-ID"].endswith("@example.com>")
        assert m.get_body(("plain",)).get_content().strip() == "Noon?"
        assert m.get_body(("html",)).get_content().strip() == "<p>Noon?</p>"
        (part,) = list(m.iter_attachments())
        assert (
            part.get_filename() == "notes.txt" and part.get_payload(decode=True) == "café".encode()
        )
        # The copy in Sent keeps Bcc, and is in the index.
        assert imap.subjects("Sent") == ["Lunch"]
        kept = message_from_bytes(imap.sources("Sent")[0], policy=policy.default)
        assert kept["Bcc"] == "hidden@example.net"
        assert imap.flags("Sent")["Lunch"] == {"\\Seen"}
        (copy,) = [x for x in found(c, folder="sent") if x["subject"] == "Lunch"]
        assert copy["id"] == done["id"] and done["message_id"] == copy["message_id"]


def test_a_reply_is_threaded_quoted_and_marks_the_message_answered(tmp_path, imap, smtp):
    imap.add(
        "INBOX",
        message("Plans", sender="Ana <ana@lima.br>", to="me@example.com, Bo <bo@example.org>"),
    )
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        (orig,) = found(c, folder="inbox")
        send(c, reply_to=orig["id"], reply_all=True, text="Sounds good")
        m = smtp.sent[0].message
        assert m["Subject"] == "Re: Plans" and m["To"] == "Ana <ana@lima.br>"
        assert m["Cc"] == "Bo <bo@example.org>"
        assert m["In-Reply-To"] == orig["message_id"]
        assert m["References"].endswith(orig["message_id"])
        body = m.get_body(("plain",)).get_content().replace("\r\n", "\n")
        assert body.startswith("Sounds good\n\n") and "wrote:\n>" in body
        assert imap.flags("INBOX")["Plans"] == {"\\Answered"}
        assert found(c, folder="inbox")[0]["answered"]
        # Forwarded: as an attachment, then inline.
        send(c, forward=orig["id"], to="cy@example.org")
        fwd = smtp.sent[1].message
        assert fwd["Subject"] == "Fwd: Plans" and "In-Reply-To" not in fwd
        (whole,) = list(fwd.iter_attachments())
        assert whole.get_content_type() == "message/rfc822"
        send(c, forward=orig["id"], forward_as="inline", to="cy@example.org", text="FYI")
        inline = smtp.sent[2].message.get_body(("plain",)).get_content().replace("\r\n", "\n")
        assert "-------- Forwarded Message --------" in inline and "Subject: Plans" in inline


def test_drafts_are_saved_replaced_and_sent(tmp_path, imap, smtp):
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        first = c.post("/api/mail/draft", json={"to": "bo@example.org", "subject": "Idea"})
        assert first.status_code == 200, first.text
        draft = first.json()
        assert draft["folder"] == "Drafts" and imap.subjects("Drafts") == ["Idea"]
        assert imap.flags("Drafts")["Idea"] == {"\\Draft", "\\Seen"}
        second = c.post(
            "/api/mail/draft",
            json={"to": "bo@example.org", "subject": "Better idea", "draft": draft["id"]},
        ).json()
        assert imap.subjects("Drafts") == ["Better idea"]
        assert [m["id"] for m in found(c, folder="drafts")] == [second["id"]]
        # Sent as it is, then gone from Drafts.
        done = send(c, draft=second["id"])
        assert smtp.sent[0].message["Subject"] == "Better idea"
        assert done["message_id"] == second["message_id"]
        assert imap.subjects("Drafts") == [] and found(c, folder="drafts") == []
        assert imap.subjects("Sent") == ["Better idea"]


def test_a_draft_replaced_keeps_its_attachments_and_thread(tmp_path, imap, smtp):
    """As the Mail editor writes: a reply saved as a draft at once, then replaced as it's typed,
    keeps its threading, and sent marks the message answered; a forward's draft keeps the
    message attached until it's dropped; Get Message gives a draft's Bcc."""
    imap.add("INBOX", message("Plans", sender="Ana <ana@lima.br>", message_id="<p@lima.br>"))
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        (orig,) = found(c, folder="inbox")
        files = state(c).ops.paths.files
        files.mkdir(parents=True, exist_ok=True)
        (files / "a.txt").write_text("A")
        start = c.post("/api/mail/draft", json={"reply_to": orig["id"]}).json()
        opened = c.get(f"/api/mail/{start['id']}").json()
        assert opened["subject"] == "Re: Plans" and opened["to"][0]["address"] == "ana@lima.br"
        assert "wrote:" in opened["text"]
        later = c.post(
            "/api/mail/draft",
            json={
                "draft": start["id"],
                "to": "ana@lima.br",
                "bcc": "me2@example.com",
                "subject": "Re: Plans",
                "text": "Yes\n\n" + opened["text"],
                "attachments": ["a.txt"],
            },
        ).json()
        kept = message_from_bytes(imap.sources("Drafts")[0], policy=policy.default)
        assert kept["In-Reply-To"] == "<p@lima.br>"
        assert c.get(f"/api/mail/{later['id']}").json()["bcc"][0]["address"] == "me2@example.com"
        # Replaced again with no files given, a.txt stays; sent, the original is answered.
        again = c.post(
            "/api/mail/draft",
            json={"draft": later["id"], "to": "ana@lima.br", "subject": "Re: Plans", "text": "Y"},
        ).json()
        assert [a["name"] for a in c.get(f"/api/mail/{again['id']}").json()["attachments"]] == [
            "a.txt"
        ]
        send(c, draft=again["id"], to="ana@lima.br", subject="Re: Plans", text="Yes!")
        m = smtp.sent[0].message
        assert m["In-Reply-To"] == "<p@lima.br>" and m["References"] == "<p@lima.br>"
        assert [p.get_filename() for p in m.iter_attachments()] == ["a.txt"]
        assert imap.flags("INBOX")["Plans"] == {"\\Answered"}
        assert imap.subjects("Drafts") == []
        # A forward's draft carries the message, until it's dropped.
        fwd = c.post("/api/mail/draft", json={"forward": orig["id"]}).json()
        (whole,) = c.get(f"/api/mail/{fwd['id']}").json()["attachments"]
        assert whole["type"] == "message/rfc822"
        kept_fwd = c.post(
            "/api/mail/draft", json={"draft": fwd["id"], "subject": "Fwd: Plans", "to": "x@y.org"}
        ).json()
        source = message_from_bytes(imap.sources("Drafts")[0], policy=policy.default)
        (part,) = list(source.iter_attachments())
        assert part.get_content_type() == "message/rfc822"
        assert part.get_content()["Subject"] == "Plans"
        dropped = c.post(
            "/api/mail/draft",
            json={"draft": kept_fwd["id"], "drop_attachments": [whole["name"]]},
        ).json()
        assert c.get(f"/api/mail/{dropped['id']}").json()["attachments"] == []


def test_recipients_refused_and_what_cant_be_sent(tmp_path, imap, smtp):
    smtp.refuse = {"gone@example.org"}
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        done = send(c, to="gone@example.org, bo@example.org", subject="Hi")
        assert done["refused"] == ["gone@example.org"]
        assert smtp.sent[0].recipients == ["bo@example.org"]
        all_gone = c.post("/api/mail/send", json={"to": "gone@example.org"})
        assert all_gone.status_code == 400 and "refused" in all_gone.json()["detail"]
        contact(c, name="Sam Lee", emails=["sam@lee.ca"])
        contact(c, name="Sam Lee", emails=["sam@work.ca"])
        tied = c.post("/api/mail/send", json={"to": "Sam Lee"})
        assert tied.status_code == 400 and "give the address" in tied.json()["detail"]
        assert c.post("/api/mail/send", json={"to": "Nobody"}).status_code == 404
        assert c.post("/api/mail/send", json={"subject": "Hi"}).status_code == 400
        missing = c.post("/api/mail/send", json={"to": "bo@example.org", "attachments": ["x"]})
        assert missing.status_code == 404
        assert len(smtp.sent) == 1


def test_line_breaks_in_a_subject_or_a_name_are_sent_on_one_line(tmp_path, imap, smtp):
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        send(
            c,
            to=[{"name": "Bo\nBcc: x@evil.org", "address": "bo@example.org"}],
            subject="Lunch\r\nBcc: x@evil.org",
        )
        (got,) = smtp.sent
        assert got.recipients == ["bo@example.org"]
        m = got.message
        assert m["Subject"] == "Lunch Bcc: x@evil.org" and "Bcc" not in m
        assert m["To"] == '"Bo Bcc: x@evil.org" <bo@example.org>'


def test_sending_from_an_account_without_smtp_is_refused(tmp_path):
    imap = ImapServer()
    try:
        with connected(tmp_path, imap) as c:
            c.patch("/api/accounts/work", json={"smtp": ""})
            res = c.post("/api/mail/send", json={"to": "bo@example.org"})
            assert res.status_code == 400 and "SMTP" in res.json()["detail"]
    finally:
        imap.stop()


def test_the_sending_nodes(tmp_path, imap, smtp):
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        ana = contact(c, name="Ana Lima", emails=["ana@lima.br"])
        # A contact from Find Contacts, linked into To, arrives as its JSON.
        to = json.dumps([ana])
        draft = one(c, "communication.save_draft", {"to": to, "subject": "Notes"}, "id")
        assert draft["outputs"]["r"] and imap.subjects("Drafts") == ["Notes"]
        sent = one(
            c, "communication.send_mail", {"draft": draft["outputs"]["r"]}, "recipients", "json"
        )
        assert sent["outputs"]["r"] == [{"name": "Ana Lima", "address": "ana@lima.br"}]
        assert imap.subjects("Drafts") == [] and smtp.sent[0].message["Subject"] == "Notes"
