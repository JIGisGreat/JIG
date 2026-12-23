"""Write Document, Convert Document and Make PDF."""

from typing import Any

from ...documents.to_typst import Page
from ...node import Input, Node, Output, Panel, node
from ..common import FILE, FOLDER, RELATIVE, if_exists_inputs, join, saved
from .pdf import password_input

TEMPLATE = (
    "A document whose styles, page, headers and footers it's written in, its own text left out: "
    "a DOCX or DOTX for DOCX, an ODT or OTT for ODT, and for HTML a page whose style it takes. "
    f"Empty: JIG's plain styles. {RELATIVE}"
)
CONVERTS = [
    ("docx", "DOCX"),
    ("odt", "ODT"),
    ("html", "HTML"),
    ("pdf", "PDF"),
    ("markdown", "Markdown"),
]
PAPERS = [("a4", "A4"), ("letter", "Letter"), ("legal", "Legal"), ("a5", "A5"), ("a3", "A3")]
NUMBERS = [("none", "None"), ("number", "1"), ("of", "1 of 9")]
FROM_MARKDOWN = ("source", "markdown")
SCRIPT_PAPERS = [("letter", "Letter"), ("a4", "A4")]


@node(
    "document.write_document",
    label="Write Document",
    category="Document",
    side_effects="Writes a file",
    icon="lucide:file-pen-line",
    search=("docx", "word", "odt", "libreoffice", "html", "markdown", "export", "save"),
)
class WriteDocument(Node):
    """Write Markdown as a DOCX (Word), ODT (LibreOffice) or HTML file, by the file's extension,
    its headings, lists, quotes, code, tables, links and pictures kept, in a template's styles
    if one is given. A picture's address is a path, relative to Pictures, or an image reference
    (image:<id>); one on the web is kept in HTML and its description written in the others. An
    HTML page stands alone, its pictures in it. Outputs the file written: its path, folder and
    name."""

    markdown = Input(str, multiline=True, description="The text to write, as Markdown")
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="document.docx",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension, .docx, .odt or .html, says what's written",
    )
    template = Input(str, subtype="file_path", description=TEMPLATE)
    pictures = Input(
        str,
        subtype="dir_path",
        name="Pictures From",
        description=f"Where pictures' relative paths start. Empty: the folder it's written to. "
        f"{RELATIVE}",
    )
    title = Input(
        str,
        description="Its title, in its properties. Empty: the front matter's, else the first "
        "heading",
    )
    if_exists, delimiter, padding = if_exists_inputs("overwrite")
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        markdown: str,
        folder: str,
        file: str,
        template: str,
        pictures: str,
        title: str,
        **replacing: Any,
    ) -> dict:
        path = await self.ctx.ops.write_document(
            markdown,
            join(self.ctx, folder, file),
            template,
            pictures,
            title,
            cause=self.ctx.cause,
            **replacing,
        )
        return saved(path)


