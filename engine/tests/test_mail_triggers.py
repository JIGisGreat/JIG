"""The Mail received trigger (docs/communication/mail/changing-and-sending.md#the-new-mail-trigger):
new mail in a folder, from senders or domains and with a subject, fires an automation once per
message; mail already there, moved in, or fired for doesn't; missed mail is skipped or run for each.
`mail_server.py`'s IMAP server stands in for the account's."""

from __future__ import annotations

import time

from helpers import state
from mail_server import message
from test_mail_sync import connected, found, imap_server, nothing_found, sync

from jig.automations import Trigger, describe
from jig.mail.arrivals import from_matches

__all__ = ["imap_server", "nothing_found"]


def words(t, names=None) -> str:
    """A trigger in words, as its English reads."""
    return str(describe(t, names))


def automation(c, name: str = "Invoices", **trigger) -> dict:
    made = c.post(
        "/api/automations",
        # Enabled said: with nothing to run, it would start disabled.
        json={"name": name, "enabled": True, "triggers": [{"kind": "mail_received", **trigger}]},
    )
    assert made.status_code == 200, made.text
    return made.json()


def firing(c) -> list[tuple[str, dict]]:
    fired: list[tuple[str, dict]] = []
    state(c).ops.automations.fire = lambda a, t, e: fired.append((a.name, e))
    return fired


def test_the_trigger_in_words_and_what_it_matches():
    t = Trigger.model_validate(
        {
            "kind": "mail_received",
            "accounts": ["work"],
            "from": [" @Example.com ", "ana@lima.br", ""],
            "subject": "Invoice",
            "missed": "run_once",
        }
    )
    assert t.dump() == {
        "id": t.id,
        "kind": "mail_received",
        "accounts": ["work"],
        "folder": "inbox",
        "from": ["@example.com", "ana@lima.br"],
        "subject": "Invoice",
        "subject_is": False,
        "missed": "run_each",
    }
    assert words(t, {"work": "Work"}) == (
        "when mail comes to the Inbox of Work from @example.com or ana@lima.br, "
        "with “Invoice” in the subject"
    )
    assert words(
        Trigger(kind="mail_received", folder="Receipts", subject="Hi", subject_is=True)
    ) == ("when mail comes to “Receipts”, subject “Hi”")
    assert Trigger.model_validate({"kind": "schedule", "missed": "run_each"}).missed == "run_once"
    assert from_matches(["@example.com"], "Bo@Example.com")
    assert from_matches(["example.com"], "bo@example.com")
    assert not from_matches(["@example.com"], "bo@mail.example.com")
    assert from_matches(["ana@lima.br"], "ANA@lima.br") and not from_matches(
        ["ana@lima.br"], "x@lima.br"
    )
    assert from_matches([], "anyone@anywhere")


def test_new_mail_fires_once_for_each_message_it_matches(tmp_path, imap):
    imap.add("INBOX", message("Invoice 1, already there", sender="Bills <bills@example.com>"))
    with connected(tmp_path, imap) as c:
        info = automation(c, **{"from": ["@example.com"], "subject": "invoice"})
        assert info["triggers"][0]["text"] == (
            "when mail comes to the Inbox from @example.com, with “invoice” in the subject"
        )
        automation(c, "Elsewhere", accounts=["home"])
        fired = firing(c)
        sync(c)
        assert fired == []  # the first sync finds what was there
        raw = message("Invoice 2", sender="Bills <bills@example.com>", text="Due Friday")
        imap.add("INBOX", raw)
        imap.add("INBOX", message("Invoice 3", sender="Ana <ana@lima.br>"))
        imap.add("INBOX", message("Lunch", sender="Bills <bills@example.com>"))
        imap.add("Sent", message("Invoice 4", sender="Bills <bills@example.com>"))
        sync(c)
        [(name, data)] = fired
        (msg,) = [m for m in found(c, folder="inbox") if m["subject"] == "Invoice 2"]
        assert name == "Invoices" and data["message"] == msg["id"]
        assert data["from"] == "bills@example.com" and data["from_name"] == "Bills"
        assert data["subject"] == "Invoice 2" and data["to"] == "me@example.com"
        assert data["account"] == "work" and data["folder"] == "INBOX"
        assert data["text"].strip() == "Due Friday" and data["date"]
        # Synced again, a copy of it, and one moved in that arrived hours ago: none fire.
        sync(c)
        imap.add("INBOX", raw)
        imap.add(
            "INBOX", message("Invoice 5", sender="bills@example.com"), arrived=time.time() - 7200
        )
        sync(c)
        assert len(fired) == 1
        # Disabled, nothing fires.
        c.patch(f"/api/automations/{info['id']}", json={"enabled": False})
        imap.add("INBOX", message("Invoice 6", sender="bills@example.com"))
        sync(c)
        assert len(fired) == 1


def test_mail_missed_while_the_engine_was_down_is_skipped_or_run_for_each(tmp_path, imap):
    with connected(tmp_path, imap) as c:
        skipping = automation(c, "Skips")
        automation(c, "Runs each", missed="run_each")
        fired = firing(c)
        sync(c)
        now = time.time()
        # Arrived after the triggers were made and before the engine started.
        state(c).ops.mail_triggers.started = now + 3600
        imap.add("INBOX", message("Second"), arrived=now + 20)
        imap.add("INBOX", message("First"), arrived=now + 10)
        sync(c)
        assert [(n, d["subject"]) for n, d in fired] == [
            ("Runs each", "First"),
            ("Runs each", "Second"),
        ]
        assert c.get(f"/api/automations/{skipping['id']}").json()["last"]["status"] == "missed"
        # What each fired for is remembered across a restart.
        kept = state(c).ops.paths.mail_triggers.read_text()
        assert kept.count("work <") == 4
