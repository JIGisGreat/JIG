"""PDFs read (docs/nodes/documents/pdfs.md#reading-pdfs): PDF Info, Read PDF and Render PDF Page by
PDFium, a password's errors, page ranges, and Load File reading a PDF as its text."""

import asyncio
import io

import pypdf
import pytest
from fastapi.testclient import TestClient
from helpers import link, make_ops, node, sock
from PIL import Image
from test_files import SETTINGS, run_root

from jig import default_registry, pdfs
from jig.app import create_app
from jig.calls import NodeError
from jig.operations import Invalid, NotFound, WrongPassphrase
from jig.paths import Paths


def make_pdf(texts: list[str], *, form: bool = False) -> bytes:
    """A Letter-size PDF with a line of Helvetica on each page, and with `form` an empty
    AcroForm."""
    count = len(texts)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    acro = " /AcroForm << /Fields [] >>" if form else ""
    bodies: dict[int, bytes] = {
        1: f"<< /Type /Catalog /Pages 2 0 R{acro} >>".encode(),
        2: f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode(),
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for i, text in enumerate(texts):
        stream = f"BT /F1 24 Tf 72 700 Td ({text}) Tj ET".encode()
        bodies[4 + 2 * i] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font "
            f"<< /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        ).encode()
        bodies[5 + 2 * i] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = {}
    for number in sorted(bodies):
        offsets[number] = out.tell()
        out.write(f"{number} 0 obj\n".encode() + bodies[number] + b"\nendobj\n")
    xref, size = out.tell(), max(bodies) + 1
    out.write(f"xref\n0 {size}\n0000000000 65535 f \n".encode())
    for number in range(1, size):
        out.write(f"{offsets[number]:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def write_pdf(path, texts, *, password: str = "", metadata=None, form: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_pdf(texts, form=form))
    if password or metadata:
        writer = pypdf.PdfWriter(clone_from=str(path))
        if metadata:
            writer.add_metadata(metadata)
        if password:
            writer.encrypt(password)
        writer.write(str(path))
    return path


def test_page_ranges_are_taken_as_a_print_dialog_takes_them():
    assert pdfs.pages_in("", 4) == [1, 2, 3, 4]
    assert pdfs.pages_in("1-2, 4", 4) == [1, 2, 4]
    assert pdfs.pages_in("3-", 4) == [3, 4]
    assert pdfs.pages_in("-2; 4, 1", 4) == [1, 2, 4, 1]
    for wrong in ("0", "5", "3-2", "2-9", "a", "-"):
        with pytest.raises(pdfs.PdfError):
            pdfs.pages_in(wrong, 4)


def test_pdf_info_reads_pages_size_metadata_and_encryption(tmp_path):
    ops = make_ops(tmp_path)
    write_pdf(
        tmp_path / "files" / "a.pdf",
        ["One", "Two"],
        metadata={"/Title": "Report", "/Author": "Ada", "/CreationDate": "D:20240301093000-05'00'"},
    )
    found = asyncio.run(ops.pdf_info("a.pdf"))
    assert found["pages"] == 2
    assert (found["width"], found["height"]) == (612.0, 792.0)
    assert (found["title"], found["author"]) == ("Report", "Ada")
    assert found["created"] == "2024-03-01T09:30:00-05:00"
    assert not found["encrypted"] and not found["form"]

    write_pdf(tmp_path / "files" / "f.pdf", ["Fill"], form=True)
    assert asyncio.run(ops.pdf_info("f.pdf"))["form"]


def test_a_password_opens_an_encrypted_pdf_and_a_wrong_one_is_said(tmp_path):
    ops = make_ops(tmp_path)
    write_pdf(tmp_path / "files" / "s.pdf", ["Secret"], password="pw")
    with pytest.raises(WrongPassphrase, match="s.pdf needs a password"):
        asyncio.run(ops.read_pdf("s.pdf"))
    with pytest.raises(WrongPassphrase, match="password for s.pdf is wrong"):
        asyncio.run(ops.read_pdf("s.pdf", password="no"))
    assert asyncio.run(ops.read_pdf("s.pdf", password="pw"))["texts"] == ["Secret"]
    assert asyncio.run(ops.pdf_info("s.pdf", "pw"))["encrypted"]


def test_what_isnt_a_pdf_is_said(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "x.pdf").write_text("not one")
    with pytest.raises(Invalid, match="x.pdf isn't a PDF"):
        asyncio.run(ops.pdf_info("x.pdf"))
    with pytest.raises(NotFound):
        asyncio.run(ops.pdf_info("gone.pdf"))
    with pytest.raises(Invalid, match="has pages 1 to 1, not 3"):
        write_pdf(tmp_path / "files" / "one.pdf", ["One"])
        asyncio.run(ops.read_pdf("one.pdf", "3"))


def test_read_pdf_gives_the_pages_text_in_the_order_asked(tmp_path):
    write_pdf(tmp_path / "files" / "a.pdf", ["First page", "Second page", "Third page"])
    out, _ = run_root(
        [node("r", "document.read_pdf", values={"path": "a.pdf", "range": "3, 1"})],
        [
            link("r", "text", "out", "t"),
            link("r", "pages", "out", "p"),
            link("r", "numbers", "out", "n"),
            link("r", "page_count", "out", "c"),
        ],
        [sock("t", "string"), sock("p", "json"), sock("n", "json"), sock("c", "int")],
        tmp_path,
    )
    assert out == {
        "t": "Third page\n\nFirst page",
        "p": ["Third page", "First page"],
        "n": [3, 1],
        "c": 3,
    }


def test_render_pdf_page_draws_a_page_as_an_image(tmp_path):
    write_pdf(tmp_path / "files" / "a.pdf", ["One", "Two"])
    ops = make_ops(tmp_path)
    out, _ = run_root(
        [node("r", "document.render_pdf_page", values={"path": "a.pdf", "page": 2})],
        [
            link("r", "image", "out", "i"),
            link("r", "width", "out", "w"),
            link("r", "height", "out", "h"),
        ],
        [sock("i", "image"), sock("w", "int"), sock("h", "int")],
        tmp_path,
        ops=ops,
    )
    # 8.5 × 11 inches at 150 pixels an inch, as PDFium rounds them.
    assert out["w"] == 1275 and out["h"] in (1650, 1651)
    with Image.open(ops.image_file(out["i"])) as picture:
        assert picture.format == "PNG" and picture.size == (out["w"], out["h"])
        # Black text on white: the page was drawn, not left blank.
        assert picture.convert("L").getextrema() == (0, 255)
    ref, info = asyncio.run(ops.render_pdf_page("a.pdf", 1, 72))
    assert info["width"] == 612 and info["height"] in (792, 793)


def test_a_page_too_big_to_draw_is_refused_before_its_drawn(tmp_path, monkeypatch):
    write_pdf(tmp_path / "files" / "a.pdf", ["One"])
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(Invalid, match="more than JIG draws"):
        asyncio.run(make_ops(tmp_path).render_pdf_page("a.pdf", 1, 150))


def test_the_file_browser_sees_a_pdfs_pages_and_what_it_is(tmp_path):
    write_pdf(tmp_path / "files" / "a.pdf", ["One", "Two"])
    write_pdf(tmp_path / "files" / "s.pdf", ["Shh"], password="pw")
    c = TestClient(
        create_app(paths=Paths.under(tmp_path), settings=SETTINGS, environ={}, log_stderr=False)
    )
    r = c.get("/api/files/pdf/page", params={"path": "a.pdf", "page": 2, "size": 200})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    with Image.open(io.BytesIO(r.content)) as picture:
        # Letter, 200 pixels on its longer side.
        assert picture.size in ((155, 200), (154, 200))
    assert c.get("/api/files/pdf", params={"path": "a.pdf"}).json()["pages"] == 2
    r = c.get("/api/files/pdf/page", params={"path": "s.pdf"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "wrong_passphrase"
    assert c.get("/api/files/pdf/page", params={"path": "a.pdf", "page": 3}).status_code == 400
    assert c.get("/api/files/pdf", params={"path": "gone.pdf"}).status_code == 404


def test_load_file_reads_a_pdf_as_its_text(tmp_path):
    write_pdf(tmp_path / "files" / "a.pdf", ["Alpha", "Beta"])
    out, _ = run_root(
        [node("l", "file.load", values={"file": "a.pdf"})],
        [link("l", "contents", "out", "c"), link("l", "encoding", "out", "e")],
        [sock("c", "string"), sock("e", "string")],
        tmp_path,
    )
    assert out == {"c": "Alpha\n\nBeta", "e": "utf-8"}
    write_pdf(tmp_path / "files" / "s.pdf", ["Shh"], password="pw")
    with pytest.raises(NodeError, match="needs a password"):
        run_root(
            [node("l", "file.load", values={"file": "s.pdf"})],
            [link("l", "contents", "out", "c")],
            [sock("c", "string")],
            tmp_path,
        )


def test_the_pdf_nodes_read_files_so_arent_cached():
    nodes = default_registry().nodes
    for kind in ("document.pdf_info", "document.read_pdf", "document.render_pdf_page"):
        assert not nodes[kind].cache and not nodes[kind].side_effects
