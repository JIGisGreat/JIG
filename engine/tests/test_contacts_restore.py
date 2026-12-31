"""Undoing a local address book's deletion (docs/communication/contacts.md#operations-and-nodes):
every contact back, whatever the limits an import has, after a restart too."""

from __future__ import annotations

from helpers import state
from test_agents import client
from test_contacts import book, contact

from jig.contacts import vcard


def test_an_undone_deletion_brings_every_contact_back_past_the_imports_limits(
    tmp_path, monkeypatch
):
    """A local book's contacts are kept when it's deleted, so making it again with its id puts
    them back whole, with their history, whatever the limits an import has."""
    with client(tmp_path) as c:
        people = book(c)
        url = f"/api/address-books/{people['id']}/import"
        text = "".join(
            f"BEGIN:VCARD\r\nVERSION:4.0\r\nUID:{u}\r\nFN:{u.upper()}\r\nEND:VCARD\r\n"
            for u in ("a", "b", "c")
        )
        assert c.post(url, json={"text": text}).json()["added"] == 3
        before = c.get("/api/contacts").json()["contacts"]
        monkeypatch.setattr(vcard, "MOST_CARDS", 1)
        monkeypatch.setattr(vcard, "MOST_CARD", 10)
        other = book(c, name="Other")
        assert c.delete(f"/api/address-books/{people['id']}").status_code == 200
        assert c.get("/api/contacts").json()["contacts"] == []
        # An import still has its limits, and an id of its own.
        assert (
            c.post(f"/api/address-books/{other['id']}/import", json={"text": text}).status_code
            == 400
        )
        made = c.post(
            "/api/address-books", json={"id": people["id"], "name": people["name"]}
        ).json()
        assert made["contacts"] == 3
        after = c.get("/api/contacts").json()["contacts"]
        assert [(x["id"], x["name"], x["history"]) for x in after] == [
            (x["id"], x["name"], x["history"]) for x in before
        ]
        # Once back, they aren't kept: a second book made with a freed id gets nothing.
        c.delete(f"/api/address-books/{other['id']}")
        again = c.post("/api/address-books", json={"id": other["id"], "name": "Other"}).json()
        assert again["contacts"] == 0


def test_a_deletion_is_undone_after_a_restart_with_its_counts(tmp_path):
    """A book's contacts come back after the engine starts again, and it's counted, groups too,
    as they go and come back (counted once for the whole book, not as each one changes)."""

    def counts(c) -> dict:
        return {
            b["name"]: (b["contacts"], {g["name"]: g["contacts"] for g in b["groups"]})
            for b in c.get("/api/address-books").json()["address_books"]
        }

    with client(tmp_path) as c:
        people, work = book(c), book(c, name="Work")
        for i, groups in enumerate((["Family", "Club"], ["Family"], [])):
            contact(c, name=f"P{i}", address_book=people["id"], groups=groups)
        contact(c, name="W", address_book=work["id"], groups=["Family"])
        assert counts(c)["People"] == (3, {"Club": 1, "Family": 2})
        assert c.delete(f"/api/address-books/{people['id']}").json()["contacts"] == 3
        assert counts(c) == {"Work": (1, {"Family": 1})}
        # Counting goes on as before.
        contact(c, name="W2", address_book=work["id"], groups=["Family"])
        assert counts(c) == {"Work": (2, {"Family": 2})}
    with client(tmp_path) as c:
        made = c.post("/api/address-books", json={"id": people["id"], "name": "People"}).json()
        assert made["contacts"] == 3
        assert counts(c)["People"] == (3, {"Club": 1, "Family": 2})
        assert counts(c)["Work"] == (2, {"Family": 2})
        assert not list(state(c).ops.paths.deleted_records.glob("*.json"))
