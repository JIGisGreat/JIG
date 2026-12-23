"""PDFs changed (docs/nodes/documents/pdfs.md#changing-pdfs): merged, split, pages taken out and
turned, metadata set, forms read, filled and flattened, and encryption set or taken off, each into a
new file, a password kept."""

import asyncio
import io

import pypdf
import pytest
from helpers import link, make_ops, node, sock
from test_files import run_root
from test_pdfs import write_pdf

from jig import default_registry
from jig.operations import Invalid, WrongPassphrase


def texts(path, password: str = "") -> list[str]:
    reader = pypdf.PdfReader(path)
    if password:
        reader.decrypt(password)
    return [page.extract_text().strip() for page in reader.pages]


def form_pdf() -> bytes:
    """One page with a text field (name), a checkbox (agree), a radio group (size: S or M) and
    a choice (colour: Red or Green), each with an appearance a viewer draws."""
    box = (
        "<< /Type /XObject /Subtype /Form /BBox [0 0 18 18] /Length 18 >>\nstream\n"
        "0 g 2 2 14 14 re f\nendstream"
    )
    off = "<< /Type /XObject /Subtype /Form /BBox [0 0 18 18] /Length 0 >>\nstream\n\nendstream"
    widget = "/Type /Annot /Subtype /Widget /P 4 0 R"
    bodies = {
        1: "<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [5 0 R 6 0 R 7 0 R 12 0 R] "
        "/DA (/Helv 0 Tf 0 g) /DR << /Font << /Helv 3 0 R >> >> >> >>",
        2: "<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
        3: "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        4: "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << >> "
        "/Annots [5 0 R 6 0 R 8 0 R 9 0 R 12 0 R] >>",
        5: f"<< {widget} /FT /Tx /T (name) /V (Old) /Rect [72 700 300 720] "
        "/DA (/Helv 12 Tf 0 g) >>",
        6: f"<< {widget} /FT /Btn /T (agree) /V /Off /AS /Off /Rect [72 660 90 678] "
        "/AP << /N << /Yes 10 0 R /Off 11 0 R >> >> >>",
        7: "<< /FT /Btn /Ff 49152 /T (size) /V /Off /Kids [8 0 R 9 0 R] >>",
        8: f"<< {widget} /Parent 7 0 R /AS /Off /Rect [72 620 90 638] "
        "/AP << /N << /S 10 0 R /Off 11 0 R >> >> >>",
        9: f"<< {widget} /Parent 7 0 R /AS /Off /Rect [100 620 118 638] "
        "/AP << /N << /M 10 0 R /Off 11 0 R >> >> >>",
        10: box,
        11: off,
        12: f"<< {widget} /FT /Ch /Ff 131072 /T (colour) /Opt [(Red) (Green)] /V (Red) "
        "/Rect [72 580 200 600] /DA (/Helv 12 Tf 0 g) >>",
    }
    out = io.BytesIO()
    out.write(b"%PDF-1.7\n")
    offsets = {}
    for number, body in bodies.items():
        offsets[number] = out.tell()
        out.write(f"{number} 0 obj\n{body}\nendobj\n".encode())
    xref, size = out.tell(), len(bodies) + 1
    out.write(f"xref\n0 {size}\n0000000000 65535 f \n".encode())
    for number in range(1, size):
        out.write(f"{offsets[number]:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def test_merge_pdfs_joins_pages_in_order_and_keeps_a_password(tmp_path):
    ops = make_ops(tmp_path)
    files = tmp_path / "files"
    write_pdf(files / "a.pdf", ["A1", "A2"])
    write_pdf(files / "b.pdf", ["B1"], password="pw")
    out, _ = run_root(
        [
            node(
                "m",
                "document.merge_pdfs",
                values={"paths": ["b.pdf", "a.pdf"], "password": "pw"},
            )
        ],
        [link("m", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["p"] == str(files / "b merged.pdf")
    # b.pdf needed a password, so what it's merged into does too.
    assert texts(out["p"], "pw") == ["B1", "A1", "A2"]
    with pytest.raises(WrongPassphrase, match="needs a password"):
        asyncio.run(ops.pdf_info(out["p"]))
    # If Exists: Error refuses, Number numbers.
    with pytest.raises(Invalid, match="If Exists is Error"):
        asyncio.run(ops.merge_pdfs(["a.pdf", "a.pdf"], name="b merged", password="pw"))
    again = asyncio.run(ops.merge_pdfs(["a.pdf", "a.pdf"], name="both", if_exists="number"))
    assert again.name == "both.pdf" and texts(again) == ["A1", "A2", "A1", "A2"]
    with pytest.raises(Invalid, match="list of the PDFs"):
        asyncio.run(ops.merge_pdfs([]))


def test_split_pdf_writes_a_pdf_for_every_few_pages(tmp_path):
    ops = make_ops(tmp_path)
    files = tmp_path / "files"
    write_pdf(files / "r.pdf", [f"P{n}" for n in range(1, 6)])
    written = asyncio.run(ops.split_pdf("r.pdf", 2))
    assert [p.name for p in written] == ["r 1-2.pdf", "r 3-4.pdf", "r 5.pdf"]
    assert {p.parent for p in written} == {files / "r"}
    assert [texts(p) for p in written] == [["P1", "P2"], ["P3", "P4"], ["P5"]]
    # With If Exists Error, one there stops all of them before any is written.
    for p in written[1:]:
        p.unlink()
    with pytest.raises(Invalid, match="If Exists is Error"):
        asyncio.run(ops.split_pdf("r.pdf", 2))
    assert sorted(p.name for p in (files / "r").iterdir()) == ["r 1-2.pdf"]

    write_pdf(files / "ten.pdf", [str(n) for n in range(10)])
    names = [p.name for p in asyncio.run(ops.split_pdf("ten.pdf", 1, "parts"))]
    assert names[:2] == ["ten 01.pdf", "ten 02.pdf"] and names[-1] == "ten 10.pdf"


def test_extract_pages_takes_reorders_and_repeats_pages(tmp_path):
    ops = make_ops(tmp_path)
    write_pdf(tmp_path / "files" / "r.pdf", ["One", "Two", "Three"])
    made = asyncio.run(ops.extract_pdf_pages("r.pdf", "3, 1; 1"))
    assert made.name == "r pages 3,1,1.pdf"
    assert texts(made) == ["Three", "One", "One"]
    with pytest.raises(Invalid, match="has pages 1 to 3, not 4"):
        asyncio.run(ops.extract_pdf_pages("r.pdf", "4", name="x"))


def test_rotate_pages_turns_only_the_pages_picked(tmp_path):
    ops = make_ops(tmp_path)
    write_pdf(tmp_path / "files" / "r.pdf", ["One", "Two", "Three"])
    out, _ = run_root(
        [
            node(
                "r",
                "document.rotate_pages",
                values={"path": "r.pdf", "angle": "270", "pages": "2-"},
            )
        ],
        [link("r", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["p"].endswith("r rotated.pdf")
    assert [page.rotation for page in pypdf.PdfReader(out["p"]).pages] == [0, 270, 270]
    with pytest.raises(Invalid, match="90, 180 or 270"):
        asyncio.run(ops.rotate_pdf_pages("r.pdf", 45, name="x"))


def test_set_pdf_metadata_sets_removes_and_keeps_fields(tmp_path):
    ops = make_ops(tmp_path)
    files = tmp_path / "files"
    write_pdf(files / "r.pdf", ["One"], metadata={"/Title": "Old", "/Author": "Ada"})
    out, _ = run_root(
        [
            node(
                "m",
                "document.set_pdf_metadata",
                values={
                    "path": "r.pdf",
                    "changes": {"subject": "Sums", "created": "2024-03-01T09:30:00-05:00"},
                    "title": "New",
                    "keywords": "",
                    "name": "same",
                },
                items={
                    "fields": [
                        {"id": "title", "name": "Title", "type": "string"},
                        {"id": "keywords", "name": "Keywords", "type": "string"},
                    ]
                },
            )
        ],
        [link("m", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    found = asyncio.run(ops.pdf_info(out["p"]))
    assert (found["title"], found["author"], found["subject"]) == ("New", "Ada", "Sums")
    assert found["created"] == "2024-03-01T09:30:00-05:00" and found["keywords"] == ""
    # Empty removes a field; unknown fields and dates that aren't are said.
    gone = asyncio.run(ops.set_pdf_metadata("same.pdf", {"author": None}, name="gone"))
    assert asyncio.run(ops.pdf_info(gone))["author"] == ""
    with pytest.raises(Invalid, match="no metadata field colour"):
        asyncio.run(ops.set_pdf_metadata("r.pdf", {"colour": "red"}, name="x"))
    with pytest.raises(Invalid, match="created is a date"):
        asyncio.run(ops.set_pdf_metadata("r.pdf", {"created": "soon"}, name="x"))


def test_a_form_is_read_and_filled_and_flattened(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "f.pdf").write_bytes(form_pdf())
    out, _ = run_root(
        [node("r", "document.read_pdf_form", values={"path": "f.pdf"})],
        [link("r", "values", "out", "v"), link("r", "fields", "out", "f")],
        [sock("v", "json"), sock("f", "json")],
        tmp_path,
        ops=ops,
    )
    assert out["v"] == {"name": "Old", "agree": False, "size": "", "colour": "Red"}
    assert [(f["type"], f["options"]) for f in out["f"]] == [
        ("text", []),
        ("checkbox", ["Yes"]),
        ("radio", ["S", "M"]),
        ("choice", ["Red", "Green"]),
    ]

    values = {"name": "Ada", "agree": True, "size": "M", "colour": "Green"}
    filled = asyncio.run(ops.fill_pdf_form("f.pdf", values))
    assert filled.name == "f filled.pdf"
    assert {f["name"]: f["value"] for f in asyncio.run(ops.pdf_form(filled))} == values

    # Flattened, the values are part of the page and the form is gone.
    flat = asyncio.run(ops.fill_pdf_form("f.pdf", {"name": "Bea"}, True, name="flat"))
    assert not asyncio.run(ops.pdf_info(flat))["form"]
    assert asyncio.run(ops.pdf_form(flat)) == []
    assert "Bea" in asyncio.run(ops.pdf_text(flat))

    with pytest.raises(Invalid, match="no field age: its fields are name, agree, size"):
        asyncio.run(ops.fill_pdf_form("f.pdf", {"age": 3}, name="x"))
    with pytest.raises(Invalid, match="size takes one of S, M, not 'L'"):
        asyncio.run(ops.fill_pdf_form("f.pdf", {"size": "L"}, name="x"))
    write_pdf(tmp_path / "files" / "plain.pdf", ["No form"])
    with pytest.raises(Invalid, match="has no form to fill"):
        asyncio.run(ops.fill_pdf_form("plain.pdf", {}))


def test_encrypt_pdf_sets_and_takes_off_passwords_and_rights(tmp_path):
    ops = make_ops(tmp_path)
    write_pdf(tmp_path / "files" / "r.pdf", ["Secret"])
    locked = asyncio.run(ops.encrypt_pdf("r.pdf", "open"))
    assert locked.name == "r encrypted.pdf"
    with pytest.raises(WrongPassphrase, match="needs a password"):
        asyncio.run(ops.read_pdf(locked))
    assert asyncio.run(ops.read_pdf(locked, password="open"))["texts"] == ["Secret"]

    # Rights without a password: it opens, encrypted, and can't be printed.
    kept = asyncio.run(ops.encrypt_pdf("r.pdf", allow=("copying",), name="no print"))
    assert asyncio.run(ops.pdf_info(kept))["encrypted"]
    rights = pypdf.PdfReader(kept).user_access_permissions
    assert rights is not None and not rights & pypdf.constants.UserAccessPermissions.PRINT

    # With neither password and every right, it's written open.
    opened = asyncio.run(ops.encrypt_pdf(locked, password="open"))
    assert opened.name == "r encrypted decrypted.pdf"
    assert not asyncio.run(ops.pdf_info(opened))["encrypted"]
    with pytest.raises(WrongPassphrase, match="password for r encrypted.pdf is wrong"):
        asyncio.run(ops.encrypt_pdf(locked, password="no", name="x"))


def test_a_change_keeps_both_passwords_and_the_rights(tmp_path):
    """Changed with either password, a PDF still opens with each, the user's with its rights
    and not the owner's, and the same pages read through PDFium; flattened too."""
    from pypdf.constants import UserAccessPermissions as Allow

    ops = make_ops(tmp_path)
    write_pdf(tmp_path / "files" / "r.pdf", ["One", "Two"])
    locked = asyncio.run(ops.encrypt_pdf("r.pdf", "user", "owner", allow=("copying",)))
    tmp_path.joinpath("files", "f.pdf").write_bytes(form_pdf())
    form = asyncio.run(ops.encrypt_pdf("f.pdf", "user", "owner", allow=("copying",)))
    changes = [
        lambda pw, n: ops.rotate_pdf_pages(locked, 90, "1", password=pw, name=n),
        lambda pw, n: ops.merge_pdfs([locked, locked], password=pw, name=n),
        lambda pw, n: ops.set_pdf_metadata(locked, {"title": "T"}, password=pw, name=n),
        lambda pw, n: ops.fill_pdf_form(form, {"name": "Bea"}, True, password=pw, name=n),
    ]
    for i, change in enumerate(changes):
        for given in ("user", "owner"):
            out = asyncio.run(change(given, f"{i} {given}"))
            for password, kind in (("user", "USER"), ("owner", "OWNER")):
                reader = pypdf.PdfReader(out)
                assert reader.decrypt(password) == pypdf.PasswordType[f"{kind}_PASSWORD"]
            rights = pypdf.PdfReader(out).user_access_permissions
            assert rights is not None and not rights & Allow.PRINT and rights & Allow.EXTRACT
            assert asyncio.run(ops.read_pdf(out, password="user"))["count"] >= 1
            with pytest.raises(WrongPassphrase, match="needs a password"):
                asyncio.run(ops.read_pdf(out))


def test_a_change_writes_over_its_own_pdf_only_when_asked(tmp_path):
    ops = make_ops(tmp_path)
    source = write_pdf(tmp_path / "files" / "r.pdf", ["One", "Two"])
    with pytest.raises(Invalid, match="If Exists is Error"):
        asyncio.run(ops.extract_pdf_pages("r.pdf", "2", name="r"))
    asyncio.run(ops.extract_pdf_pages("r.pdf", "2", name="r", if_exists="overwrite"))
    assert texts(source) == ["Two"]


def test_the_pdf_changing_nodes_have_side_effects():
    nodes = default_registry().nodes
    for kind in (
        "document.merge_pdfs",
        "document.split_pdf",
        "document.extract_pages",
        "document.rotate_pages",
        "document.set_pdf_metadata",
        "document.fill_pdf_form",
        "document.encrypt_pdf",
    ):
        assert nodes[kind].side_effects and not nodes[kind].cache
    assert not nodes["document.read_pdf_form"].cache
    assert not nodes["document.read_pdf_form"].side_effects
