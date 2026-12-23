"""Outlook's contacts through Microsoft Graph (docs/communication/accounts.md#microsoft-graph): the
default contacts and each folder found as address books; contacts read as vCard by delta, with
their photos; a change sent as a PATCH of what changed, with the etag it was read at; a conflict
keeping Outlook's copy; what Outlook has no place for kept in JIG and said once; and at scale.
`GraphServer` stands in for Microsoft."""

from __future__ import annotations

import asyncio
import base64
import json
import time

import pytest
from graph_server import GraphServer
from helpers import state
from test_caldav import passes
from test_carddav import books, people, sync
from test_graph import graph_server, signed_in  # noqa: F401
from test_operations import client

from jig.accounts import graph_cards
from jig.operations.caldav import CalDavOps

DOT = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
ANA = {
    "displayName": "Ana Lima",
    "givenName": "Ana",
    "surname": "Lima",
    "emailAddresses": [{"name": "Ana", "address": "ana@x.ca"}, {"address": "al@y.ca"}],
    "mobilePhone": "555-0100",
    "businessPhones": ["555-0200"],
    "homeAddress": {"street": "1 Main St", "city": "Ottawa", "state": "ON", "postalCode": "K1A"},
    "businessAddress": {},
    "companyName": "Lima Co",
    "jobTitle": "Owner",
    "birthday": "1990-05-12T11:59:00Z",
    "personalNotes": "Met at the fair",
    "businessHomePage": "https://lima.example",
    "categories": ["Friends"],
    "middleName": "Kept",
}


@pytest.fixture(name="outlook")
def outlook_server(server: GraphServer, monkeypatch) -> GraphServer:
    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(CalDavOps, "sync_account_calendars", held)
    return server


def found(c) -> dict[str, dict]:
    signed_in(c, ["contacts"])
    passes(c)
    return books(c)


def sent(server: GraphServer, method: str) -> list:
    return [
        r
        for r in server.seen
        if r.method == method
        and r.url.host == "graph.microsoft.com"
        and r.url.path != "/v1.0/$batch"
    ]


def test_contacts_as_outlook_keeps_them_and_back():
    f = graph_cards.to_fields(ANA)
    assert f["emails"] == [
        {"value": "ana@x.ca", "label": "other"},
        {"value": "al@y.ca", "label": "other"},
    ]
    assert [p["label"] for p in f["phones"]] == ["mobile", "work"]
    assert f["addresses"] == [
        {
            "street": "1 Main St",
            "city": "Ottawa",
            "region": "ON",
            "postcode": "K1A",
            "country": "",
            "label": "home",
        }
    ]
    assert f["birthday"] == "1990-05-12" and f["groups"] == ["Friends"]
    # A birthday kept as local midnight east or west of UTC is the same day; 1604 is no year.
    for at, day in [
        ("1990-05-11T14:00:00Z", "1990-05-12"),
        ("1990-05-12T05:00:00Z", "1990-05-12"),
        ("1604-05-12T11:59:00Z", "--05-12"),
    ]:
        assert graph_cards.to_fields({"birthday": at})["birthday"] == day
    out = graph_cards.from_fields(f)
    assert out.fields["birthday"] == "1990-05-12T11:59:00Z" and not out.dropped
    assert graph_cards.from_fields(graph_cards.to_fields(ANA)).fields == out.fields
    # Read back from its vCard, the same.
    assert graph_cards.from_vcard(graph_cards.to_vcard({**ANA, "id": "a"})).fields == out.fields
    more = {
        **f,
        "emails": [{"value": f"{n}@x.ca", "label": "work"} for n in "abcd"],
        "phones": [{"value": "555-0300", "label": "fax"}],
        "anniversary": "2010-06-01",
        "websites": ["https://a.example", "https://b.example"],
        "photo": "https://a.example/me.png",
    }
    dropped = graph_cards.from_fields(more).dropped
    assert dropped == [
        "1 email address(es) past the third",
        "a phone number labelled “fax”",
        "1 website(s) past the first",
        "the anniversary",
        "a photo at a web address",
    ]


def test_outlooks_contacts_come_in_by_delta_with_their_photos(tmp_path, outlook):
    outlook.add_contact(ANA, id="ana")
    outlook.photos["ana"] = (DOT, "image/png")
    outlook.add_contact({"displayName": "Bo"}, "f1", "bo")
    with client(tmp_path) as c:
        got = found(c)
        assert sorted(got) == ["Contacts", "Friends"]
        main = got["Contacts"]
        assert main["kind"] == "account" and main["contacts"] == 1
        assert got["Friends"]["contacts"] == 1 and not main["read_only"]
        [ana] = people(c, main["id"]).values()
        assert ana["name"] == "Ana Lima" and ana["organization"] == "Lima Co"
        assert ana["birthday"] == "1990-05-12" and ana["notes"] == "Met at the fair"
        full = c.get(f"/api/contacts/{ana['id']}").json()
        assert full["photo"] == f"data:image/png;base64,{base64.b64encode(DOT).decode()}"

        # Changed, added and removed in Outlook: the delta since its link brings them.
        outlook.seen.clear()
        outlook.change_contact("ana", {"jobTitle": "Boss"})
        outlook.add_contact({"displayName": "Cy", "givenName": "Cy"}, id="cy")
        got = sync(c, main["id"])
        assert (got["added"], got["changed"], got["removed"]) == (1, 1, 0)
        deltas = [r for r in outlook.seen if r.url.path.endswith("/delta")]
        assert deltas and all("$deltatoken" in str(r.url) for r in deltas)
        assert people(c, main["id"])["Ana Lima"]["title"] == "Boss"
        outlook.remove_contact("cy")
        assert sync(c, main["id"])["removed"] == 1
        # A delta link Graph has forgotten: everything again, nothing changed.
        outlook.forget_delta = True
        assert sync(c, main["id"])["changed"] == 0
        assert list(people(c, main["id"])) == ["Ana Lima"]


