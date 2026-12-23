"""Changing mail (docs/communication/mail/changing-and-sending.md#changing-mail): flags and moves
sent at once, ids kept through a move and Previous taking it back, Archive and Delete by the
folders' roles, a change kept Not Synced while the server can't be reached, folders made, renamed
and deleted, and attachments saved. `mail_server.py`'s server stands in for the account's."""

from __future__ import annotations

import pytest
from helpers import state
from mail_server import ImapServer, message
from test_mail_sync import connected, found, imap_server, nothing_found, sync

__all__ = ["imap_server", "nothing_found"]


def update(c, **body) -> dict:
    res = c.post("/api/mail/update", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def by_subject(c, **params) -> dict[str, dict]:
    return {m["subject"]: m for m in found(c, **params)}


def boxes(imap: ImapServer) -> None:
    imap.make("Archive", "\\Archive")
    imap.make("Trash", "\\Trash")


def test_flags_and_moves_go_at_once_and_previous_puts_them_back(tmp_path, imap):
    boxes(imap)
    imap.add("INBOX", message("One"))
    imap.add("INBOX", message("Two"), ("\\Seen",))
    with connected(tmp_path, imap) as c:
        sync(c)
        got = by_subject(c)
        one, two = got["One"]["id"], got["Two"]["id"]
        done = update(c, messages=[one], read=True, flagged=True)
        assert done["changed"] == 1 and done["messages"][0]["read"]
        assert imap.flags("INBOX")["One"] == {"\\Seen", "\\Flagged"}
        # Already read: nothing to change.
        assert update(c, messages=[two], read=True)["changed"] == 0
        moved = update(c, messages=[one, two], folder="archive")
        assert imap.subjects("Archive") == ["One", "Two"] and imap.subjects("INBOX") == []
        after = by_subject(c)
        assert {m["folder"] for m in after.values()} == {"Archive"}
        assert {after["One"]["id"], after["Two"]["id"]} == {one, two}
        assert all(m["synced"] for m in after.values())
        # The server said where they went: nothing new to index.
        assert sync(c) == {"added": 0, "changed": 0, "removed": 0}
        update(c, previous=moved["previous"])
        update(c, previous=done["previous"])
        back = by_subject(c, folder="inbox")
        assert set(back) == {"One", "Two"}
        assert not back["One"]["read"] and not back["One"]["flagged"] and back["Two"]["read"]
        assert imap.flags("INBOX") == {"One": set(), "Two": {"\\Seen"}}


def test_without_move_or_uidplus_messages_are_copied_and_found_again(tmp_path):
    imap = ImapServer(move=False, uidplus=False)
    try:
        boxes(imap)
        imap.add("INBOX", message("Kept"))
        with connected(tmp_path, imap) as c:
            sync(c)
            ref = found(c)[0]["id"]
            update(c, messages=[ref], folder="Archive")
            assert imap.subjects("Archive") == ["Kept"] and imap.subjects("INBOX") == []
            assert any("UID COPY" in x for x in imap.said)
            assert any(x.endswith(" EXPUNGE") for x in imap.said)
            # Its new UID isn't known until the folder syncs, which finds it by Message-ID.
            assert sync(c) == {"added": 0, "changed": 0, "removed": 0}
            (m,) = found(c)
            assert m["id"] == ref and m["folder"] == "Archive"
            ops = state(c).ops
            assert c.portal.call(ops.mail.get, ref)["uid"] > 0
    finally:
        imap.stop()


def test_delete_moves_to_the_trash_then_deletes_for_good(tmp_path, imap):
    boxes(imap)
    imap.add("INBOX", message("Spam"))
    with connected(tmp_path, imap) as c:
        sync(c)
        ref = found(c)[0]["id"]
        res = c.post("/api/mail/delete", json={"messages": [ref]}).json()
        assert (res["moved"], res["deleted"]) == (1, 0)
        assert res["previous"][0]["folder"] == "INBOX"
        assert found(c)[0]["folder"] == "Trash" and imap.subjects("Trash") == ["Spam"]
        res = c.post("/api/mail/delete", json={"messages": [ref]}).json()
        assert (res["moved"], res["deleted"]) == (0, 1)
        assert imap.subjects("Trash") == [] and found(c) == []
        assert c.post("/api/mail/delete", json={"messages": [ref]}).status_code == 404


def test_archive_is_gmails_all_mail_without_an_archive_folder(tmp_path, imap):
    imap.add("INBOX", message("Receipt"))
    with connected(tmp_path, imap) as c:
        sync(c)
        update(c, messages=[found(c)[0]["id"]], folder="archive")
        assert imap.subjects("[Gmail]/All Mail") == ["Receipt"]
        assert found(c)[0]["folder"] == "[Gmail]/All Mail"


def test_a_change_waits_not_synced_while_the_server_cant_be_reached(tmp_path, imap):
    boxes(imap)
    imap.add("INBOX", message("Later"))
    with connected(tmp_path, imap) as c:
        sync(c)
        ref = found(c)[0]["id"]
        c.patch("/api/accounts/work", json={"imap": "imap://127.0.0.1:1"})
        update(c, messages=[ref], flagged=True)
        update(c, messages=[ref], folder="Archive")
        (m,) = found(c)
        assert m["folder"] == "Archive" and m["flagged"] and not m["synced"]
        ops = state(c).ops
        (p,) = ops.mail_states.get("work").pending
        assert (p.folder, p.to, p.flagged) == ("INBOX", "Archive", True)
        assert imap.subjects("INBOX") == ["Later"]
        c.patch("/api/accounts/work", json={"imap": imap.url})
        sync(c)
        assert imap.subjects("Archive") == ["Later"] and imap.flags("Archive")["Later"] == {
            "\\Flagged"
        }
        (m,) = found(c)
        assert m["id"] == ref and m["synced"] and not ops.mail_states.get("work").pending


def test_offline_changes_the_server_refuses_are_put_back(tmp_path, imap):
    boxes(imap)
    imap.add("Trash", message("Moved"))
    imap.add("Trash", message("Deleted"))
    with connected(tmp_path, imap) as c:
        sync(c)
        refs = {m["subject"]: m["id"] for m in found(c, folder="Trash")}
        c.patch("/api/accounts/work", json={"imap": "imap://127.0.0.1:1"})
        update(c, messages=[refs["Moved"]], flagged=True, folder="Archive")
        c.post("/api/mail/delete", json={"messages": [refs["Deleted"]]})
        assert set(by_subject(c)) == {"Moved"}
        # Archive goes on another device before the sync: the move is refused, after the flag
        # went and before the delete did.
        imap._call(lambda: imap.boxes.pop("Archive"))
        c.patch("/api/accounts/work", json={"imap": imap.url})
        sync(c)
        assert not state(c).ops.mail_states.get("work").pending
        assert imap.subjects("Trash") == ["Moved", "Deleted"]
        ms = by_subject(c)
        assert set(ms) == {"Moved", "Deleted"}
        assert ms["Moved"]["id"] == refs["Moved"] and ms["Moved"]["folder"] == "Trash"
        assert ms["Moved"]["flagged"] and ms["Moved"]["synced"]


def test_folders_are_made_renamed_with_their_messages_and_deleted(tmp_path, imap):
    with connected(tmp_path, imap) as c:
        sync(c)
        made = c.post("/api/mail-folders", json={"account": "work", "name": "Projects"})
        assert made.status_code == 200, made.text
        inner = c.post(
            "/api/mail-folders", json={"account": "work", "name": "Café", "parent": "Projects"}
        ).json()
        assert inner["id"] == "Projects/Caf&AOk-" and inner["path"] == "Projects/Café"
        imap.add("Projects/Caf&AOk-", message("Menu"))
        sync(c)
        res = c.post(
            "/api/mail-folders/rename",
            json={"account": "work", "folder": "Projects", "name": "Work"},
        )
        assert res.status_code == 200, res.text
        assert res.json()["id"] == "Work"
        (m,) = found(c)
        assert m["folder"] == "Work/Caf&AOk-"
        # Its sync state came with it: nothing indexed again.
        assert sync(c) == {"added": 0, "changed": 0, "removed": 0}
        assert found(c)[0]["id"] == m["id"]
        res = c.post("/api/mail-folders/delete", json={"account": "work", "folder": "Work/Café"})
        assert res.json() == {"deleted": "Work/Café", "messages": 1}
        assert found(c) == [] and "Work/Caf&AOk-" not in imap.boxes
        refused = c.post("/api/mail-folders/delete", json={"account": "work", "folder": "inbox"})
        assert refused.status_code == 400
        clash = c.post("/api/mail-folders", json={"account": "work", "name": "Sent"})
        assert clash.status_code == 400


def test_attachments_are_saved_to_a_folder(tmp_path, imap):
    raw = message("Files", attachment=("report.pdf", b"%PDF-1.4 report"))
    imap.add("INBOX", raw)
    with connected(tmp_path, imap) as c:
        sync(c)
        ref = found(c)[0]["id"]
        res = c.post(f"/api/mail/{ref}/attachments", json={"folder": "mail"})
        assert res.status_code == 200, res.text
        (path,) = res.json()["paths"]
        files = state(c).ops.paths.files
        assert path == str(files / "mail" / "report.pdf")
        assert (files / "mail" / "report.pdf").read_bytes() == b"%PDF-1.4 report"
        again = c.post(
            f"/api/mail/{ref}/attachments", json={"folder": "mail", "if_exists": "number"}
        )
        assert again.json()["paths"] == [str(files / "mail" / "report.001.pdf")]
        missing = c.post(f"/api/mail/{ref}/attachments", json={"names": ["nope.txt"]})
        assert missing.status_code == 404


def odd_names(names: list[str]) -> bytes:
    """A message with an attachment for each name, each named as RFC 2231 encodes one, so any
    character gets through: a NUL, a bidi override."""
    from urllib.parse import quote

    parts = "".join(
        f"--b\r\nContent-Type: application/octet-stream\r\n"
        f"Content-Disposition: attachment; filename*=utf-8''{quote(name, safe='')}\r\n"
        f"Content-Transfer-Encoding: 7bit\r\n\r\nfile {i}\r\n"
        for i, name in enumerate(names)
    )
    return (
        "From: ana@example.com\r\nTo: me@example.com\r\nSubject: Odd\r\n"
        "Date: Mon, 09 Nov 2026 09:00:00 -0500\r\nMessage-ID: <odd@example.com>\r\n"
        'MIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary="b"\r\n\r\n'
        f"--b\r\nContent-Type: text/plain\r\n\r\nHello\r\n{parts}--b--\r\n"
    ).encode()


def test_attachments_with_odd_names_are_all_saved_safely(tmp_path, imap):
    # QA-97: a NUL stopped the rest, a long name skipped them, a second dup.txt replaced the
    # first, and a bidi override was written as it came.
    long = "a" * 300 + ".txt"
    names = ["nul\x00.txt", long, "dup.txt", "dup.txt", "invoice\u202egpj.exe", "../up.txt"]
    names.append("ok.txt")
    imap.add("INBOX", odd_names(names))
    with connected(tmp_path, imap) as c:
        sync(c)
        ref = found(c)[0]["id"]
        res = c.post(f"/api/mail/{ref}/attachments", json={"folder": "mail"})
        assert res.status_code == 200, res.text
        folder = state(c).ops.paths.files / "mail"
        saved = [p.removeprefix(str(folder) + "/") for p in res.json()["paths"]]
        assert saved[0] == "nul.txt" and saved[2:] == [
            "dup.txt",
            "dup.001.txt",
            "invoicegpj.exe",
            "up.txt",
            "ok.txt",
        ]
        assert saved[1].endswith(".txt") and len(saved[1].encode()) <= 200
        assert (folder / "dup.txt").read_bytes() == b"file 2"
        assert (folder / "dup.001.txt").read_bytes() == b"file 3"
        assert sorted(p.name for p in folder.iterdir()) == sorted(saved)
        # One that can't be written doesn't stop the rest; what failed is said after.
        (folder / "ok.txt").unlink()
        res = c.post(f"/api/mail/{ref}/attachments", json={"folder": "mail", "if_exists": "error"})
        assert res.status_code == 400 and "Saved 1 of 7 attachments" in res.text
        assert (folder / "ok.txt").read_bytes() == b"file 6"


@pytest.mark.parametrize("bad", [{"messages": []}, {"messages": ["x"], "read": True}])
def test_bad_changes_are_refused(tmp_path, imap, bad):
    with connected(tmp_path, imap) as c:
        sync(c)
        assert c.post("/api/mail/update", json=bad).status_code in (400, 404)


def test_a_big_move_is_read_whole(tmp_path, imap):
    """A MOVE's answer of 1,500 short lines arrives in one read; aioimaplib takes each line a
    call deeper, so it's handed over in slices (`session._sliced`)."""
    boxes(imap)
    for i in range(1500):
        imap.add("INBOX", message(f"N{i}"))
    with connected(tmp_path, imap) as c:
        sync(c)
        ids = [m["id"] for m in found(c, limit=0)]
        assert update(c, messages=ids, folder="archive")["changed"] == 1500
        assert len(imap.subjects("Archive")) == 1500
        # Sent, not left waiting because the connection seemed to stop answering.
        assert all(m["synced"] for m in found(c, limit=0))
