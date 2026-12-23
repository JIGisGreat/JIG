"""Documents read as Markdown (docs/nodes/documents/word-documents.md#reading-documents): the
Markdown written, DOCX, ODT, RTF, HTML and EPUB read with their headings, lists, tables, links and
pictures, Read Document's outputs, and Load File reading a document as its Markdown."""

import asyncio
import io
import zipfile

import docx
import pytest
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from ebooklib import epub
from helpers import link, make_ops, node, sock
from PIL import Image
from test_files import run_root
from test_pdfs import write_pdf

from jig import default_registry, documents
from jig.calls import NodeError
from jig.documents.markdown import Block, Item, Para, Pictures, Span, Table, inline, nest, render


def png(colour: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 3), colour).save(out, "PNG")
    return out.getvalue()


def read(path, keep: bool = False) -> tuple[str, str, Pictures]:
    pictures = Pictures(keep)
    title, markdown = documents.read(path, pictures)
    return title, markdown, pictures


def test_spans_are_written_as_markdown_marks_around_words():
    spans = [
        Span("Some "),
        Span("bold ", bold=True),
        Span("and both", bold=True, italic=True),
        Span(", "),
        Span("a link", link="https://x.org/a b"),
        Span(" with 2*3 and snake_case [x] "),
        Span("a`b", code=True),
    ]
    assert inline(spans) == (
        "Some **bold *and both***, [a link](<https://x.org/a b>) with 2\\*3 and snake_case "
        "\\[x\\] ``a`b``"
    )
    odd = [Span("a", link="https://x.org/<y>"), Span(" b", link="c\nd\\e")]
    assert inline(odd) == "[a](<https://x.org/\\<y\\>>) [b](c%0Ad\\\\e)"


def test_a_pictures_name_keeps_only_an_extension():
    pictures = Pictures()
    names = [
        pictures.add(b"", src).raw
        for src in ("a.JPEG", "b.svg?x=1", "media/a.b\\..\\..\\x", "none", "c.toolongext")
    ]
    assert names == [f"![](picture-{n})" for n in ("1.jpg", "2.svg", "3.png", "4.png", "5.png")]


def test_word_processors_flat_list_items_are_nested_as_lists():
    def item(depth, text, ordered=False):
        return Item(depth, ordered, [Para([Span(text)])])

    entries: list[Block | Item] = [
        item(0, "One"), item(1, "One a", True), item(1, "One b", True), item(0, "Two"),
        Para([Span("1. Not a list")]),
        Table([[[Span("A")], [Span("B|C")]], [[Span("1")]]]),
    ]  # fmt: skip
    blocks = nest(entries)
    assert render(blocks) == (
        "- One\n  1. One a\n  2. One b\n- Two\n\n1\\. Not a list\n\n"
        "| A | B\\|C |\n| --- | --- |\n| 1 |  |\n"
    )


def make_docx(path):
    d = docx.Document()
    d.core_properties.title = "The Report"
    d.add_heading("Introduction", 1)
    p = d.add_paragraph("Plain, ")
    p.add_run("bold").bold = True
    p.add_run(", ")
    p.add_run("struck").font.strike = True
    p.add_run(" and a ")
    rid = d.part.relate_to("https://example.com/", RT.HYPERLINK, is_external=True)
    run = "<w:r><w:t>link</w:t></w:r>"
    p._p.append(parse_xml(f'<w:hyperlink {nsdecls("w", "r")} r:id="{rid}">{run}</w:hyperlink>'))
    d.add_paragraph("A bullet", style="List Bullet")
    d.add_paragraph("Deeper", style="List Bullet 2")
    d.add_paragraph("Numbered", style="List Number")
    # A list item as LibreOffice writes one: a numbering of its own, not a list style.
    own = d.add_paragraph("By numbering")
    num = d.styles["List Number"].element.xpath("./w:pPr/w:numPr/w:numId/@w:val")[0]
    own._p.get_or_add_pPr().append(
        parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="0"/><w:numId w:val="{num}"/></w:numPr>')
    )
    d.add_paragraph("Wise words", style="Quote")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Name", "Size"
    t.cell(1, 0).merge(t.cell(1, 1)).text = "Both"
    d.add_picture(io.BytesIO(png()))
    d.add_heading("Ending", 2)
    d.save(str(path))
    return path


def test_a_docx_is_read_with_its_headings_lists_tables_links_and_pictures(tmp_path):
    title, markdown, pictures = read(make_docx(tmp_path / "report.docx"), keep=True)
    assert title == "The Report"
    assert markdown == (
        "# Introduction\n\n"
        "Plain, **bold**, ~~struck~~ and a [link](https://example.com/)\n\n"
        "- A bullet\n  - Deeper\n\n"
        "1. Numbered\n2. By numbering\n\n"
        "> Wise words\n\n"
        "| Name | Size |\n| --- | --- |\n| Both |  |\n\n"
        "![](picture-1.png)\n\n"
        "## Ending\n"
    )
    assert [(p.name, p.data) for p in pictures.found] == [("picture-1.png", png())]


