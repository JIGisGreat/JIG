"""Documents written from Markdown and converted
(docs/nodes/documents/word-documents.md#writing-documents): Markdown parsed into blocks, DOCX, ODT
and HTML written with their headings, lists, tables, links and pictures and read back the same,
templates' styles kept and their text left out, and Write Document's and Convert Document's
files."""

import io
import zipfile
from typing import Any

import docx
import pytest
from helpers import link, make_ops, node, sock
from odf import style as ostyle
from odf import text as otext
from odf.opendocument import OpenDocumentText
from test_documents import make_docx, png, read
from test_files import run_root
from test_pdfs import write_pdf

from jig import default_registry, documents
from jig.calls import NodeError
from jig.documents.from_markdown import parse_markdown
from jig.documents.markdown import Code, Heading, List, Para, Quote, Rule, Table, render

MARKDOWN = """---
title: The Plan
---
# Head *one*

Some **bold**, *it*, ~~gone~~, `code` and [a **link**](https://x.org).
After break\\
![a red box](red.png)

> A quote

1. First
2. Second
   - Inner
   - Inner two
3. Third

Between.

4. Four
5. Five

- [ ] To do
- [x] Done

| A | B |
|---|---|
| 1 | 2<br>3 |

```python
def f():

    return 1
```

---

End.
"""
READ_BACK = """# Head *one*

Some **bold**, *it*, ~~gone~~, `code` and [a **link**](https://x.org). After break\\
![a red box](picture-1.png)

> A quote

1. First
2. Second
   - Inner
   - Inner two
3. Third

Between.

4. Four
5. Five

- ☐ To do
- ☑ Done

| A | B |
| --- | --- |
| 1 | 2<br>3 |

```{language}
def f():

    return 1
```

---

End.
"""


def found(src: str):
    return (png(), src) if src == "red.png" else None


def test_markdown_is_parsed_into_blocks_with_its_front_matters_title():
    title, blocks = parse_markdown(MARKDOWN + "\n<div><p>From <b>HTML</b></p></div>\n")
    assert title == "The Plan"
    kinds = [type(b) for b in blocks]
    assert kinds == [
        Heading, Para, Quote, List, Para, List, List, Table, Code, Rule, Para, Para,
    ]  # fmt: skip
    numbered = blocks[5]
    assert isinstance(numbered, List) and numbered.ordered and numbered.start == 4
    code = blocks[8]
    assert isinstance(code, Code) and code.language == "python"
    assert render(blocks[-1:]) == "From **HTML**\n"


@pytest.mark.parametrize(("kind", "language"), [("docx", ""), ("odt", ""), ("html", "python")])
def test_a_document_written_is_read_back_as_the_same_markdown(tmp_path, kind, language):
    path = tmp_path / f"plan.{kind}"
    path.write_bytes(documents.write(MARKDOWN, kind, found))
    title, markdown, pictures = read(path, keep=True)
    assert title == "The Plan"
    assert markdown == READ_BACK.format(language=language)
    assert pictures.found[0].data[:4] == b"\x89PNG"


def test_each_list_in_a_docx_is_numbered_from_its_own_start(tmp_path):
    path = tmp_path / "lists.docx"
    path.write_bytes(documents.write("1. a\n2. b\n\nText\n\n3. c\n\nText\n\n1. d\n", "docx", found))
    numbering = docx.Document(str(path)).part.numbering_part.element.xml
    assert numbering.count("<w:num ") >= 3
    assert '<w:start w:val="3"/>' in numbering


def test_a_docx_template_gives_its_styles_and_header_not_its_text(tmp_path):
    template: Any = docx.Document()
    template.styles["Heading 1"].font.name = "Georgia"
    template.sections[0].header.paragraphs[0].text = "Company header"
    template.add_paragraph("The template's own text")
    template.save(str(tmp_path / "house.docx"))
    with (
        zipfile.ZipFile(tmp_path / "house.docx") as source,
        zipfile.ZipFile(tmp_path / "house.dotx", "w") as dotx,
    ):
        for info in source.infolist():
            data = source.read(info)
            if info.filename == "[Content_Types].xml":
                data = data.replace(b"document.main+xml", b"template.main+xml")
            dotx.writestr(info, data)
    for name in ("house.docx", "house.dotx"):
        made: Any = docx.Document(
            io.BytesIO(documents.write("# Hello\n\nBody", "docx", found, tmp_path / name))
        )
        assert [p.text for p in made.paragraphs] == ["Hello", "Body"]
        assert made.paragraphs[0].style.font.name == "Georgia"
        assert made.sections[0].header.paragraphs[0].text == "Company header"
    with pytest.raises(documents.DocumentError, match=r"A template for ODT is a \.odt or \.ott"):
        documents.write("x", "odt", found, tmp_path / "house.docx")


def test_a_docx_template_without_a_page_is_written_on_letter(tmp_path):
    # As a program that writes only the body leaves one.
    bare: Any = docx.Document()
    bare.add_paragraph("Old")
    body = bare.element.body
    body.remove(body.sectPr)
    bare.save(str(tmp_path / "bare.docx"))
    made: Any = docx.Document(
        io.BytesIO(documents.write("# Hello\n\nBody", "docx", found, tmp_path / "bare.docx"))
    )
    assert [p.text for p in made.paragraphs] == ["Hello", "Body"]


