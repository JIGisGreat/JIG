"""Accounts' address books over CardDAV (docs/communication/contacts.md#address-books): found on
the server, synced both ways with sync tokens and ETags, changes sent in the server's vCard
version, conflicts keeping the server's copy, and address books left out or gone with their
account. `test_caldav`'s server stands in, with address books besides."""

from __future__ import annotations

import asyncio
import re
from xml.sax.saxutils import escape

import httpx2 as httpx
import pytest
from helpers import state
from test_caldav import CalDav, connected, passes, setup

from jig.accounts import caldav, http
from jig.accounts.dav import Auth
from jig.contacts import vcard
from jig.operations.caldav import CalDavOps


def card(uid: str, name: str, version: str = "3.0", *lines: str) -> str:
    body = "".join(f"{x}\r\n" for x in lines)
    return (
        f"BEGIN:VCARD\r\nVERSION:{version}\r\nUID:{uid}\r\nFN:{name}\r\nN:;{name};;;\r\n{body}"
        "X-OTHER-APP:kept\r\nEND:VCARD\r\n"
    )


def book(href: str, name: str, writable: bool) -> str:
    privilege = "<d:privilege><d:write/></d:privilege>" if writable else ""
    return (
        f"<d:response><d:href>{href}</d:href><d:propstat><d:prop><d:resourcetype><d:collection/>"
        f"<card:addressbook/></d:resourcetype><d:displayname>{name}</d:displayname>"
        f"<d:current-user-privilege-set><d:privilege><d:read/></d:privilege>{privilege}"
        "</d:current-user-privilege-set></d:prop></d:propstat></d:response>"
    )


def cards_answer(inner: str) -> httpx.Response:
    body = (
        '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" '
        f'xmlns:card="urn:ietf:params:xml:ns:carddav">{inner}</d:multistatus>'
    )
    return httpx.Response(207, content=body.encode())


class Cards(CalDav):
    """`test_caldav`'s server with an address book home, `/card/`: one to change and one only
    read."""

    def __init__(self) -> None:
        super().__init__()
        self.cals |= {"/card/main/": {}, "/card/shared/": {}}

    def propfind(self, path: str, body: str) -> httpx.Response:
        if "addressbook-home-set" in body:
            return cards_answer(
                "<d:response><d:href>/p/me/</d:href><d:propstat><d:prop><card:addressbook-home-set>"
                "<d:href>/card/</d:href></card:addressbook-home-set></d:prop></d:propstat>"
                "</d:response>"
            )
        if path == "/card/":
            return cards_answer(
                book("/card/main/", "Main", True) + book("/card/shared/", "Shared", False)
            )
        return super().propfind(path, body)

    def report(self, path: str, body: str) -> httpx.Response:
        if "addressbook-multiget" not in body:
            return super().report(path, body)
        hrefs = re.findall(r"<(?:\w+:)?href>(.*?)</", body)
        return cards_answer(
            "".join(
                f"<d:response><d:href>{h}</d:href><d:propstat><d:prop><d:getetag>"
                f"{self.cals[path][h][0]}</d:getetag><card:address-data>"
                f"{escape(self.cals[path][h][1])}</card:address-data></d:prop></d:propstat>"
                "</d:response>"
                for h in hrefs
                if h in self.cals[path]
            )
        )

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.method in ("PUT", "DELETE") and r.url.path.startswith("/card/shared/"):
            self.seen.append(r)
            return httpx.Response(403)
        return super().__call__(r)


@pytest.fixture(name="server")
def cards_server(monkeypatch):
    found = Cards()
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(found))

    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(CalDavOps, "sync_account_calendars", held)
    return found


def books(c) -> dict[str, dict]:
    return {b["name"]: b for b in c.get("/api/address-books").json()["address_books"]}


def people(c, book_id: str) -> dict[str, dict]:
    got = c.get("/api/contacts", params={"address_books": book_id}).json()["contacts"]
    return {x["name"]: x for x in got}


def sync(c, book_id: str) -> dict:
    res = c.post(f"/api/address-books/{book_id}/sync")
    assert res.status_code == 200, res.text
    return res.json()


