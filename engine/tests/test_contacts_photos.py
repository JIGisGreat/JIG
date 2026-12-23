"""Contacts' photos and vCards at scale (H169): a long folded line is joined in time that grows
with it, and a photo too big to show, or with no data, is handled."""

from __future__ import annotations

import base64
import io

from test_agents import client
from test_contacts import FOUR, book

from jig.contacts import fields, vcard


def test_quoted_printable_is_looked_for_without_rejoining_the_line_at_each_fold():
    """A long property folded with every piece ending in `=` was joined again at each one to look
    for "quoted-printable": 770 KB took 5 seconds and 3 MB 79 (H169). A word split across a
    fold is still found, as vobject finds it."""
    import time

    import vobject.base

    split = (
        "BEGIN:VCARD\r\nVERSION:2.1\r\nNOTE;ENCODING=quoted-\r\n printable:a=\r\n b=\r\nc\r\n"
        "END:VCARD"
    )
    want = list(vobject.base.getLogicalLines(io.StringIO(split), allowQP=True))
    assert list(vcard.logical_lines(split)) == want
    folds = "".join(" " + "x" * 18 + "=\r\n" for _ in range(40_000))
    text = f"BEGIN:VCARD\r\nVERSION:3.0\r\nNOTE:start=\r\n{folds}FN:x\r\nEND:VCARD\r\n"
    start = time.perf_counter()
    lines = list(vcard.logical_lines(text))
    assert time.perf_counter() - start < 3
    assert len(lines) == 5


def test_a_photo_with_no_data_is_refused_and_a_big_one_goes_with_its_contact_to_another_version(
    tmp_path,
):
    import os

    big = base64.b64encode(os.urandom(fields.PHOTO_MAX + 1024)).decode()
    text = FOUR.replace(
        "PHOTO:data:image/png;base64,iVBORw0KGgo=", f"PHOTO:data:image/jpeg;base64,{big}"
    )
    with client(tmp_path) as c:
        four = book(c, name="Four", version="4.0")
        three = book(c, name="Three", version="3.0")
        res = c.post(
            "/api/contacts",
            json={
                "address_book": four["id"],
                "name": "A",
                "photo": "data:" + "x" * (fields.PHOTO_MAX * 2),
            },
        )
        assert res.status_code == 400, res.text
        c.post(f"/api/address-books/{four['id']}/import", json={"text": text})
        assert not c.get("/api/contacts/urn:uuid:4fbe").json()["has_photo"]
        res = c.patch("/api/contacts/urn:uuid:4fbe", json={"address_book": three["id"]})
        assert res.status_code == 200, res.text
        vcf = c.get(f"/api/address-books/{three['id']}/vcf").text
        assert big in "".join(x.removeprefix(" ") for x in vcf.split("\r\n"))
        assert "ENCODING=b" in vcf