def test_a_docx_runs_marks_are_read_as_word_reads_its_toggles(tmp_path):
    d = docx.Document()
    p = d.add_paragraph()
    for props, text in (
        ('<w:b w:val="0"/><w:i w:val="false"/>', "off "), ('<w:b w:val="1"/><w:i/>', "on"),
        ("", " and "), ("<w:dstrike/>", "twice struck"), ("", " in "),
        ('<w:rFonts w:ascii="Courier New"/>', "mono"),
    ):  # fmt: skip
        run = f'<w:rPr>{props}</w:rPr><w:t xml:space="preserve">{text}</w:t>'
        p._p.append(parse_xml(f"<w:r {nsdecls('w')}>{run}</w:r>"))
    d.save(str(tmp_path / "marks.docx"))
    _, markdown, _ = read(tmp_path / "marks.docx")
    assert markdown == "off ***on*** and ~~twice struck~~ in `mono`\n"


ODT_NS = " ".join(
    f'xmlns:{k}="urn:oasis:names:tc:opendocument:xmlns:{v}"'
    for k, v in {
        "office": "office:1.0", "style": "style:1.0", "text": "text:1.0", "table": "table:1.0",
        "draw": "drawing:1.0", "fo": "xsl-fo-compatible:1.0", "svg": "svg-compatible:1.0",
        "meta": "meta:1.0",
    }.items()
) + ' xmlns:xlink="http://www.w3.org/1999/xlink"' \
    ' xmlns:dc="http://purl.org/dc/elements/1.1/"'  # fmt: skip


def make_odt(path):
    content = f"""<?xml version="1.0"?><office:document-content {ODT_NS}><office:automatic-styles>
<style:style style:name="T1" style:family="text">
<style:text-properties fo:font-weight="bold"/></style:style>
<style:style style:name="T2" style:family="text" style:parent-style-name="Source_20_Text"/>
<text:list-style style:name="L1"><text:list-level-style-number text:level="1"/>
<text:list-level-style-bullet text:level="2"/></text:list-style>
</office:automatic-styles><office:body><office:text>
<text:h text:outline-level="1">Overview</text:h>
<text:p>Hello<text:s text:c="3"/>there, <text:span text:style-name="T1">bold</text:span>,
<text:span text:style-name="T2">code</text:span> and <text:a
xlink:href="https://x.org">a link</text:a><text:line-break/>next line</text:p>
<text:list text:style-name="L1"><text:list-item><text:p>One</text:p><text:list><text:list-item>
<text:p>Inside</text:p></text:list-item></text:list></text:list-item><text:list-item><text:p>Two</text:p>
</text:list-item></text:list>
<text:p text:style-name="Quotations">Quoted</text:p>
<table:table><table:table-row><table:table-cell><text:p>A</text:p></table:table-cell>
<table:table-cell><text:p>B</text:p></table:table-cell>
<table:table-cell table:number-columns-repeated="1000"/>
</table:table-row><table:table-row><table:table-cell><text:p>1</text:p></table:table-cell>
<table:table-cell><text:p>2</text:p></table:table-cell></table:table-row></table:table>
<text:p><draw:frame><draw:image xlink:href="Pictures/a.png"/><svg:desc>A dot</svg:desc>
</draw:frame></text:p>
</office:text></office:body></office:document-content>"""
    styles = f"""<?xml version="1.0"?><office:document-styles {ODT_NS}><office:styles>
<style:style style:name="Source_20_Text" style:family="text">
<style:text-properties style:font-name="Liberation Mono"/></style:style>
</office:styles></office:document-styles>"""
    meta = f"""<?xml version="1.0"?><office:document-meta {ODT_NS}><office:meta>
<dc:title>Notes</dc:title></office:meta></office:document-meta>"""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        for name, data in (("content.xml", content), ("styles.xml", styles), ("meta.xml", meta)):
            z.writestr(name, data)
        z.writestr("Pictures/a.png", png("blue"))
    return path


def test_an_odt_is_read_with_its_styles_lists_tables_and_pictures(tmp_path):
    title, markdown, pictures = read(make_odt(tmp_path / "notes.odt"), keep=True)
    assert title == "Notes"
    assert markdown == (
        "# Overview\n\n"
        "Hello there, **bold**, `code` and [a link](https://x.org)\\\nnext line\n\n"
        "1. One\n   - Inside\n2. Two\n\n"
        "> Quoted\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
        "![A dot](picture-1.png)\n"
    )
    assert pictures.found[0].data == png("blue")


