"""Many contacts at once (docs/communication/contacts.md#operations-and-nodes): deleted, moved
and put back, and a big address book deleted a batch at a time."""

from __future__ import annotations

from helpers import state
from test_agents import client
from test_contacts import book, contact, found

from jig.database import DatabaseError, batches
from jig.operations import contact_files


def cards(n: int) -> str:
    return "".join(
        f"BEGIN:VCARD\r\nVERSION:3.0\r\nUID:p{i}\r\nFN:Person {i}\r\nEND:VCARD\r\n"
        for i in range(n)
    )


def test_contacts_are_deleted_moved_and_put_back_together(tmp_path):
    with client(tmp_path) as c:
        people, other = book(c), book(c, name="Other")
        a = contact(c, address_book=people["id"], name="Ana", groups=["Family"])
        b = contact(c, address_book=people["id"], name="Bo")

        def post(what: str, **body):
            res = c.post(f"/api/contacts/{what}", json=body)
            assert res.status_code == 200, res.text
            return res.json()

        gone = post("delete", contacts=[a["id"], b["id"], "nobody"])["previous"]
        assert [p["id"] for p in gone] == [a["id"], b["id"]] and found(c) == []
        assert post("restore", previous=gone) == {"changed": 2}
        assert found(c, group="Family") == ["Ana"] and found(c) == ["Ana", "Bo"]
        assert post("restore", previous=gone) == {"changed": 0}

        moved = post("move", contacts=[a["id"], b["id"]], address_book=other["id"])["previous"]
        assert found(c, address_books=other["id"]) == ["Ana", "Bo"]
        assert post("move", contacts=[a["id"]], address_book=other["id"]) == {"previous": []}
        assert post("restore", previous=moved) == {"changed": 2}
        assert found(c, address_books=people["id"]) == ["Ana", "Bo"]
        assert found(c, address_books=other["id"]) == []
        # One request takes a page's worth.
        res = c.post("/api/contacts/delete", json={"contacts": ["x"] * 501})
        assert res.status_code == 422


def test_a_big_address_book_is_deleted_in_batches_and_brought_back(tmp_path, monkeypatch):
    monkeypatch.setattr(batches, "DELETED", 40)
    with client(tmp_path) as c:
        people = book(c)
        c.post(f"/api/address-books/{people['id']}/import", json={"text": cards(100)})
        gone = c.delete(f"/api/address-books/{people['id']}")
        assert gone.status_code == 200 and gone.json()["contacts"] == 100
        assert found(c) == []
        made = c.post("/api/address-books", json={"id": people["id"], "name": "People"}).json()
        assert made["contacts"] == 100


def test_a_batch_that_fails_leaves_the_address_book_whole(tmp_path, monkeypatch):
    monkeypatch.setattr(batches, "DELETED", 40)
    with client(tmp_path) as c:
        people = book(c)
        c.post(f"/api/address-books/{people['id']}/import", json={"text": cards(100)})
        store = state(c).ops.contacts
        run, deletes = store._run, []

        async def failing(text, variables=None):
            if text.startswith("DELETE array"):
                deletes.append(text)
                if len(deletes) == 2:
                    raise DatabaseError("the socket closed")
            return await run(text, variables)

        monkeypatch.setattr(store, "_run", failing)
        assert c.delete(f"/api/address-books/{people['id']}").status_code == 400
        monkeypatch.setattr(store, "_run", run)
        books = c.get("/api/address-books").json()["address_books"]
        assert [b["contacts"] for b in books] == [100]


def test_an_import_leaves_what_changed_while_it_was_read(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        people = book(c)
        url = f"/api/address-books/{people['id']}/import"
        c.post(url, json={"text": cards(2)})
        records = contact_files._records

        def meanwhile(*args):
            found = records(*args)
            p0 = c.get("/api/contacts", params={"search": "Person 0"}).json()["contacts"][0]
            c.patch(f"/api/contacts/{p0['id']}", json={"name": "Mine"})
            # The file's third card, made meanwhile by other means.
            third = cards(3).removeprefix(cards(2))
            contact(c, address_book=people["id"], vcf=third)
            return found

        monkeypatch.setattr(contact_files, "_records", meanwhile)
        text = cards(3).replace("FN:Person", "FN:Other")
        res = c.post(url, json={"text": text}).json()
        assert (res["added"], res["changed"]) == (0, 1)
        assert found(c) == ["Mine", "Other 1", "Person 2"]
