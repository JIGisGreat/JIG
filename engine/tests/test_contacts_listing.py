"""Contacts listed by the database (docs/communication/contacts.md#operations-and-nodes): a page
of Find Contacts filtered, ranked and sorted there, the Contacts editor's order and its contacts
by id, Mail's addresses, the counts kept as contacts change, and contacts saved before any of it
given what they're listed by."""

from __future__ import annotations

from helpers import state
from test_agents import client
from test_contacts import book, contact, found

NAMES = [
    "Kofi Mensah",
    "élise Gagnon",
    "Ana Lima",
    "Elise Gagnon",
    "Émile Roy",
    "eve",
    "Eve Adams",
    "Ana",
    "Anatole France",
    "Bo Lima",
    "Zoë Ng",
    "4 Seasons",
]


def ids(c, **q) -> list[str]:
    return [x["id"] for x in c.get("/api/contacts", params=q).json()["contacts"]]


def order(c, **q) -> list[list[str]]:
    res = c.get("/api/contact-order", params=q)
    assert res.status_code == 200, res.text
    return res.json()["order"]


def test_a_page_is_the_databases_in_the_order_of_the_whole(tmp_path):
    with client(tmp_path) as c:
        people = book(c)
        work = book(c, name="Work")
        for i, name in enumerate(NAMES):
            contact(
                c,
                name=name,
                address_book=(work if i % 3 == 0 else people)["id"],
                organization="Acme" if i % 2 else "",
                emails=[f"p{i}@lima.br"] if "Lima" in name else [],
                groups=["Family"] if i % 4 == 0 else [],
            )
        whole = found(c, limit=0)
        # By name, accents and case aside, a name that starts another's first.
        assert whole[:5] == ["4 Seasons", "Ana", "Ana Lima", "Anatole France", "Bo Lima"]
        assert whole[5:] == [
            "Elise Gagnon",
            "élise Gagnon",
            "Émile Roy",
            "eve",
            "Eve Adams",
            "Kofi Mensah",
            "Zoë Ng",
        ]
        # Each page is the whole's, and the editor's order is the whole's too.
        pages = [found(c, limit=5, offset=o) for o in (0, 5, 10)]
        assert sum(pages, []) == whole and found(c, limit=5, offset=12) == []
        everything = ids(c, limit=0)
        listed = order(c)
        assert [x[0] for x in listed] == everything
        ana = next(x for x in listed if x[1] == "Ana Lima")
        assert ana[2:] == ["", people["id"]]
        # A search: closest first, then by name, a page at a time; in the order too.
        closest = ["Ana", "Ana Lima", "Anatole France"]
        assert found(c, search="ana", limit=0) == closest
        assert found(c, search="ANA ", limit=2, offset=1) == closest[1:]
        assert found(c, search="lima", limit=0) == ["Ana Lima", "Bo Lima"]
        assert found(c, search="lima.br", limit=0) == ["Ana Lima", "Bo Lima"]
        assert [x[1] for x in order(c, search="ana")] == closest
        # A word starting with it comes before what only has it inside.
        assert found(c, search="gag", limit=0) == ["Elise Gagnon", "élise Gagnon"]
        assert found(c, search="dams", limit=0) == ["Eve Adams"]
        # A group, and an address book.
        family = [n for i, n in enumerate(NAMES) if i % 4 == 0]
        assert sorted(found(c, group="Family", limit=0)) == sorted(family)
        assert [x[1] for x in order(c, group="Family")] == found(c, group="Family", limit=0)
        mine = [x[1] for x in order(c, address_books=work["id"])]
        assert mine == found(c, address_books=work["id"], limit=0) and len(mine) == 4

        # Contacts by id, in the order asked, those not found left out.
        some = [everything[3], "nobody", everything[0]]
        got = c.get("/api/contacts-by-id", params={"ids": some}).json()["contacts"]
        assert [x["id"] for x in got] == [everything[3], everything[0]]
        assert "vcf" not in got[0] and "photo" not in got[0]
        # Mail's names: each address, lowercase, with its contact.
        addresses = c.get("/api/contact-addresses").json()["addresses"]
        assert sorted(a[0] for a in addresses) == ["p2@lima.br", "p9@lima.br"]
        assert [a[2] for a in addresses] == ["Ana Lima", "Bo Lima"]


