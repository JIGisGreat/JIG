"""What Markdown leaves out of a DOCX or ODT
(docs/nodes/documents/word-documents.md#reading-documents): read from the document for Read
Document's Left Out and the Document Viewer's Edit as Markdown, what Markdown keeps and what a style
gives not counted; and the round trip, the Markdown written back by the Text Editor's Save as
Document (docs/editors/text-editor/files.md#save-as-document)."""

import asyncio
import zipfile
from typing import Any

import docx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt, RGBColor
from helpers import link, make_ops, node, sock
from test_agents import client
from test_document_writing import convert
from test_documents import ODT_NS, make_docx, make_odt
from test_files import run_root

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def with_parts(path, parts: dict[str, str]) -> None:
    """The DOCX at `path` with `parts` added, as Word writes comments and notes beside it."""
    with zipfile.ZipFile(path) as z:
        kept = {n: z.read(n) for n in z.namelist()}
    with zipfile.ZipFile(path, "w") as z:
        for name, data in {**kept, **parts}.items():
            z.writestr(name, data)


def test_a_docx_says_what_markdown_leaves_out_of_it(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    ops = make_ops(tmp_path)
    plain = make_docx(files / "plain.docx")
    # What Markdown keeps, and styles, aren't counted.
    assert asyncio.run(ops.document_left_out("plain.docx")) == []

    d = docx.Document(str(plain))
    centred = d.add_paragraph("Centred, in red")
    centred._p.get_or_add_pPr().append(parse_xml(f'<w:jc {nsdecls("w")} w:val="center"/>'))
    centred.runs[0].font.color.rgb = RGBColor(255, 0, 0)
    d.add_paragraph("Code").add_run("x").font.name = "Courier New"
    big = d.add_paragraph()
    big.add_run("Big").font.size = Pt(20)
    tracked = d.add_paragraph()
    tracked._p.append(
        parse_xml(f'<w:ins {nsdecls("w")} w:id="9" w:author="A"><w:r><w:t>new</w:t></w:r></w:ins>')
    )
    d.save(str(files / "marked.docx"))
    with_parts(
        files / "marked.docx",
        {
            "word/comments.xml": f"<w:comments {W}><w:comment w:id='0'/>"
            "<w:comment w:id='1'/></w:comments>",
            "word/footnotes.xml": f"<w:footnotes {W}><w:footnote w:type='separator' w:id='-1'/>"
            "<w:footnote w:id='1'/></w:footnotes>",
        },
    )
    found = asyncio.run(ops.document_left_out("marked.docx"))
    assert found == [
        {"what": "formatting", "count": 2},
        {"what": "comments", "count": 2},
        {"what": "changes", "count": 1},
        {"what": "notes", "count": 1},
    ]
    for name, said in (("gone.docx", "There's no file"), ("", "No document was given")):
        with pytest.raises(Exception, match=said):
            asyncio.run(ops.document_left_out(name))


def test_a_docx_counts_what_word_writes_again_as_its_style_has_it_and_a_paragraph_once(tmp_path):
    # Word writes a pasted run's font and size even as the style has them, and marks a tracked
    # paragraph's mark apart from its text: neither is more than Word's own Reviewing says.
    files = tmp_path / "files"
    files.mkdir()
    d: Any = docx.Document(str(make_docx(files / "plain.docx")))
    normal = d.styles["Normal"].font
    normal.name, normal.size = "Georgia", Pt(11)
    again = d.add_paragraph().add_run("As the style has it")
    again.font.name, again.font.size = "Georgia", Pt(11)
    p = d.add_paragraph()
    p._p.get_or_add_pPr().append(
        parse_xml(f'<w:rPr {nsdecls("w")}><w:ins w:id="7" w:author="A"/></w:rPr>')
    )
    p._p.append(
        parse_xml(f'<w:ins {nsdecls("w")} w:id="8" w:author="A"><w:r><w:t>new</w:t></w:r></w:ins>')
    )
    d.save(str(files / "again.docx"))
    ops = make_ops(tmp_path)
    assert asyncio.run(ops.document_left_out("again.docx")) == [{"what": "changes", "count": 1}]
    again.font.name = "Arial"
    d.save(str(files / "again.docx"))
    assert asyncio.run(ops.document_left_out("again.docx"))[0] == {"what": "formatting", "count": 1}


def test_an_odt_says_what_markdown_leaves_out_of_it_and_read_document_gives_it(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_odt(files / "notes.odt")
    ops = make_ops(tmp_path)
    assert asyncio.run(ops.document_left_out("notes.odt")) == []
    officeooo = 'xmlns:officeooo="http://openoffice.org/2009/office"'
    content = f"""<?xml version="1.0"?><office:document-content {ODT_NS} {officeooo}>
<office:automatic-styles>
<style:style style:name="P1" style:family="paragraph" style:parent-style-name="Standard">
<style:paragraph-properties fo:text-align="center"/></style:style>
<style:style style:name="P2" style:family="paragraph"><style:text-properties officeooo:rsid="1"/>
</style:style><style:style style:name="T1" style:family="text">
<style:text-properties fo:color="#ff0000"/></style:style>
</office:automatic-styles><office:body><office:text>
<text:p text:style-name="P1">Centred</text:p><text:p text:style-name="P2">Plain</text:p>
<text:p>A <text:span text:style-name="T1">red</text:span> word<office:annotation>
<text:p>A comment</text:p></office:annotation><text:note><text:note-body><text:p>A note</text:p>
</text:note-body></text:note></text:p>
</office:text></office:body></office:document-content>"""
    with zipfile.ZipFile(files / "marked.odt", "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("content.xml", content)
    out, _ = run_root(
        [node("r", "document.read_document", values={"path": "marked.odt"})],
        [link("r", "left_out", "out", "l")],
        [sock("l", "json")],
        tmp_path,
        ops=ops,
    )
    # The comment's and the note's paragraphs aren't formatted, nor is one only marked by
    # LibreOffice for its own use.
    assert out["l"] == [
        {"what": "formatting", "count": 2},
        {"what": "comments", "count": 1},
        {"what": "notes", "count": 1},
    ]
    with pytest.raises(Exception, match="isn't a DOCX or an ODT"):
        (files / "a.rtf").write_text("{\\rtf1 Hi}")
        asyncio.run(ops.document_left_out("a.rtf"))


def test_markdown_converted_from_a_document_names_it_in_its_front_matter(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_docx(files / "my report.docx")
    convert(tmp_path, {"path": "my report.docx", "to": "markdown"})
    text = (files / "my report.md").read_text()
    assert text.startswith("---\ndocument: my report.docx\n---\n\n# Introduction\n")
    convert(tmp_path, {"path": "my report.docx", "to": "markdown", "to_folder": "out: here"})
    text = (files / "out: here" / "my report.md").read_text()
    assert text.startswith('---\ndocument: "../my report.docx"\n---\n')
    # Front matter isn't written back.
    back = convert(tmp_path, {"path": "out: here/my report.md", "to": "docx"})
    assert docx.Document(back).paragraphs[0].text == "Introduction"


def test_markdown_made_from_a_document_is_written_back_in_its_styles(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    d: Any = docx.Document()
    d.styles["Heading 1"].font.name = "Georgia"
    d.sections[0].header.paragraphs[0].text = "Company header"
    d.add_heading("Introduction", 1)
    d.add_paragraph("Old text")
    d.save(str(files / "report.docx"))
    with client(tmp_path) as c:
        made = c.post("/api/documents/convert", json={"path": "report.docx"}).json()["path"]
        md = files / "report.md"
        assert made == str(md)
        md.write_text(md.read_text().replace("Old text", "New text"))
        back = {"path": "report.md", "to": "docx", "template": "report.docx"}
        # Nothing's replaced unless asked.
        r = c.post("/api/documents/convert", json={**back, "name": "report.docx"})
        assert r.status_code >= 400
        assert docx.Document(str(files / "report.docx")).paragraphs[1].text == "Old text"
        r = c.post("/api/documents/convert", json={**back, "name": "report.docx", "replace": True})
        assert r.json()["path"] == str(files / "report.docx")
        r = c.post("/api/documents/convert", json={**back, "name": "report 2.docx"})
        assert r.json()["path"] == str(files / "report 2.docx")
    for name in ("report.docx", "report 2.docx"):
        written: Any = docx.Document(str(files / name))
        assert [p.text for p in written.paragraphs] == ["Introduction", "New text"]
        assert written.paragraphs[0].style.font.name == "Georgia"
        assert written.sections[0].header.paragraphs[0].text == "Company header"
