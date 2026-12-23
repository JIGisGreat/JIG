"""Mail's parts (docs/communication/mail/README.md): IMAP's responses and folder names read,
folders' roles, messages' attachments and text, the bodies' cache, and the mail nodes. Syncing is
`test_mail_sync.py`'s."""

from __future__ import annotations

import os

from mail_server import ImapServer, message
from test_mail_sync import connected, nothing_found, sync  # noqa: F401 — a fixture
from test_operations import one

from jig.mail import Bodies, imap, utf7
from jig.mail.bodies import read, text_of_html
from jig.mail.folders import listed
from jig.mail.messages import attachments, flags_of


def test_responses_are_read_with_their_lists_strings_and_literals():
    parts = [
        b"12 FETCH (UID 7 FLAGS (\\Seen $Work) BODY[HEADER.FIELDS (FROM TO)] {11}",
        bytearray(b"From: a\r\n\r\n"),
        b' X "a \\"q\\"" NIL)',
    ]
    (item,) = imap.fetched(parts)
    assert item["UID"] == b"7"
    assert item["FLAGS"] == [b"\\Seen", b"$Work"]
    assert item["BODY[HEADER.FIELDS (FROM TO)]"] == b"From: a\r\n\r\n"
    assert item["X"] == b'a "q"'


def test_uid_sets_are_written_and_read():
    assert imap.uid_set([9, 1, 2, 3, 7, 10]) == "1:3,7,9:10"
    assert imap.uids_in("41,43:45,*") == [41, 43, 44, 45]
    assert imap.vanished([b"VANISHED (EARLIER) 3,5:6"]) == [3, 5, 6]
    assert imap.status([b"OK [UIDVALIDITY 9] x", b"4 EXISTS", b"OK [HIGHESTMODSEQ 77] y"]) == {
        "UIDVALIDITY": 9,
        "EXISTS": 4,
        "HIGHESTMODSEQ": 77,
    }


def test_folder_names_are_modified_utf7():
    for name in ("Été", "Projets & idées", "日本語", "INBOX"):
        assert utf7.decode(utf7.encode(name)) == name
    assert utf7.encode("Été") == "&AMk-t&AOk-"
    assert utf7.decode("A&-B") == "A&B"


def test_roles_come_from_special_uses_else_the_usual_names():
    rows = [
        [b"LIST", [b"\\HasNoChildren"], b".", b"INBOX"],
        [b"LIST", [b"\\Junk"], b".", b"Bulk"],
        [b"LIST", [], b".", b"INBOX.Sent Items"],
        [b"LIST", [], b".", b"Deleted Messages"],
        [b"LIST", [b"\\Noselect"], b".", b"Archive"],
        [b"LIST", [], b".", b"Spam"],
    ]
    got = {f.full: (f.role, f.selectable) for f in listed(rows)}
    assert got == {
        "Inbox": ("inbox", True),
        "Bulk": ("junk", True),
        "INBOX.Sent Items": ("sent", True),
        "Deleted Messages": ("trash", True),
        "Archive": ("archive", False),
        # A role given twice is the first's.
        "Spam": (None, True),
    }


def test_flags_and_attachments_from_the_server():
    assert flags_of([b"\\Seen", b"\\Answered", b"$label1", b"\\Recent"]) == {
        "read": True,
        "flagged": False,
        "answered": True,
        "draft": False,
        "keywords": ["$label1"],
    }
    structure = imap.parse(
        [
            b'(("text" "plain" ("charset" "utf-8") NIL NIL "7bit" 12 1 NIL NIL NIL)'
            b'("image" "png" ("name" "logo.png") "<logo>" NIL "base64" 400 NIL ("inline" NIL) NIL)'
            b'("application" "pdf" ("name" "a.pdf") NIL NIL "base64" 800 NIL '
            b'("attachment" ("filename" "Report.pdf")) NIL) "mixed")'
        ]
    )[0]
    assert attachments(structure) == [
        {"name": "Report.pdf", "type": "application/pdf", "size": 600}
    ]


def test_a_messages_text_is_its_plain_part_else_made_from_its_html():
    assert (
        text_of_html("<style>p{}</style><p>Hi &amp; welcome</p><ul><li>One</li><li>Two</li></ul>")
        == "Hi & welcome\n\n• One\n• Two"
    )
    assert text_of_html("<p>AT&amp;amp;T</p>") == "AT&amp;T"  # decoded once
    assert read(message("x", text="Plain words", html="<p>Rich</p>"))["text"].strip() == (
        "Plain words"
    )
    raw = message("x", text="ignored", html="<p>Only <b>this</b></p>")
    raw = raw.replace(b"ignored", b"")
    assert read(raw)["text"] == "Only this"


def test_bodies_kept_are_the_least_lately_read_that_go(tmp_path):
    b = Bodies(tmp_path / "mail", limit=250)
    b.put("a", b"x" * 100)
    b.put("b", b"y" * 100)
    os.utime(tmp_path / "mail" / "a.eml", (1, 1))
    os.utime(tmp_path / "mail" / "b.eml", (2, 2))
    assert b.get("a") == b"x" * 100  # read now, so it's kept
    b.put("c", b"z" * 100)
    assert b.get("b") is None and b.get("a") and b.get("c")


def test_the_mail_nodes(tmp_path):
    server = ImapServer()
    try:
        server.add("INBOX", message("Agenda", text="Item one"))
        with connected(tmp_path, server) as c:
            synced = one(c, "communication.sync_mail", {}, "added", "int")
            assert synced["outputs"]["r"] == 1
            folders = one(c, "communication.list_folders", {"account": "Work"}, "ids", "json")
            assert "INBOX" in folders["outputs"]["r"]
            got = one(c, "communication.find_messages", {"from": "ana"}, "messages", "json")
            (m,) = got["outputs"]["r"]
            assert m["subject"] == "Agenda"
            text = one(c, "communication.get_message", {"message": m["id"]}, "text")
            assert text["outputs"]["r"].strip() == "Item one"
            assert sync(c) == {"added": 0, "changed": 0, "removed": 0}
    finally:
        server.stop()