def test_counts_follow_contacts_as_they_change(tmp_path):
    with client(tmp_path) as c:
        people = book(c)
        work = book(c, name="Work")
        ana = contact(c, name="Ana", address_book=people["id"], groups=["Family", "Club"])
        contact(c, name="Bo", address_book=people["id"], groups=["Family"])

        def counts() -> dict:
            out = {}
            for b in c.get("/api/address-books").json()["address_books"]:
                out[b["name"]] = (b["contacts"], {g["name"]: g["contacts"] for g in b["groups"]})
            return out

        assert counts()["People"] == (2, {"Club": 1, "Family": 2})
        c.patch(f"/api/contacts/{ana['id']}", json={"address_book": work["id"]})
        assert counts()["People"] == (1, {"Family": 1})
        assert counts()["Work"] == (1, {"Club": 1, "Family": 1})
        c.patch(f"/api/contacts/{ana['id']}", json={"groups": ["Club"]})
        assert counts()["Work"] == (1, {"Club": 1})
        c.post("/api/contact-groups/rename", json={"group": "Club", "name": "Team"})
        assert counts()["Work"] == (1, {"Team": 1})
        c.delete(f"/api/contacts/{ana['id']}")
        assert counts()["Work"] == (0, {})
        c.delete(f"/api/address-books/{people['id']}")
        assert "People" not in counts()


def test_contacts_saved_before_their_order_was_kept_are_given_it(tmp_path):
    """An engine that kept neither what contacts are listed by nor their counts gives them both
    once, as it opens the database again."""
    with client(tmp_path) as c:
        people = book(c)
        for name in ("Émile Roy", "Ana Lima", "eve"):
            contact(c, name=name, address_book=people["id"], groups=["Family"])
        ops = state(c).ops

        async def as_before() -> None:
            await ops.contacts.db.one(
                "root",
                "UPDATE contact UNSET name_key, name_lower, words; REMOVE TABLE contact_count;",
            )

        assert c.portal is not None
        c.portal.call(as_before)
        ops.contacts.forget_tables()
        assert found(c, limit=0) == ["Ana Lima", "Émile Roy", "eve"]
        assert found(c, search="ana lima") == ["Ana Lima"]
        [b] = c.get("/api/address-books").json()["address_books"]
        assert b["contacts"] == 3 and b["groups"] == [{"name": "Family", "contacts": 3}]


def test_birthdays_are_read_for_the_days_asked(tmp_path):
    with client(tmp_path) as c:
        contact(c, name="Leap", birthday="2000-02-29")
        contact(c, name="March", birthday="--03-01")
        contact(c, name="New Year", birthday="1990-01-01")

        def born(start: str, end: str = "") -> list[tuple[str, str]]:
            items = c.get("/api/agenda", params={"start": start, "end": end}).json()["items"]
            return [(i["title"], i["start"]) for i in items if i["kind"] == "birthday"]

        # 29 February on the 28th in a year without one, and on its own day in one with it.
        assert born("2027-02-28") == [("Leap", "2027-02-28")]
        assert born("2028-02-28") == []
        assert born("2028-02-29") == [("Leap", "2028-02-29")]
        # Across a year's end, and a range of more than a year.
        assert born("2026-12-31", "2027-01-01") == [("New Year", "2027-01-01")]
        assert len(born("2026-01-01", "2027-12-31")) == 6


def test_a_book_left_uncounted_is_counted_again_as_the_database_opens(tmp_path):
    """A book whose deletion stopped part way (the engine stopped) has its counts made again
    from its contacts the next time the database is opened, and is counted as before."""
    with client(tmp_path) as c:
        people = book(c)
        contact(c, name="Ana", address_book=people["id"], groups=["Family"])
        store = state(c).ops.contacts
        assert c.portal is not None
        c.portal.call(
            store._run, "UPSERT type::record('contact_uncounted', $b)", {"b": people["id"]}
        )
        contact(c, name="Bo", address_book=people["id"], groups=["Family"])
        store.forget_tables()
        contact(c, name="Cy", address_book=people["id"])
        got = c.get("/api/address-books").json()["address_books"][0]
        assert (got["contacts"], got["groups"][0]["contacts"]) == (3, 2)