def make_rtf(path):
    hexed = png("green").hex()
    path.write_bytes(
        b"{\\rtf1\\ansi\\ansicpg1252\\deff0"
        b"{\\fonttbl{\\f0\\froman Times New Roman;}{\\f1\\fmodern Courier New;}}"
        b"{\\stylesheet{\\s0 Normal;}{\\s1\\outlinelevel0 heading 1;}{\\s2 heading 2;}}"
        b"{\\*\\listtable{\\list\\listtemplateid1"
        b"{\\listlevel\\levelnfc23{\\leveltext\\'01\\u-3913 ?;}}"
        b"{\\listlevel\\levelnfc0{\\leveltext\\'02\\'01.;}}\\listid7}}"
        b"{\\*\\listoverridetable{\\listoverride\\listid7\\listoverridecount0\\ls1}}"
        b"{\\info{\\title An RTF}{\\author Someone}}\n"
        b"\\pard\\s1 Getting {\\b started}\\par\n"
        b"\\pard Caf\\'e9 \\u8220?quoted\\u8221? \\u-10179?\\u-8704? {\\i italic} {\\strike gone} "
        b'{\\f1 mono} and {\\field{\\*\\fldinst HYPERLINK "https://x.org"}{\\fldrslt here}}'
        b"\\line next\\par\n"
        b"{\\listtext\\'b7\\tab}\\pard\\ls1\\ilvl0 Bullet\\par\n"
        b"{\\listtext 1.\\tab}\\pard\\ls1\\ilvl1 Numbered\\par\n"
        b"\\pard\\s2 Table\\par\n"
        b"\\trowd\\cellx1000\\cellx2000\\pard\\intbl A\\cell B\\cell\\row"
        b"\\trowd\\pard\\intbl 1\\cell 2\\cell\\row\n"
        b"\\pard{\\*\\shppict{\\pict\\pngblip\\picw4\\pich3 " + hexed.encode() + b"}}"
        b"{\\nonshppict{\\pict\\wmetafile8 0102}}\\par\n"
        b"{\\header Not text}}"
    )
    return path


def test_an_rtf_is_read_with_its_code_pages_unicode_lists_tables_and_pictures(tmp_path):
    title, markdown, pictures = read(make_rtf(tmp_path / "a.rtf"), keep=True)
    assert title == "An RTF"
    assert markdown == (
        "# Getting started\n\n"
        "Café “quoted” 😀 *italic* ~~gone~~ `mono` and [here](https://x.org)\\\nnext\n\n"
        "- Bullet\n  1. Numbered\n\n"
        "## Table\n\n"
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
        "![](picture-1.png)\n"
    )
    assert pictures.found[0].data == png("green")


def test_an_html_pages_pictures_are_found_beside_it_and_no_further(tmp_path):
    (tmp_path / "site" / "img").mkdir(parents=True)
    (tmp_path / "site" / "img" / "a.png").write_bytes(png())
    (tmp_path / "secret.png").write_bytes(png("black"))
    page = tmp_path / "site" / "page.html"
    page.write_text(
        "<html><head><title>A  Page</title><style>p{}</style></head><body><nav>Menu</nav>"
        "<h2>Pictures</h2><p><img src='img/a.png' alt='Red'> <img src='../secret.png' alt='No'>"
        "<img src='https://x.org/b.png' alt='Far'></p><ol start='3'><li>Three</li></ol>"
        "<pre class='language-py'><code>print(1)</code></pre><script>x()</script></body></html>"
    )
    title, markdown, pictures = read(page, keep=True)
    assert title == "A Page"
    assert markdown == (
        "Menu\n\n## Pictures\n\n"
        "![Red](picture-1.png) ![No](../secret.png)![Far](https://x.org/b.png)\n\n"
        "3. Three\n\n```py\nprint(1)\n```\n"
    )
    assert [p.data for p in pictures.found] == [png()]


def test_an_epub_is_read_in_its_spines_order_with_its_pictures(tmp_path):
    book = epub.EpubBook()
    book.set_identifier("id1")
    book.set_title("A Book")
    book.add_item(
        epub.EpubItem(uid="pic", file_name="images/dot.png", media_type="image/png", content=png())
    )
    chapters = []
    for i, body in enumerate(
        ["<h1>One</h1><p>First.</p>", "<h1>Two</h1><p><img src='../images/dot.png' alt='Dot'/></p>"]
    ):
        chapter = epub.EpubHtml(title=f"C{i}", file_name=f"text/c{i}.xhtml", content=body)
        book.add_item(chapter)
        chapters.append(chapter)
    book.toc = chapters
    book.add_item(epub.EpubNav())
    book.spine = list(reversed(chapters))
    epub.write_epub(str(tmp_path / "b.epub"), book)
    title, markdown, pictures = read(tmp_path / "b.epub", keep=True)
    assert title == "A Book"
    assert markdown == "# Two\n\n![Dot](picture-1.png)\n\n# One\n\nFirst.\n"
    assert pictures.found[0].data == png()


