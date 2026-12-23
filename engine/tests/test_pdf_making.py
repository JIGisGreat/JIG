"""PDFs made through Typst (docs/nodes/documents/pdfs.md#making-pdfs): Markdown laid out on the page
set, with its header and numbers, text Typst would read as markup kept as text, the Typst source
written and made into the same PDF, Typst by hand kept to its folder, Convert Document's PDF,
charts drawn by the renderer (docs/graph/charts.md#in-a-pdf), and the Documents skill that lends
these nodes to agents."""

import io

import pypdf
import pytest
from helpers import link, make_ops, node, sock
from test_documents import make_docx, png
from test_files import run_root

from jig import default_registry, documents, rendering
from jig.calls import NodeError
from jig.documents.to_typst import Page


def text_of(data: bytes | str) -> list[str]:
    """Each page's text, from a PDF's bytes or its path."""
    reader = pypdf.PdfReader(io.BytesIO(data) if isinstance(data, bytes) else data)
    return [" ".join(p.extract_text().split()) for p in reader.pages]


def found(src: str):
    return (png(), src) if src == "red.png" else None


def make(tmp_path, values, ops=None):
    out, _ = run_root(
        [node("m", "document.make_pdf", values=values)],
        [link("m", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    return out["p"]


def test_markup_in_markdowns_text_is_kept_as_text():
    markdown = (
        "# A * b _ c\n\nCosts $5 a < b > c @home [x] ~ a--b // c /* d #e `f` and (see) "
        "[link](https://x.org).\n\n**bold**(not a call) *it*.end\n\n\\- not a list\n\n"
        "1\\. not a list either\n\n= not a heading\n\n- [x] Done\n"
    )
    pages = text_of(documents.write(markdown, "pdf", found))
    assert pages == [
        "A * b _ c Costs $5 a < b > c @home [x] ~ a--b // c /* d #e f and (see) link. "
        "bold(not a call) it.end - not a list 1. not a list either = not a heading • ☑ Done 1"
    ]


def test_a_pdf_is_on_its_page_with_its_header_numbers_title_and_pictures(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    (files / "red.png").write_bytes(png())
    markdown = "# Report\n\n![a red box](red.png)\n\n" + "\n\n".join(["Words " * 80] * 40)
    values = {
        "text": markdown,
        "file": "report.pdf",
        "paper": "letter",
        "margin": 20,
        "header": "Company *confidential*",
        "numbers": "of",
    }
    path = make(tmp_path, values)
    reader = pypdf.PdfReader(path)
    count = len(reader.pages)
    assert count > 1 and reader.metadata and reader.metadata.title == "Report"
    box = reader.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (612, 792)
    pages = text_of(path)
    assert pages[0].startswith("Company *confidential* Report")
    assert pages[0].endswith(f"1 of {count}") and pages[-1].endswith(f"{count} of {count}")
    assert len(reader.pages[0].images) == 1
    plain = make(tmp_path, {"text": "Hi", "file": "plain.pdf", "numbers": "none"})
    assert text_of(plain) == ["Hi"]


def test_the_typst_source_is_written_and_made_into_the_pdf(tmp_path):
    files = tmp_path / "files"
    (files / "art").mkdir(parents=True)
    (files / "art" / "red.png").write_bytes(png())
    ops = make_ops(tmp_path)
    values = {"text": "# Typst\n\n![red](red.png)", "files_from": "art", "paper": "a5"}
    path = make(tmp_path, {**values, "file": "out/report.typ"}, ops)
    source = (files / "out" / "report.typ").read_text()
    assert path.endswith("report.typ") and 'paper: "a5"' in source
    assert 'image("report pictures/picture-1.png", alt: "red")' in source
    assert (files / "out" / "report pictures" / "picture-1.png").read_bytes() == png()
    (files / "out" / "report.typ").unlink()
    with pytest.raises(NodeError, match="picture-1.png is already there"):
        make(tmp_path, {**values, "file": "out/report.typ", "if_exists": "error"}, ops)
    assert not (files / "out" / "report.typ").exists()
    make(tmp_path, {**values, "file": "out/report.typ", "if_exists": "overwrite"}, ops)
    typst = {"text": source, "source": "typst", "file": "out/report.pdf", "files_from": "out"}
    made = make(tmp_path, typst, ops)
    reader = pypdf.PdfReader(made)
    assert text_of(made) == ["Typst 1"] and len(reader.pages[0].images) == 1
    with pytest.raises(NodeError, match="unknown variable: nope at line 3"):
        make(tmp_path, {**typst, "text": "Hi\n\n#nope"})
    # Into a folder that isn't there yet, from what's written there: nothing.
    fresh = make(tmp_path, {"text": "New", "source": "typst", "file": "new/a.pdf"}, ops)
    assert text_of(fresh) == ["New"]
    with pytest.raises(NodeError, match="There's no folder at"):
        make(tmp_path, {**typst, "files_from": "nowhere", "file": "new/b.pdf"})
    with pytest.raises(NodeError, match="escape the project root"):
        make(tmp_path, {**typst, "text": '#image("../art/red.png")'})
    with pytest.raises(NodeError, match="isn't a file Make PDF writes: give it .pdf$"):
        make(tmp_path, {**typst, "file": "out/again.typ"})
    with pytest.raises(NodeError, match=r"give it \.pdf, or \.typ"):
        make(tmp_path, {"text": "x", "file": "notes.docx"})


CHART = '{"title": {"text": "Sales"}, "series": [{"type": "bar", "data": [1, 2]}]}'
CHARTS = (
    f"# Charts\n\n```chart\n{CHART}\n```\n\n- In a list:\n\n  ```chart\n  {{}}\n  ```\n\n"
    '```chart\n"not an object"\n```\n\n```Chart\n{"series": []}\n```\n'
)
SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="605" height="302">'
    b'<rect width="9" height="9"/></svg>'
)


class Drawing:
    """A stand-in for the renderer, drawing each chart as a square, but one it can't."""

    def __init__(self):
        self.asked: list[tuple] = []

    async def draw(self, page, format):
        self.asked.append((page, format))
        return [SVG, b""]

    async def stop(self) -> None:
        pass


def test_charts_are_drawn_by_the_renderer_as_wide_as_the_text(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    ops = make_ops(tmp_path)
    ops.renderer = Drawing()
    ops.chromium.executable = lambda: tmp_path / "chrome"
    jobs = []
    made = ops.passes.make
    ops.passes.make = lambda job: jobs.append(job) or made(job)
    path = make(tmp_path, {"text": CHARTS, "file": "out/report.pdf"}, ops)
    # The top level's objects, once each, at the text's width on A4 with 25 mm margins.
    [(page, format)] = ops.renderer.asked
    assert format == "svg" and (page.width, page.height) == (605, 302)
    assert [len(job["charts"]) for job in jobs] == [2] and jobs[0]["charts"][0]["title"]
    assert page.cookie[1] and ops.passes.find(page.cookie[1]) is None
    [text] = text_of(path)
    # The one drawn is a picture; the one that couldn't be, and those that aren't charts, code.
    assert "Sales" not in text and '"series": []' in text and "not an object" in text
    assert "In a list: {}" in text
    # The source has it as a picture beside it, its title the picture's description.
    make(tmp_path, {"text": CHARTS, "file": "out/report.typ", "paper": "a5"}, ops)
    source = (files / "out" / "report.typ").read_text()
    assert 'image("report pictures/chart-1.svg", width: 100%, alt: "Sales")' in source
    assert (files / "out" / "report pictures" / "chart-1.svg").read_bytes() == SVG
    assert (ops.renderer.asked[-1][0].width, ops.renderer.asked[-1][0].height) == (370, 185)


def test_without_chromium_charts_are_written_as_their_code(tmp_path):
    (tmp_path / "files").mkdir()
    ops = make_ops(tmp_path)
    ops.renderer = Drawing()
    ops.chromium.executable = lambda: None
    [text] = text_of(make(tmp_path, {"text": CHARTS, "file": "report.pdf"}, ops))
    assert '"Sales"' in text and not ops.renderer.asked


def test_charts_chromium_cant_draw_are_written_as_their_code(tmp_path):
    """Chromium installed but failing (the print page doesn't load) writes the code, as
    without it, and the log says why."""
    (tmp_path / "files").mkdir()
    ops = make_ops(tmp_path)

    class Failing(Drawing):
        async def draw(self, page, format):
            self.asked.append((page, format))
            raise rendering.RenderError("The page didn't load")

    ops.renderer = Failing()
    ops.chromium.executable = lambda: tmp_path / "chrome"
    [text] = text_of(make(tmp_path, {"text": CHARTS, "file": "report.pdf"}, ops))
    assert '"Sales"' in text and ops.renderer.asked
    assert any("didn't load" in e["message"] for e in ops.log.entries)


def test_a_package_that_cant_be_downloaded_is_named_and_nothing_written(tmp_path, monkeypatch):
    """A package (`#import "@preview/…"`) is downloaded from Typst's site the first time
    (docs/nodes/documents/pdfs.md#making-pdfs); offline, or behind a proxy that refuses it, the
    error names the package and why, and no PDF is written. The proxy is a port nothing listens on,
    so this never reaches the network."""
    for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    files = tmp_path / "files"
    files.mkdir()
    ops = make_ops(tmp_path)
    text = '#import "@preview/nowhere-jig:0.1.0": *\n\nHi'
    url = "https://packages.typst.org/preview/nowhere-jig-0.1.0.tar.gz"
    with pytest.raises(NodeError) as raised:
        make(tmp_path, {"text": text, "source": "typst", "file": "out.pdf"}, ops)
    said = str(raised.value)
    assert f"Typst couldn't make the PDF: failed to download package ({url}: " in said
    assert "at line 1" in said and "Connect" in said
    assert not (files / "out.pdf").exists()
    assert not list((ops.paths.cache / "typst").rglob("nowhere-jig*"))


def test_convert_document_makes_a_pdf(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    make_docx(files / "report.docx")
    out, _ = run_root(
        [node("c", "document.convert_document", values={"path": "report.docx", "to": "pdf"})],
        [link("c", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
    )
    reader = pypdf.PdfReader(out["p"])
    assert out["p"].endswith("report.pdf") and reader.metadata
    assert reader.metadata.title == "The Report"
    assert text_of(out["p"])[0].startswith("Introduction Plain, bold")


def test_a_page_set_out_of_range_is_kept_in_it():
    data = documents.write("Hi", "pdf", found, page=Page("nope", -5, "", "nope", ""))
    box = pypdf.PdfReader(io.BytesIO(data)).pages[0].mediabox
    assert round(float(box.width)) == 595 and text_of(data) == ["Hi 1"]


def test_make_pdf_writes_a_file_so_isnt_cached():
    spec = default_registry().nodes["document.make_pdf"]
    assert spec.side_effects and not spec.cache


def test_the_documents_skill_lends_the_reading_and_writing_nodes(tmp_path, monkeypatch):
    """The shipped Documents skill (docs/ai/skills/documents-and-data.md#the-documents-skill):
    loading it lends the nodes that read, convert and make documents, a scanned page read as a
    picture of it, and JIG's Assistant has it."""
    import json
    from pathlib import Path

    from PIL import Image
    from test_agents import Model, call, client, make_agent, replied, say, send, wait_run

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    files = tmp_path / "files"
    files.mkdir()
    Image.new("RGB", (200, 280), "white").save(files / "scan.pdf", resolution=72)
    model = Model(
        monkeypatch,
        call("load_skill", name="Documents"),
        call("read_pdf", path="scan.pdf"),
        call("render_pdf_page", path="scan.pdf", page=1, resolution=72),
        call("make_pdf", text="# Agenda\n\n- Budget", file="agenda.pdf"),
        say("Made agenda.pdf."),
    )
    lent = [
        "read_document", "pdf_info", "read_pdf", "render_pdf_page",
        "write_document", "convert_document", "make_pdf",
    ]  # fmt: skip
    with client(tmp_path) as c:
        skill = c.get("/api/skills/documents").json()
        locked = {"read_document", "pdf_info", "read_pdf", "render_pdf_page", "convert_document"}
        assert [t["ref"] for t in skill["tools"]] == [f"document.{n}" for n in lent]
        assert {t["ref"][9:] for t in skill["tools"] if t.get("set") == {"password": ""}} == locked
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:documents" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:documents"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "What does scan.pdf say? Then make an agenda.")["run"]
        wait_run(c, run)
        assert replied(c, chat["id"], run)["messages_list"][-1]["content"] == "Made agenda.pdf."
    assert set(lent) <= set(model.tools(1))
    _, *results = (m["content"] for m in model.sent(4) if m["role"] == "tool")
    results = [json.loads(r) for r in results]
    assert results[0]["Text"] == "" and results[0]["Page Count"] == 1
    assert results[1]["Image"].startswith("image:") and results[1]["Width"] == 200
    assert text_of(results[2]["Path"]) == ["Agenda • Budget 1"]