@node(
    "document.convert_document",
    label="Convert Document",
    category="Document",
    side_effects="Writes a file",
    icon="lucide:file-symlink",
    search=("docx", "word", "odt", "rtf", "html", "epub", "pdf", "markdown", "export", "format"),
)
class ConvertDocument(Node):
    """Convert a document to DOCX, ODT, HTML, PDF or Markdown: whatever Read Document reads
    (DOCX, ODT, RTF, HTML, EPUB, PDF, Markdown, Fountain or text), its headings, lists, quotes,
    code, tables, links and pictures kept. A PDF is made as Make PDF makes one, on A4 with page
    numbers, and a Fountain script's as its pages are printed, on Letter. Markdown's pictures
    are saved in a folder beside it named for it (report pictures). The original is left as it
    is. Outputs the new file's path."""

    path = Input(str, subtype="file_path", description=f"The document to convert. {RELATIVE}")
    to = Input("enum", options=CONVERTS, default="docx", description="What to write it as")
    to_folder = Input(
        str, subtype="dir_path", description=f"Where to put it. Empty: the same folder. {RELATIVE}"
    )
    name = Input(
        str,
        description="Its name, the extension added if it hasn't it. Empty: the document's name "
        "with the new extension",
    )
    template = Input(
        str,
        subtype="file_path",
        description=TEMPLATE,
        usage_by_menu=("to", ["docx", "odt", "html"]),
    )
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    converted = Output(str, id="path", name="Path")

    async def run(
        self,
        path: str,
        to: str,
        to_folder: str,
        name: str,
        template: str,
        password: str,
        **replacing: Any,
    ) -> dict:
        target = await self.ctx.ops.convert_document(
            path, to, to_folder, name, template, password, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


@node(
    "document.make_pdf",
    label="Make PDF",
    category="Document",
    side_effects="Writes a file",
    icon="lucide:file-output",
    search=("pdf", "typst", "markdown", "print", "export", "report"),
    panels=(Panel("page", "Page"),),
)
class MakePDF(Node):
    """Make a PDF from Markdown, its headings, lists, quotes, code, tables, links and pictures
    laid out by Typst in the theme's fonts, on the page size, margins, header and page numbers
    set; from Typst's own markup, for full control; or from a screenplay in Fountain, its pages
    as printed, in Courier Prime on Letter or A4. A picture's address is a path, relative to
    Files From, or an image reference (image:<id>). From Markdown, a .typ file is written the
    Typst source instead, to change and make the PDF from. Outputs the file written: its path,
    folder and name."""

    text = Input(
        str,
        multiline=True,
        description="The Markdown, Typst or Fountain screenplay to make it from",
    )
    source = Input(
        "enum",
        id="source",
        name="From",
        options=[("markdown", "Markdown"), ("typst", "Typst"), ("fountain", "Fountain")],
        default="markdown",
        description="What Text is: Markdown, Typst's markup, or a screenplay in Fountain",
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="document.pdf",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. A .pdf, or from Markdown a .typ for the Typst source",
    )
    paper = Input(
        "enum",
        name="Page Size",
        options=PAPERS,
        default="a4",
        description="The page's size",
        usage_by_menu=FROM_MARKDOWN,
        panel="page",
    )
    script_page = Input(
        "enum",
        name="Script Page",
        options=SCRIPT_PAPERS,
        default="letter",
        description="A script's page: Letter, as scripts are in North America, or A4, which "
        "holds 59 lines to Letter's 55",
        usage_by_menu=("source", "fountain"),
        panel="page",
    )
    number_scenes = Input(
        bool,
        default=False,
        description="Number each scene in both margins, a number written on its heading "
        "(#1A#) kept and the rest counted on from it",
        usage_by_menu=("source", "fountain"),
        panel="page",
    )
    margin = Input(
        float,
        name="Margins",
        default=25.0,
        min=0,
        soft_max=60,
        description="Each margin's width, in millimetres",
        usage_by_menu=FROM_MARKDOWN,
        panel="page",
    )
    header = Input(
        str,
        description="Text at the top of each page. Empty: none",
        usage_by_menu=FROM_MARKDOWN,
        panel="page",
    )
    numbers = Input(
        "enum",
        name="Page Numbers",
        options=NUMBERS,
        default="number",
        description="Each page's number at its foot: alone, of how many, or none",
        usage_by_menu=FROM_MARKDOWN,
        panel="page",
    )
    font = Input(
        str,
        description="The text's font, by its name. Empty: the theme's, Tahoma, else the nearest "
        "the computer has",
        usage_by_menu=FROM_MARKDOWN,
        panel="page",
    )
    files_from = Input(
        str,
        subtype="dir_path",
        description="Where pictures' relative paths start, and from Typst the only folder it reads "
        f"files in. Empty: the folder it's written to. {RELATIVE}",
        usage_by_menu=("source", ["markdown", "typst"]),
    )
    title = Input(
        str,
        description="Its title, in its properties. Empty: the front matter's, else the first "
        "heading; a script's title page's Title",
        usage_by_menu=("source", ["markdown", "fountain"]),
    )
    if_exists, delimiter, padding = if_exists_inputs("overwrite")
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        text: str,
        source: str,
        folder: str,
        file: str,
        paper: str,
        script_page: str,
        number_scenes: bool,
        margin: float,
        header: str,
        numbers: str,
        font: str,
        files_from: str,
        title: str,
        **replacing: Any,
    ) -> dict:
        path = await self.ctx.ops.make_pdf(
            text,
            join(self.ctx, folder, file),
            source,
            files_from,
            title,
            Page(script_page if source == "fountain" else paper, margin, header, numbers, font),
            cause=self.ctx.cause,
            numbered=number_scenes,
            **replacing,
        )
        return saved(path)