def test_a_change_in_jig_is_a_patch_of_what_changed(tmp_path, outlook):
    outlook.add_contact(ANA, id="ana")
    with client(tmp_path) as c:
        main = found(c)["Contacts"]
        [ana] = people(c, main["id"]).values()
        read_at = outlook.contacts[""]["ana"]["@odata.etag"]
        c.patch(f"/api/contacts/{ana['id']}", json={"title": "Chair"})
        assert sync(c, main["id"])["sent"] == 1
        [patch] = sent(outlook, "PATCH")
        assert json.loads(patch.content) == {"jobTitle": "Chair", "displayName": "Ana Lima"}
        assert patch.headers["if-match"] == read_at
        # What Outlook has that JIG doesn't use stays.
        assert outlook.contacts[""]["ana"]["middleName"] == "Kept"
        assert sync(c, main["id"])["changed"] == 0
        assert not [x for x in people(c, main["id"]).values() if x["not_synced"]]

        # Made in JIG, with a photo: posted, then the photo put.
        photo = f"data:image/png;base64,{base64.b64encode(DOT).decode()}"
        made = c.post(
            "/api/contacts",
            json={
                "name": "Dee",
                "emails": ["dee@x.ca"],
                "address_book": main["id"],
                "photo": photo,
            },
        ).json()
        sync(c, main["id"])
        [post] = sent(outlook, "POST")
        assert post.url.path == "/v1.0/me/contacts"
        body = json.loads(post.content)
        assert body["displayName"] == "Dee" and body["emailAddresses"][0]["address"] == "dee@x.ca"
        [(id, _)] = [(k, v) for k, v in outlook.contacts[""].items() if k != "ana"]
        assert outlook.photos[id] == (DOT, "image/png")
        assert sync(c, main["id"])["changed"] == 0

        # Deleted in JIG, with the etag it was read at.
        c.delete(f"/api/contacts/{made['id']}")
        assert sync(c, main["id"])["sent"] == 1
        [gone] = sent(outlook, "DELETE")
        assert gone.url.path == f"/v1.0/me/contacts/{id}" and gone.headers["if-match"]
        assert list(outlook.contacts[""]) == ["ana"]


def test_both_changed_keeps_outlooks_and_what_has_no_place_is_said_once(tmp_path, outlook):
    outlook.add_contact(ANA, id="ana")
    with client(tmp_path) as c:
        main = found(c)["Contacts"]
        [ana] = people(c, main["id"]).values()
        c.patch(f"/api/contacts/{ana['id']}", json={"title": "Mine"})
        outlook.change_contact("ana", {"jobTitle": "Theirs"})
        assert sync(c, main["id"])["conflicts"] == 1
        assert not sent(outlook, "PATCH")
        [ana] = people(c, main["id"]).values()
        assert ana["title"] == "Theirs" and not ana["not_synced"]

        # An anniversary has no place in Outlook: it stays in JIG, said once in Info.
        for notes in ("One", "Two"):
            c.patch(
                f"/api/contacts/{ana['id']}", json={"notes": notes, "anniversary": "2010-06-01"}
            )
        said = [x for x in state(c).log.entries if "Outlook has no place" in x["message"]]
        assert len(said) == 1 and "the anniversary" in said[0]["message"]
        sync(c, main["id"])
        assert outlook.contacts[""]["ana"]["personalNotes"] == "Two"
        assert people(c, main["id"])["Ana Lima"]["anniversary"] == "2010-06-01"


def test_many_contacts_come_by_delta_in_pages(tmp_path, outlook):
    outlook.page = 500
    for i in range(2000):
        outlook.add_contact({**ANA, "displayName": f"Person {i}", "givenName": f"P{i}"}, id=f"p{i}")
    with client(tmp_path) as c:
        signed_in(c, ["contacts"])
        took = time.perf_counter()
        passes(c)
        took = time.perf_counter() - took
        main = books(c)["Contacts"]
        assert main["contacts"] == 2000
        # The delta's contacts are kept, so only the photos are asked for in batches.
        batches = [r for r in outlook.seen if r.url.path == "/v1.0/$batch"]
        assert len(batches) == 100
        outlook.seen.clear()
        again = time.perf_counter()
        assert sync(c, main["id"])["changed"] == 0
        again = time.perf_counter() - again
        assert not [r for r in outlook.seen if r.url.path == "/v1.0/$batch"]
        print(f"2,000 contacts: first sync {took:.2f}s, again {again:.2f}s")
        assert took < 30 and again < 5
