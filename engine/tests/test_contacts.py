"""Address books and contacts (docs/communication/contacts.md): vCard 3.0 and 4.0 read and
written over the copy they came as, contacts made, found, changed, moved and put back, `.vcf`
files, birthdays in the agenda, and backups."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image
from test_agents import client

from jig.contacts import fields, vcard

APPLE = (
    "BEGIN:VCARD\r\nVERSION:3.0\r\nPRODID:-//Apple Inc.//iOS 17//EN\r\nN:Doe;Jane;Q.;Dr.;\r\n"
    "FN:Doe, Jane\r\nORG:Acme;Research\r\nEMAIL;TYPE=INTERNET,WORK,pref:jane@acme.com\r\n"
    "item1.EMAIL:j@cottage.ca\r\nitem1.X-ABLabel:Cottage\r\nTEL;TYPE=CELL:+1 555 1234\r\n"
    "ADR;TYPE=HOME:;;1 Main St;Toronto;ON;M1M 1M1;Canada\r\n"
    "BDAY;X-APPLE-OMIT-YEAR=1604:1604-04-05\r\nitem2.X-ABDATE:2005-06-07\r\n"
    "item2.X-ABLabel:_$!<Anniversary>!$_\r\nURL:https://x.example/a,b\r\n"
    "NOTE:Line one\\nline two\\, comma\r\nCATEGORIES:Friends,Work\r\n"
    "PHOTO;ENCODING=b;TYPE=JPEG:/9j/4AAQSkZJRg==\r\nX-CUSTOM:keep me\r\nUID:abc-123\r\n"
    "END:VCARD\r\n"
)
FOUR = (
    "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Bob Smith\r\nN:Smith;Bob;;;\r\n"
    "PHOTO:data:image/png;base64,iVBORw0KGgo=\r\nBDAY:--0412\r\n"
    'TEL;VALUE=uri;TYPE="voice,home":tel:+1-555-555-0100\r\nUID:urn:uuid:4fbe\r\nEND:VCARD\r\n'
)


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


def test_vcards_are_read_whole_and_written_over_their_own_copy():
    f = fields.read(vcard.one(APPLE))
    # An unescaped comma doesn't cut a value short; Apple's labels and dates are understood.
    assert f["name"] == "Doe, Jane" and (f["given"], f["family"]) == ("Jane", "Doe")
    assert f["emails"] == [
        {"value": "jane@acme.com", "label": "work"},
        {"value": "j@cottage.ca", "label": "Cottage"},
    ]
    assert f["phones"] == [{"value": "+1 555 1234", "label": "mobile"}]
    assert f["addresses"][0]["city"] == "Toronto" and f["addresses"][0]["label"] == "home"
    assert (f["birthday"], f["anniversary"]) == ("--04-05", "2005-06-07")
    # A day the calendar hasn't, in a card, is no birthday at all (and no age).
    odd = fields.read(vcard.one(APPLE.replace("1604-04-05", "2001-02-29")))
    assert odd["birthday"] == ""
    assert f["websites"] == ["https://x.example/a,b"]
    assert f["notes"] == "Line one\nline two, comma" and f["groups"] == ["Friends", "Work"]
    assert f["photo"] == "data:image/jpeg;base64,/9j/4AAQSkZJRg=="
    # Nothing changed is the same text; a change rewrites only its own lines.
    assert fields.written(f, APPLE) == APPLE
    mine = {"value": "x@lake.ca", "label": "Lake"}
    out = fields.written({"emails": [f["emails"][0], mine], "anniversary": "2006-01-01"}, APPLE)
    assert "item1" not in out and "item3.EMAIL:x@lake.ca\r\nitem3.X-ABLABEL:Lake\r\n" in out
    assert "X-ANNIVERSARY:2006-01-01" in out and "X-ABDATE" not in out
    for kept in ("FN:Doe, Jane", "N:Doe;Jane;Q.;Dr.;", "X-CUSTOM:keep me", "PRODID:-//Apple"):
        assert kept in out
    assert out.index("EMAIL;TYPE=WORK") < out.index("TEL;") and "REV:" in out

    # vCard 4.0: a data: photo kept whole, and written as 4.0 writes.
    four = fields.read(vcard.one(FOUR))
    assert four["photo"] == "data:image/png;base64,iVBORw0KGgo=" and four["birthday"] == "--04-12"
    assert four["phones"] == [{"value": "+1-555-555-0100", "label": "home"}]
    out = fields.written({"birthday": "1990-04-12"}, FOUR)
    assert "BDAY:19900412" in out and "PHOTO:data:image/png;base64,iVBORw0KGgo=" in out
    # A new 3.0 card has FN and N; long lines fold at 75 octets, never inside a character.
    made = fields.written({"given": "Zoë", "family": "Ng", "notes": "é" * 60}, None, "u1")
    assert "FN:Zoë Ng" in made and "N:Ng;Zoë;;;" in made
    assert all(len(x.encode()) <= 75 for x in made.split("\r\n"))
    assert fields.read(vcard.one(made))["notes"] == "é" * 60


def book(c, **data) -> dict:
    res = c.post("/api/address-books", json={"name": "People", **data})
    assert res.status_code == 200, res.text
    return res.json()


def contact(c, **data) -> dict:
    res = c.post("/api/contacts", json=data)
    assert res.status_code == 200, res.text
    return res.json()


def found(c, **q) -> list[str]:
    res = c.get("/api/contacts", params=q)
    assert res.status_code == 200, res.text
    return [x["name"] for x in res.json()["contacts"]]


def test_contacts_are_made_found_changed_and_put_back(tmp_path):
    with client(tmp_path) as c:
        ana = contact(
            c,
            given="Ana",
            family="Lima",
            emails=["ana@lima.br"],
            phones=[{"value": "(416) 555-0199", "label": "mobile"}],
            organization="Acme",
            groups="Family, Friends",
        )
        assert ana["name"] == "Ana Lima" and ana["history"][0]["text"] == "Created"
        assert ana["emails"] == [{"value": "ana@lima.br", "label": "other"}]
        assert ana["groups"] == ["Family", "Friends"]
        home = c.get("/api/address-books").json()["address_books"][0]
        assert home["name"] == "Contacts" and home["contacts"] == 1  # made for it
        assert home["groups"] == [
            {"name": "Family", "contacts": 1},
            {"name": "Friends", "contacts": 1},
        ]
        contact(c, name="Anatole France", organization="Lima Books")
        contact(c, name="Bea", emails=[{"value": "bea@acme.com", "label": "work"}])
        # Closest first: the name itself, then a name starting so, then anything with it.
        assert found(c, search="ana") == ["Ana Lima", "Anatole France"]
        assert found(c, search="lima") == ["Ana Lima", "Anatole France"]
        assert found(c, search="4165550199") == ["Ana Lima"]  # a phone number's digits
        assert found(c, search="acme") == ["Ana Lima", "Bea"]
        assert found(c, group="Family") == ["Ana Lima"]
        assert found(c) == ["Ana Lima", "Anatole France", "Bea"]

        res = c.patch(f"/api/contacts/{ana['id']}", json={"phones": [], "title": "Chef"})
        changed = res.json()
        assert changed["phones"] == [] and changed["title"] == "Chef"
        assert changed["history"][0]["text"] == "Changed the phone numbers and the job title"
        # Said as a message the editor translates
        # (docs/architecture/i18n/engine.md#the-engines-messages).
        assert changed["history"][0]["said"] == {
            "id": "Changed {fields}",
            "values": {
                "fields": {
                    "list": [
                        {"id": "the phone numbers", "values": {}},
                        {"id": "the job title", "values": {}},
                    ],
                    "or": False,
                }
            },
        }
        # Update's previous puts it back as it was (undo), and Delete's vcf brings it back.
        back = c.patch(f"/api/contacts/{ana['id']}", json={"vcf": changed["previous"]["vcf"]})
        assert back.json()["phones"][0]["value"] == "(416) 555-0199"
        gone = c.delete(f"/api/contacts/{ana['id']}").json()
        assert found(c, search="ana") == ["Anatole France"]
        again = contact(c, id=ana["id"], vcf=gone["vcf"], address_book=gone["address_book"])
        assert again["name"] == "Ana Lima" and again["uid"] == ana["uid"]

        # Moved to another address book; one it isn't in can't be named.
        work = book(c, name="Work")
        moved = c.patch(f"/api/contacts/{ana['id']}", json={"address_book": "Work"}).json()
        assert moved["address_book"] == work["id"]
        assert moved["history"][0]["text"] == "Moved to “Work”"
        assert moved["history"][0]["said"] == {
            "id": "Moved to “{book}”",
            "values": {"book": "Work"},
        }
        assert found(c, address_books=work["id"]) == ["Ana Lima"]
        bad = c.patch(f"/api/contacts/{ana['id']}", json={"birthday": "soon"})
        assert bad.status_code == 400 and "YYYY-MM-DD" in bad.text
        # A day the calendar hasn't is refused, and so is a group with a comma, given in a list.
        bad = c.patch(f"/api/contacts/{ana['id']}", json={"birthday": "2001-02-29"})
        assert bad.status_code == 400 and "YYYY-MM-DD" in bad.text
        leap = c.patch(f"/api/contacts/{ana['id']}", json={"birthday": "2000-02-29"})
        assert leap.json()["birthday"] == "2000-02-29"
        bad = c.patch(f"/api/contacts/{ana['id']}", json={"groups": ["x,y"]})
        assert bad.status_code == 400 and "commas" in bad.text
        assert c.delete(f"/api/address-books/{work['id']}").json()["contacts"] == 1
        assert c.get(f"/api/contacts/{ana['id']}").status_code == 404


def test_names_are_listed_with_their_accents_aside(tmp_path):
    with client(tmp_path) as c:
        people = book(c)
        for name in ("Kofi Mensah", "élise Gagnon", "Ana Lima", "Elise Gagnon", "Émile Roy", "eve"):
            contact(c, address_book=people["id"], name=name)
        order = ["Ana Lima", "Elise Gagnon", "élise Gagnon", "Émile Roy", "eve", "Kofi Mensah"]
        assert found(c) == order
        # A search's matches as close as each other keep the same order.
        assert found(c, search="gagnon") == ["Elise Gagnon", "élise Gagnon"]
        assert found(c, limit=3) == order[:3]


def test_vcf_files_are_imported_by_uid_and_exported(tmp_path):
    with client(tmp_path) as c:
        people = book(c)
        both = APPLE + FOUR
        got = c.post(f"/api/address-books/{people['id']}/import", json={"text": both}).json()
        assert (got["added"], got["changed"]) == (2, 0)
        # Again: nothing doubled; a changed card changes its contact.
        again = c.post(
            f"/api/address-books/{people['id']}/import",
            json={"text": both.replace("Bob Smith", "Robert Smith")},
        ).json()
        assert (again["added"], again["changed"]) == (0, 1)
        jane = c.get("/api/contacts/abc-123").json()
        assert jane["photo"].startswith("data:image/jpeg") and jane["has_photo"]
        # Listed, the photo is left out but marked, for the Contacts editor's cards.
        bare = contact(c, address_book=people["id"], name="No Picture")
        for search in ("", "jane", "picture"):
            q = {"address_books": people["id"], "search": search}
            listed = c.get("/api/contacts", params=q).json()["contacts"]
            assert all("photo" not in x for x in listed)
            shown = {x["name"]: x["has_photo"] for x in listed}
            assert (
                shown
                == {
                    "": {"Doe, Jane": True, "Robert Smith": True, "No Picture": False},
                    "jane": {"Doe, Jane": True},
                    "picture": {"No Picture": False},
                }[search]
            )
        c.delete(f"/api/contacts/{bare['id']}")
        photo = c.get("/api/contact-photos/abc-123")
        assert photo.headers["content-type"] == "image/jpeg" and photo.content[:2] == b"\xff\xd8"
        assert photo.headers["x-content-type-options"] == "nosniff"
        assert photo.headers.get_list("content-security-policy")[0] == "sandbox"
        # A picture whose script would run (SVG) isn't shown by its address.
        svg = base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>")
        card = "BEGIN:VCARD\r\nVERSION:4.0\r\nUID:svg\r\nFN:S\r\n"
        card += f"PHOTO:data:image/svg+xml;base64,{svg.decode()}\r\nEND:VCARD\r\n"
        c.post(f"/api/address-books/{people['id']}/import", json={"text": card})
        assert c.get("/api/contact-photos/svg").status_code == 415
        c.delete("/api/contacts/svg")
        # A UID is its id, colons and all.
        [bob] = [
            x for x in c.get("/api/contacts").json()["contacts"] if x["uid"] == "urn:uuid:4fbe"
        ]
        assert bob["id"] == "urn:uuid:4fbe" and bob["name"] == "Robert Smith"
        text = c.get(f"/api/address-books/{people['id']}/vcf").text
        assert text.count("BEGIN:VCARD") == 2 and "X-CUSTOM:keep me" in text
        res = c.post(f"/api/address-books/{people['id']}/export", json={"path": "out.vcf"})
        assert (tmp_path / "files" / "out.vcf").read_text().count("END:VCARD") == 2, res.text


def test_birthdays_are_in_the_agenda(tmp_path):
    with client(tmp_path) as c:
        contact(c, name="Ana", birthday="1990-11-09")
        contact(c, name="Leap", birthday="--02-29")
        day = c.get("/api/agenda", params={"start": "2026-11-09"}).json()["items"]
        [ana] = [i for i in day if i["kind"] == "birthday"]
        assert (ana["title"], ana["start"], ana["all_day"], ana["age"]) == (
            "Ana",
            "2026-11-09",
            True,
            36,
        )
        feb = c.get("/api/agenda", params={"start": "2027-02-01", "end": "2027-02-28"}).json()
        [leap] = [i for i in feb["items"] if i["kind"] == "birthday"]
        assert leap["start"] == "2027-02-28" and "age" not in leap


def test_a_backup_carries_address_books_and_their_contacts(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        people = book(c, colour="#33b679")
        contact(c, name="Ana", address_book=people["id"], emails=["ana@x.ca"])
        c.post("/api/backup", json={"path": "b.jig"})
        written = (old / "files" / "b.jig").read_bytes()
    with client(new) as c:
        (new / "files").mkdir(parents=True, exist_ok=True)
        (new / "files" / "b.jig").write_bytes(written)
        seen = c.post("/api/import/inspect", json={"path": "b.jig"}).json()
        assert (seen["address_books"], seen["contacts"]) == (1, 1)
        got = c.post("/api/import", json={"allow_untrusted": True, "path": "b.jig"}).json()
        assert got["imported"]["contacts"] == [{"id": people["id"], "name": "People"}]
        assert found(c, search="ana") == ["Ana"]
        # Here already: one clash, which Keep Both makes again beside it.
        clash = c.post("/api/import", json={"allow_untrusted": True, "path": "b.jig"}).json()[
            "conflicts"
        ]
        assert {"kind": "address book", "id": "*", "name": "1 address book"} in clash
        c.post(
            "/api/import", json={"allow_untrusted": True, "path": "b.jig", "conflict": "keep_both"}
        )
        assert len(c.get("/api/address-books").json()["address_books"]) == 2
        assert found(c, search="ana") == ["Ana", "Ana"]


def test_groups_are_added_renamed_deleted_and_put_back(tmp_path):
    with client(tmp_path) as c:
        ana = contact(c, name="Ana", groups=["Family"])
        bo = contact(c, name="Bo")
        both = [ana["id"], bo["id"]]
        res = c.post("/api/contact-groups", json={"contacts": both, "add": "Book Club"})
        got = res.json()
        assert got["changed"] == 2 and found(c, group="Book Club") == ["Ana", "Bo"]
        assert c.get(f"/api/contacts/{bo['id']}").json()["history"][0]["text"] == (
            "Added to the group “Book Club”"
        )
        # Its previous puts each one's groups back (undo).
        c.post("/api/contact-groups", json={"previous": got["previous"]})
        assert found(c, group="Book Club") == [] and found(c, group="Family") == ["Ana"]
        # Renamed into one there already, they join it; deleted, the contacts stay.
        c.post("/api/contact-groups", json={"contacts": [bo["id"]], "add": "Kin"})
        renamed = c.post("/api/contact-groups/rename", json={"group": "Family", "name": "Kin"})
        assert renamed.json()["changed"] == 1 and found(c, group="Kin") == ["Ana", "Bo"]
        assert c.get(f"/api/contacts/{ana['id']}").json()["groups"] == ["Kin"]
        gone = c.post("/api/contact-groups/delete", json={"group": "Kin"}).json()
        assert gone["changed"] == 2 and found(c) == ["Ana", "Bo"]
        assert c.get("/api/address-books").json()["address_books"][0]["groups"] == []
        bad = c.post("/api/contact-groups", json={"contacts": [ana["id"]], "add": "a,b"})
        assert bad.status_code == 400 and "commas" in bad.text
        # Some contacts exported, wherever they are.
        c.post("/api/contacts/export", json={"path": "two.vcf", "contacts": [ana["id"]]})
        assert (tmp_path / "files" / "two.vcf").read_text().count("BEGIN:VCARD") == 1
        # A picture's path as a photo: made small and carried in the vCard.
        Image.new("RGB", (900, 600), "red").save(tmp_path / "files" / "me.png")
        got = c.patch(f"/api/contacts/{ana['id']}", json={"photo": "me.png"}).json()
        assert got["photo"].startswith("data:image/jpeg;base64,")
        shown = Image.open(io.BytesIO(c.get(f"/api/contact-photos/{ana['id']}").content))
        assert shown.size == (512, 341)
        # The name shown follows its parts when it was them joined, and not otherwise.
        cy = contact(c, given="Cy", family="Lo")
        assert c.patch(f"/api/contacts/{cy['id']}", json={"family": "Ng"}).json()["name"] == "Cy Ng"
        dr = contact(c, name="Dr. Cy", given="Cy")
        assert c.patch(f"/api/contacts/{dr['id']}", json={"given": "C."}).json()["name"] == "Dr. Cy"
        # An import says what it made and changed, for undo.
        book_id = ana["address_book"]
        got = c.post(f"/api/address-books/{book_id}/import", json={"text": APPLE}).json()
        assert got["made"] == ["abc-123"] and got["previous"] == []


def test_a_big_photo_is_read_quickly_and_one_too_big_isnt_shown(tmp_path):
    """A vCard's folded lines are joined in time that grows with them: vobject's copy of the
    line so far at each fold took a 3 MB photo 14 seconds and a 30 MB one forever (QA-157). A
    photo over `PHOTO_MAX` isn't shown, and stays in the vCard as it came; one given that big is
    made small."""
    import os
    import time

    big = base64.b64encode(os.urandom(fields.PHOTO_MAX + 1024)).decode()
    lines = "".join(f" {big[i : i + 74]}\r\n" for i in range(0, len(big), 74))
    small = "PHOTO;ENCODING=b;TYPE=JPEG:/9j/4AAQSkZJRg==\r\n"
    text = APPLE.replace(small, f"PHOTO;ENCODING=b:\r\n{lines}")
    start = time.perf_counter()
    card = vcard.one(text)
    assert time.perf_counter() - start < 2  # 2.8 MB of base64: about 25 s before
    assert "".join(card.first("PHOTO").value.split()) == big  # type: ignore[union-attr]
    assert vcard.one(card.text()).text() == card.text()
    with client(tmp_path) as c:
        people = book(c)
        c.post(f"/api/address-books/{people['id']}/import", json={"text": text})
        jane = c.get("/api/contacts/abc-123").json()
        assert jane["name"] == "Doe, Jane" and not jane["photo"] and not jane["has_photo"]
        vcf = c.get(f"/api/address-books/{people['id']}/vcf").text
        assert "".join(x.removeprefix(" ") for x in vcf.split("\r\n")).count(big) == 1
        picture = io.BytesIO()
        Image.effect_noise((1600, 1600), 90).convert("RGB").save(picture, "PNG")
        given = f"data:image/png;base64,{base64.b64encode(picture.getvalue()).decode()}"
        assert fields.photo_size(given) > fields.PHOTO_MAX
        made = contact(c, address_book=people["id"], name="Big", photo=given)
        assert made["photo"].startswith("data:image/jpeg")
        assert fields.photo_size(made["photo"]) < 200_000


def test_folded_and_quoted_printable_lines_are_joined_as_vobject_joins_them():
    import vobject.base

    text = (
        "BEGIN:VCARD\r\nVERSION:2.1\r\nN:Doe;Jane\r\n\tQ.\r\n\r\n"
        "NOTE;ENCODING=QUOTED-PRINTABLE:one=\r\n two=\r\nthree\r\nFN:x=\r\nEND:VCARD"
    )
    want = list(vobject.base.getLogicalLines(io.StringIO(text), allowQP=True))
    assert list(vcard.logical_lines(text)) == want


def test_an_import_too_big_is_refused_and_says_why(tmp_path, monkeypatch):
    """A file past `MOST_FILE`, one with more than `MOST_CARDS` contacts or one contact past
    `MOST_CARD` is refused, before anything is taken in."""
    monkeypatch.setattr(vcard, "MOST_FILE", 2000)
    monkeypatch.setattr(vcard, "MOST_CARDS", 2)
    monkeypatch.setattr(vcard, "MOST_CARD", 1500)
    with client(tmp_path) as c:
        people = book(c)
        url = f"/api/address-books/{people['id']}/import"

        def card(uid: str, note: str = "") -> str:
            return f"BEGIN:VCARD\r\nVERSION:4.0\r\nUID:{uid}\r\nFN:{uid}\r\n{note}END:VCARD\r\n"

        (tmp_path / "files" / "big.vcf").write_text(card("a", "NOTE:" + "x" * 2100 + "\r\n"))
        res = c.post(url, json={"path": "big.vcf"})
        assert res.status_code == 400 and "“big.vcf” is 0.1 MB, more than the 0.1 MB" in res.text
        res = c.post(url, json={"text": card("a", "NOTE:" + "x" * 2100 + "\r\n")})
        assert res.status_code == 400 and "The vCard text is 0.1 MB" in res.text
        res = c.post(url, json={"text": card("a") + card("b") + card("c")})
        assert res.status_code == 400 and "It has 3 contacts, more than the 2" in res.text
        assert res.json()["message"]["values"] == {"n": {"number": 3}, "most": {"number": 2}}
        res = c.post(url, json={"text": card("a") + card("b", "NOTE:" + "x" * 1600 + "\r\n")})
        assert res.status_code == 400
        assert "The contact “b” is 0.1 MB, more than the 0.1 MB" in res.text
        assert c.get("/api/contacts").json()["contacts"] == []
        got = c.post(url, json={"text": card("a") + card("b")}).json()
        assert got["added"] == 2