def test_read_document_gives_markdown_title_format_and_pictures(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_docx(files / "report.docx")
    ops = make_ops(tmp_path)
    out, _ = run_root(
        [node("r", "document.read_document", values={"path": "report.docx"})],
        [
            link("r", "markdown", "out", "m"),
            link("r", "title", "out", "t"),
            link("r", "format", "out", "f"),
            link("r", "pictures", "out", "p"),
            link("r", "names", "out", "n"),
        ],
        [
            sock("m", "string"),
            sock("t", "string"),
            sock("f", "string"),
            sock("p", "image"),
            sock("n", "json"),
        ],
        tmp_path,
        ops=ops,
    )
    assert out["m"].startswith("# Introduction\n") and out["t"] == "The Report"
    assert out["f"] == "docx" and out["n"] == ["picture-1.png"]
    assert ops.image_file(out["p"][0]).read_bytes() == png()


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("notes.md", "# Notes\n\nAs *it* is.\n", ("# Notes\n\nAs *it* is.\n", "Notes", "markdown")),
        ("a.txt", "Just text", ("Just text", "", "text")),
    ],
)
def test_markdown_and_text_are_read_as_they_are(tmp_path, name, data, expected):
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / name).write_text(data)
    found = asyncio.run(make_ops(tmp_path).read_document(name))
    assert (found["markdown"], found["title"], found["format"]) == expected


def test_read_document_reads_a_pdfs_text_and_says_what_it_cant_read(tmp_path):
    files = tmp_path / "files"
    write_pdf(files / "a.pdf", ["Alpha", "Beta"], password="pw", metadata={"/Title": "Greek"})
    ops = make_ops(tmp_path)
    found = asyncio.run(ops.read_document("a.pdf", "pw"))
    assert (found["markdown"], found["title"], found["format"]) == ("Alpha\n\nBeta", "Greek", "pdf")
    (files / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    (files / "bad.docx").write_bytes(b"not a zip")
    (files / "bad.rtf").write_text("plain")
    for name, said in (
        ("old.doc", "isn't a document Read Document reads"),
        ("bad.docx", "isn't a DOCX JIG can read"),
        ("bad.rtf", "isn't an RTF JIG can read"),
        ("gone.odt", "There's no file"),
    ):
        with pytest.raises(Exception, match=said):
            asyncio.run(ops.read_document(name))


def test_load_file_reads_a_document_as_its_markdown(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_odt(files / "notes.odt")
    out, _ = run_root(
        [node("l", "file.load", values={"file": "notes.odt"})],
        [link("l", "contents", "out", "c")],
        [sock("c", "string")],
        tmp_path,
    )
    assert out["c"].startswith("# Overview\n\nHello there")
    (files / "bad.epub").write_bytes(b"nope")
    with pytest.raises(NodeError, match="isn't an EPUB"):
        run_root(
            [node("l", "file.load", values={"file": "bad.epub"})],
            [link("l", "contents", "out", "c")],
            [sock("c", "string")],
            tmp_path,
        )


def test_read_document_reads_files_so_isnt_cached_and_writes_nothing():
    spec = default_registry().nodes["document.read_document"]
    assert not spec.cache and not spec.side_effects


def test_a_document_is_shown_as_convert_document_writes_it_as_html(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_docx(files / "report.docx")
    make_odt(files / "notes.odt")
    write_pdf(files / "a.pdf", ["Alpha"])
    ops = make_ops(tmp_path)
    before = sorted(p.name for p in files.iterdir())
    shown = asyncio.run(ops.document_html("report.docx"))
    assert (shown["title"], shown["format"]) == ("The Report", "docx")
    page = shown["html"]
    assert "<h1>Introduction</h1>" in page and '<a href="https://example.com/">link</a>' in page
    assert '<img src="data:image/png;base64,' in page and "<blockquote>" in page
    assert asyncio.run(ops.document_html("notes.odt"))["format"] == "odt"
    assert sorted(p.name for p in files.iterdir()) == before
    for name, said in (
        ("a.pdf", "isn't a document the Document Viewer shows"),
        ("gone.docx", "There's no file"),
        ("", "No document was given"),
    ):
        with pytest.raises(Exception, match=said):
            asyncio.run(ops.document_html(name))