def test_an_odt_template_gives_its_styles_not_its_text(tmp_path):
    template: Any = OpenDocumentText()
    heading = ostyle.Style(name="Heading_20_1", displayname="Heading 1", family="paragraph")
    heading.addElement(ostyle.TextProperties(fontname="Georgia"))
    template.styles.addElement(heading)
    template.text.addElement(otext.P(text="The template's own text"))
    template.save(str(tmp_path / "house.ott"))
    data = documents.write("# Hello\n\nBody", "odt", found, tmp_path / "house.ott")
    with zipfile.ZipFile(io.BytesIO(data)) as made:
        content, styles = made.read("content.xml"), made.read("styles.xml")
        assert made.read("mimetype") == b"application/vnd.oasis.opendocument.text"
    assert b"own text" not in content and b"Hello" in content
    assert styles.count(b'style:name="Heading_20_1"') == 1 and b"Georgia" in styles


def test_an_html_page_stands_alone_and_keeps_out_scripts_links(tmp_path):
    markdown = (
        "[bad](javascript:alert(1)) [good](https://x.org) ![web](https://x.org/a.png) "
        "![here](red.png) ![gone](gone.png) <script>alert(1)</script>"
    )
    page = documents.write(markdown, "html", found).decode()
    assert 'href="javascript' not in page and '<a href="https://x.org">good</a>' in page
    assert '<img src="https://x.org/a.png" alt="web">' in page
    assert 'src="data:image/png;base64,' in page and "gone" in page and '<img src="gone' not in page
    assert "<script>" not in page
    (tmp_path / "look.html").write_text("<style>body { font-family: Georgia }</style><p>Text</p>")
    styled = documents.write("Hi", "html", found, tmp_path / "look.html").decode()
    assert "font-family: Georgia" in styled and "system-ui" not in styled and ">Text<" not in styled


def write_node(tmp_path, values, ops=None):
    out, _ = run_root(
        [node("w", "document.write_document", values=values)],
        [link("w", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    return out["p"]


def test_write_document_finds_pictures_by_path_and_reference(tmp_path):
    files = tmp_path / "files"
    (files / "art").mkdir(parents=True)
    (files / "art" / "red.png").write_bytes(png())
    ops = make_ops(tmp_path)
    ref = ops.keep_image(png("blue"), "blue.png")
    markdown = f"# Pictures\n\n![red](red.png) ![blue]({ref})"
    path = write_node(
        tmp_path,
        {"markdown": markdown, "file": "out/pictures.odt", "pictures": "art"},
        ops,
    )
    assert path == str(files / "out" / "pictures.odt")
    _, back, pictures = read(files / "out" / "pictures.odt", keep=True)
    assert back == "# Pictures\n\n![red](picture-1.png) ![blue](picture-2.png)\n"
    assert [p.data for p in pictures.found] == [png(), png("blue")]
    with pytest.raises(NodeError, match="isn't a document Write Document writes"):
        write_node(tmp_path, {"markdown": "x", "file": "notes.txt"})
    with pytest.raises(NodeError, match="If Exists is Error"):
        write_node(tmp_path, {"markdown": "x", "file": "out/pictures.odt", "if_exists": "error"})


def convert(tmp_path, values, ops=None):
    out, _ = run_root(
        [node("c", "document.convert_document", values=values)],
        [link("c", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    return out["p"]


def test_convert_document_to_markdown_saves_its_pictures_beside_it(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_docx(files / "my report.docx")
    path = convert(tmp_path, {"path": "my report.docx", "to": "markdown"})
    assert path == str(files / "my report.md")
    text = (files / "my report.md").read_text()
    assert "![](<my report pictures/picture-1.png>)" in text
    assert (files / "my report pictures" / "picture-1.png").read_bytes() == png()
    # A picture already there is kept, and nothing written, unless If Exists is Overwrite.
    (files / "my report.md").unlink()
    (files / "my report pictures" / "picture-1.png").write_bytes(b"mine")
    with pytest.raises(NodeError, match="picture-1.png is already there"):
        convert(tmp_path, {"path": "my report.docx", "to": "markdown"})
    assert not (files / "my report.md").exists()
    assert (files / "my report pictures" / "picture-1.png").read_bytes() == b"mine"
    convert(tmp_path, {"path": "my report.docx", "to": "markdown", "if_exists": "overwrite"})
    assert (files / "my report pictures" / "picture-1.png").read_bytes() == png()
    odt = convert(tmp_path, {"path": "my report.docx", "to": "odt", "to_folder": "out"})
    _, back, pictures = read(files / "out" / "my report.odt", keep=True)
    assert odt.endswith("my report.odt") and back.startswith("# Introduction\n")
    assert pictures.found[0].data == png()


def test_convert_document_reads_text_and_pdfs_as_paragraphs_and_never_writes_over_its_source(
    tmp_path,
):
    files = tmp_path / "files"
    write_pdf(files / "a.pdf", ["Alpha", "Beta"], metadata={"/Title": "Greek"})
    (files / "notes.txt").write_text("* not a list\n\nSecond")
    convert(tmp_path, {"path": "a.pdf", "to": "html"})
    page = (files / "a.html").read_text()
    assert "<title>Greek</title>" in page and "<p>Alpha</p>\n<p>Beta</p>" in page
    convert(tmp_path, {"path": "notes.txt", "to": "html", "name": "notes"})
    assert "<p>* not a list</p>" in (files / "notes.html").read_text()
    with pytest.raises(NodeError, match="would write over it"):
        convert(tmp_path, {"path": "notes.html", "to": "html", "if_exists": "overwrite"})
    with pytest.raises(NodeError, match="isn't a document Convert Document reads"):
        (files / "old.doc").write_bytes(b"x")
        convert(tmp_path, {"path": "old.doc"})


def test_writing_nodes_write_files_so_arent_cached():
    for name in ("document.write_document", "document.convert_document"):
        spec = default_registry().nodes[name]
        assert spec.side_effects and not spec.cache