def sent(server: CalDav, method: str) -> list[httpx.Request]:
    return [r for r in server.seen if r.method == method and r.url.path.startswith("/card/")]


def test_an_accounts_address_books_are_found_and_synced_both_ways(tmp_path, server):
    server.put("/card/main/ana.vcf", card("ana", "Ana", "3.0", "EMAIL;TYPE=WORK:ana@x.ca"))
    server.put("/card/shared/team.vcf", card("team", "Team Lead"))
    with connected(tmp_path) as c:
        setup(c)
        found = books(c)
        assert sorted(found) == ["Main", "Shared"]
        main, shared = found["Main"], found["Shared"]
        assert main["kind"] == "account" and main["account_name"] == "Work"
        assert main["refresh"] == 15 and main["contacts"] == 1
        assert shared["read_only"] is True
        ana = people(c, main["id"])["Ana"]
        assert ana["id"] == "ana" and ana["emails"] == [{"value": "ana@x.ca", "label": "work"}]

        # Changed, added and removed on the server: what changed since the token comes in.
        server.put("/card/main/ana.vcf", card("ana", "Ana Lima"))
        server.put("/card/main/bo.vcf", card("bo", "Bo"))
        got = sync(c, main["id"])
        assert (got["added"], got["changed"], got["removed"]) == (1, 1, 0)
        assert people(c, main["id"])["Ana Lima"]["history"][0]["text"] == "Changed on the server"
        server.put("/card/main/bo.vcf", None)
        assert sync(c, main["id"])["removed"] == 1

        # Made in JIG: sent as vCard to <uid>.vcf, new; then changed with its ETag, what JIG
        # doesn't use kept; then deleted with it.
        server.seen.clear()
        res = c.post("/api/contacts", json={"name": "Cy", "address_book": main["id"]})
        cy = res.json()
        assert cy["not_synced"] is True
        passes(c)
        [put] = sent(server, "PUT")
        assert put.url.path == f"/card/main/{cy['id']}.vcf"
        assert put.headers["if-none-match"] == "*"
        assert put.headers["content-type"].startswith("text/vcard")
        assert people(c, main["id"])["Cy"]["not_synced"] is False
        server.seen.clear()
        c.patch("/api/contacts/ana", json={"phones": ["555-0100"]})
        passes(c)
        [put] = sent(server, "PUT")
        assert put.headers["if-match"] and b"X-OTHER-APP:kept" in put.content
        assert b"TEL:555-0100" in put.content
        server.seen.clear()
        c.delete(f"/api/contacts/{cy['id']}")
        passes(c)
        [gone] = sent(server, "DELETE")
        assert gone.headers["if-match"] and f"/card/main/{cy['id']}.vcf" not in str(
            server.cals["/card/main/"]
        )

        # One the server lets only be read can't be changed.
        res = c.post("/api/contacts", json={"name": "No", "address_book": shared["id"]})
        assert res.status_code == 400 and "only be read" in res.text


def test_a_conflict_keeps_the_servers_copy(tmp_path, server):
    server.put("/card/main/ana.vcf", card("ana", "Ana"))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        # Changed on the server and in JIG before JIG's change goes.
        server.put("/card/main/ana.vcf", card("ana", "Ana (server)"))
        c.patch("/api/contacts/ana", json={"title": "Chef"})
        got = sync(c, main["id"])
        assert got["conflicts"] == 1 and got["sent"] == 0
        ana = c.get("/api/contacts/ana").json()
        assert ana["name"] == "Ana (server)" and ana["title"] == "" and not ana["not_synced"]
        texts = [h["text"] for h in ana["history"]]
        assert (
            "Not sent (Changed the job title): it changed on the server too, whose copy was kept"
            in texts
        )
        # The change not sent is in it as its message, translated in its place.
        said = next(h["said"] for h in ana["history"] if h["text"].startswith("Not sent"))
        assert said["values"]["change"]["id"] == "Changed {fields}"


