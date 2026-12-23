"""A screenplay's PDF (docs/nodes/documents/pdfs.md#making-pdfs): Make PDF From Fountain, its pages
as `fountain_pages` pages them, on Letter or A4, in Courier Prime; and Read Document and Convert
Document reading a `.fountain`."""

import asyncio
import io
import re
from pathlib import Path

import pypdf
import pytest
from helpers import link, make_ops, node, sock
from test_files import run_root

from jig.documents.fountain_pages import PAPERS, screenplay
from jig.documents.fountain_pdf import screenplay_pdf, screenplay_source
from jig.documents.to_typst import Page, jigs_fonts
from jig.operations.errors import Invalid

SCRIPT = """Title: _Brick & Steel_
Credit: Written by
Author: Stu Maschwitz
Draft date: 1/27/2012
Contact: Next Level Productions

EXT. BRICK'S PATIO - DAY

A gorgeous day.  The sun is shining.

STEEL
(beer raised)
To retirement.
"""
LONG = SCRIPT + "\n\n".join(f"Action {i}." for i in range(200))


def placed(data: bytes, page: int) -> dict[str, tuple[float, float]]:
    """Each run of text on a page and where it starts, in points from the top left."""
    reader = pypdf.PdfReader(io.BytesIO(data))
    height = float(reader.pages[page].mediabox.height)
    out: dict[str, tuple[float, float]] = {}

    def seen(text, cm, tm, *_):
        if text.strip():
            out[text.strip()] = (
                round(cm[4] + tm[4], 1),
                round(height - cm[5] - tm[5], 1),
            )

    reader.pages[page].extract_text(visitor_text=seen)
    return out


def make(tmp_path, values):
    out, _ = run_root(
        [node("m", "document.make_pdf", values={"source": "fountain", **values})],
        [link("m", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
    )
    return out["p"]


def test_courier_prime_is_found():
    assert [f.name for f in jigs_fonts()] == ["courier-prime"]


def test_a_script_is_made_on_letter_its_pieces_at_their_columns(tmp_path):
    path = make(tmp_path, {"text": LONG, "file": "brick.pdf"})
    data = Path(path).read_bytes()
    reader = pypdf.PdfReader(path)
    assert reader.metadata and reader.metadata.title == "Brick & Steel"
    box = reader.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (612, 792)
    assert len(reader.pages) == 1 + screenplay(LONG).pages[-1].number
    fonts = set(re.findall(rb"/BaseFont\s*/[A-Z]{6}\+([\w-]+)", data))
    assert fonts == {b"CourierPrime-Regular", b"CourierPrime-Bold"}
    first = placed(data, 1)
    # 1.5 inches in, an inch down, a character 7.2 points wide and a line 12 high; the
    # baseline is a line's ascent below its top.
    heading, name = first["EXT. BRICK'S PATIO - DAY"], first["STEEL"]
    assert heading[0] == 108 and name[0] == round(108 + 22 * 7.2, 1)
    assert name[1] - heading[1] == 4 * 12
    assert first["A gorgeous day.  The sun is shining."][0] == 108  # its spaces kept
    assert "2." not in first and "2." in placed(data, 2)


def test_number_scenes_puts_each_scenes_number_in_both_margins(tmp_path):
    plain = placed(Path(make(tmp_path, {"text": SCRIPT, "file": "a.pdf"})).read_bytes(), 1)
    assert "1" not in plain
    path = make(tmp_path, {"text": SCRIPT, "file": "b.pdf", "number_scenes": True})
    numbered = placed(Path(path).read_bytes(), 1)
    # pypdf keeps the last of two runs of the same text: the right margin's.
    assert numbered["1"][0] == round(108 + 62 * 7.2, 1)
    assert numbered["EXT. BRICK'S PATIO - DAY"][1] == numbered["1"][1]


def test_on_a4_a_page_holds_59_lines():
    data = screenplay_pdf(LONG, "a4")
    reader = pypdf.PdfReader(io.BytesIO(data))
    box = reader.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (595, 842)
    pages = screenplay(LONG, PAPERS["a4"]).pages
    assert max(len(p.lines) for p in pages) == 59 and len(reader.pages) == 1 + len(pages)
    assert len(pages) < len(screenplay(LONG).pages)


def test_the_title_page_in_its_three_places():
    source = screenplay_source(screenplay(SCRIPT), "letter")
    # Centred in the text's width, 22 lines down.
    assert re.search(
        r'#in-box\(108, 264, 432, \w+, \[#underline\(text\("Brick & Steel"\)\)\]\)', source
    )
    title = placed(screenplay_pdf(SCRIPT), 0)
    assert title["Next Level Productions"][0] == 108
    assert title["Next Level Productions"][1] == title["1/27/2012"][1]
    assert title["1/27/2012"][0] == round(540 - 9 * 7.2, 1)  # it ends at the text's right edge


def test_a_script_without_a_title_page_starts_on_page_one():
    reader = pypdf.PdfReader(io.BytesIO(screenplay_pdf("INT. HOUSE - DAY\n\nQuiet.\n")))
    assert len(reader.pages) == 1 and not (reader.metadata or {}).get("/Title")


def test_only_letter_and_a4_and_only_a_pdf(tmp_path):
    ops = make_ops(tmp_path)
    with pytest.raises(Invalid, match="Letter or A4"):
        asyncio.run(ops.make_pdf(SCRIPT, "a.pdf", "fountain", page=Page("legal")))
    with pytest.raises(Invalid, match="give it .pdf"):
        asyncio.run(ops.make_pdf(SCRIPT, "a.typ", "fountain"))


def test_read_and_convert_document_read_a_fountain(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "brick.fountain").write_text(SCRIPT)
    found = asyncio.run(ops.read_document("brick.fountain"))
    assert found["format"] == "fountain" and found["markdown"] == SCRIPT
    pdf = asyncio.run(ops.convert_document("brick.fountain", "pdf"))
    reader = pypdf.PdfReader(pdf)
    assert pdf.name == "brick.pdf" and len(reader.pages) == 2
    assert float(reader.pages[0].mediabox.height) == 792
    assert "STEEL" in placed(pdf.read_bytes(), 1)
    markdown = asyncio.run(ops.convert_document("brick.fountain", "markdown"))
    assert markdown.read_text() == SCRIPT
