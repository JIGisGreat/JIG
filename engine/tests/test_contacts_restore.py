"""Undoing a local address book's deletion (docs/communication/contacts.md#operations-and-nodes):
every contact back, whatever the limits an import has, after a restart too."""

from __future__ import annotations

from helpers import state
from test_agents import client
from test_contacts import book, contact

from jig.contacts import vcard
from jig.contacts.listing import uncounted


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


def test_an_undone_deletion_fails_once_its_copy_is_gone_leaving_no_address_book(tmp_path):
    """Told how many contacts the deletion kept, a book isn't made again without them."""
    with client(tmp_path) as c:
        people = book(c)
        contact(c, name="P", address_book=people["id"])
        assert c.delete(f"/api/address-books/{people['id']}").json()["contacts"] == 1
        assert c.portal is not None
        c.portal.call(state(c).ops.sweep_deleted_kept, 0)
        doc = {"id": people["id"], "name": people["name"], "kept": 1}
        refused = c.post("/api/address-books", json=doc)
        assert refused.status_code == 400 and "couldn't be brought back" in refused.text
        left = c.get("/api/address-books").json()["address_books"]
        assert people["id"] not in [b["id"] for b in left]


def test_a_contact_moved_into_a_book_thats_not_being_counted_leaves_the_others_count(tmp_path):
    """While a whole book is deleted or put back it isn't counted as it changes, but a contact
    moved into it from another still lowers that one's count, and one moved out raises it."""

    def counts(c) -> dict:
        books = c.get("/api/address-books").json()["address_books"]
        return {b["name"]: b["contacts"] for b in books}

    with client(tmp_path) as c:
        people, work = book(c), book(c, name="Work")
        one = contact(c, name="P", address_book=people["id"])
        ops = state(c).ops
        run = ops.contacts._run

        async def move(target: str) -> None:
            async with uncounted(run, [work["id"]]):
                await run(
                    "UPDATE contact SET book = $book WHERE ref = $ref",
                    {"book": target, "ref": one["id"]},
                )
                # Counted before the uncounted book is counted again.
                query = "SELECT VALUE n FROM type::record('contact_count', [$b, ''])"
                seen.append(await run(query, {"b": other}))

        assert c.portal is not None
        seen: list = []
        other = people["id"]
        c.portal.call(move, work["id"])
        assert seen[-1] == [0] and counts(c) == {"People": 0, "Work": 1}
        c.portal.call(move, people["id"])
        assert seen[-1] == [1] and counts(c) == {"People": 1, "Work": 0}