def test_new_contacts_take_the_servers_version_and_books_are_left_out(tmp_path, server):
    server.put("/card/main/bo.vcf", card("bo", "Bo", "4.0"))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        made = c.post(
            "/api/contacts", json={"name": "Di", "address_book": main["id"], "birthday": "--05-06"}
        )
        passes(c)
        text = server.cals["/card/main/"][f"/card/main/{made.json()['id']}.vcf"][1]
        assert "VERSION:4.0" in text and "BDAY:--0506" in text

        # Deleted in JIG: left out of it, kept on the server, not found again.
        assert c.delete(f"/api/address-books/{main['id']}").json()["contacts"] == 2
        account = c.get("/api/accounts").json()["accounts"][0]
        assert {"url": main["url"], "name": "Main", "what": "contacts"} in account["left_out"]
        state(c).ops.syncing.found.clear()
        passes(c)
        assert sorted(books(c)) == ["Shared"]
        assert "/card/main/bo.vcf" in server.cals["/card/main/"]

        # Its account removed: its address books go with it.
        c.delete(f"/api/accounts/{account['id']}")
        passes(c)
        assert books(c) == {}


def test_an_address_book_with_changes_not_sent_is_removed_only_when_discarded(tmp_path, server):
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        server.down = True
        c.post("/api/contacts", json={"name": "Lost", "address_book": main["id"]})
        refused = c.delete(f"/api/address-books/{main['id']}")
        assert refused.status_code == 409 and refused.json()["detail"]["unsent"] == 1
        assert "Main" in books(c)
        gone = c.delete(f"/api/address-books/{main['id']}", params={"discard": True})
        assert gone.json()["contacts"] == 1
        assert not any("Lost" in t for _, t in server.cals["/card/main/"].values())


def test_contacts_too_big_are_left_out_and_the_rest_synced(tmp_path, server, monkeypatch):
    """An answer is read only so far, a batch past it asked again in halves; a contact past it
    alone, or past a contact's own limit, is left out and said in Info, the sync going on."""
    monkeypatch.setattr(vcard, "MOST_CARD", 2000)
    monkeypatch.setattr(caldav, "MOST_ANSWER", 6000)
    server.put("/card/main/ana.vcf", card("ana", "Ana"))
    server.put("/card/main/mid.vcf", card("mid", "Mid", "3.0", "NOTE:" + "m" * 3000))
    server.put("/card/main/huge.vcf", card("huge", "Huge", "3.0", "NOTE:" + "h" * 7000))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        assert sorted(people(c, main["id"])) == ["Ana"] and not main.get("error")
        gets = [r for r in sent(server, "REPORT") if b"addressbook-multiget" in r.content]
        assert [r.content.count(b"href>") // 2 for r in gets] == [3, 1, 2, 1, 1]
        said = [x["message"] for x in state(c).log.entries if "a contact can be" in x["message"]]
        assert sorted(x.split("”")[0] for x in said) == ["“huge.vcf", "“mid.vcf"]
        assert all(x.endswith("so it wasn't taken in") for x in said)
        # Made small enough on the server, it comes in with the next sync.
        server.put("/card/main/mid.vcf", card("mid", "Mid"))
        assert sync(c, main["id"])["added"] == 1
        assert sorted(people(c, main["id"])) == ["Ana", "Mid"]


def test_an_answer_without_end_is_read_only_so_far(monkeypatch):
    """One sent in chunks without saying its length, and without end, is stopped at the limit:
    the contact alone in it is too big, never held whole."""
    monkeypatch.setattr(caldav, "MOST_ANSWER", 64 * 1024)
    read = 0

    class Endless(httpx.AsyncByteStream):
        async def __aiter__(self):
            nonlocal read
            while True:
                read += 4096
                yield b"x" * 4096

    def answer(r: httpx.Request) -> httpx.Response:
        return httpx.Response(207, stream=Endless())

    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(answer))
    too_big: set[str] = set()
    got = asyncio.run(
        caldav.fetch("https://card.test/b/", ["/b/a.vcf"], Auth(), "carddav", too_big)
    )
    assert got == {} and too_big == {"/b/a.vcf"} and read <= 72 * 1024


@pytest.mark.parametrize("tokens", [True, False])
def test_a_list_of_contacts_too_long_to_read_fails_the_sync(tmp_path, server, monkeypatch, tokens):
    """What's in an address book (sync-collection, or every ETag) is read only so far too:
    part of a list can't be synced, so the sync fails and says so."""
    server.tokens = tokens
    server.put("/card/main/ana.vcf", card("ana", "Ana"))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        for i in range(40):
            server.put(f"/card/main/{i}.vcf", card(f"c{i}", f"C{i}"))
        state(c).ops.address_books.save(
            state(c).ops.address_books.items[main["id"]].model_copy(update={"sync_token": None})
        )
        with monkeypatch.context() as m:
            m.setattr(caldav, "MOST_ANSWER", 2000)
            refused = c.post(f"/api/address-books/{main['id']}/sync")
        assert refused.status_code >= 400
        assert "list of contacts is over" in refused.json()["detail"]
        assert "list of contacts is over" in books(c)["Main"]["error"]
        assert sorted(people(c, main["id"])) == ["Ana"]
        assert sync(c, main["id"])["added"] == 40 and not books(c)["Main"].get("error")


def test_a_contact_too_big_is_fetched_again_only_once_changed(tmp_path, server, monkeypatch):
    """Without sync tokens every contact is compared each sync: one left out for its size is
    remembered with its ETag, and not fetched or said again until it changes."""
    monkeypatch.setattr(vcard, "MOST_CARD", 2000)
    monkeypatch.setattr(caldav, "MOST_ANSWER", 6000)
    server.tokens = False
    server.put("/card/main/mid.vcf", card("mid", "Mid", "3.0", "NOTE:" + "m" * 3000))
    server.put("/card/main/huge.vcf", card("huge", "Huge", "3.0", "NOTE:" + "h" * 7000))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        assert "too_big" not in main

        def multigets() -> list[httpx.Request]:
            return [r for r in sent(server, "REPORT") if b"addressbook-multiget" in r.content]

        def said() -> list[str]:
            messages = (x["message"] for x in state(c).log.entries)
            return [m for m in messages if "a contact can be" in m]

        fetches = len(multigets())
        assert len(said()) == 2
        sync(c, main["id"])
        sync(c, main["id"])
        assert len(multigets()) == fetches and len(said()) == 2
        # Changed and still too big: tried again, and said again.
        server.put("/card/main/huge.vcf", card("huge", "Huge", "3.0", "NOTE:" + "i" * 7000))
        sync(c, main["id"])
        assert len(multigets()) == fetches + 1 and len(said()) == 3
        # Made small enough, it comes in; one gone from the server is forgotten.
        server.put("/card/main/huge.vcf", card("huge", "Huge"))
        server.put("/card/main/mid.vcf", None)
        assert sync(c, main["id"])["added"] == 1
        assert state(c).ops.address_books.items[main["id"]].too_big == {}


def test_a_change_to_a_contact_too_big_on_the_server_waits_and_says_so(
    tmp_path, server, monkeypatch
):
    monkeypatch.setattr(vcard, "MOST_CARD", 2000)
    server.put("/card/main/ana.vcf", card("ana", "Ana"))
    with connected(tmp_path) as c:
        setup(c)
        main = books(c)["Main"]
        ana = c.get("/api/contacts").json()["contacts"][0]["id"]
        grown = card("ana", "Ana", "3.0", "NOTE:" + "m" * 3000)
        server.put("/card/main/ana.vcf", grown)

        def said() -> list[str]:
            return [x["message"] for x in state(c).log.entries if "too big" in x["message"]]

        # Changed before any sync has seen it grow, and after one has.
        for job in ("Cook", "Chef"):
            assert c.patch(f"/api/contacts/{ana}", json={"title": job}).status_code == 200
            sync(c, main["id"])
            sync(c, main["id"])
        assert len([m for m in said() if "kept in JIG, not synced" in m]) == 2
        assert not [x for x in state(c).log.entries if "copy was kept" in x["message"]]
        got = c.get(f"/api/contacts/{ana}").json()
        assert got["title"] == "Chef" and got["not_synced"]

        assert c.delete(f"/api/contacts/{ana}").status_code == 200
        sync(c, main["id"])
        assert [m for m in said() if "wasn't deleted there, only in JIG" in m]
        assert not [x for x in state(c).log.entries if "copy was kept" in x["message"]]
