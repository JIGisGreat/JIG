"""PDF Info, Read PDF and Render PDF Page."""

from ...node import Input, Node, Output, node
from ..common import RELATIVE

PATH = f"A PDF file. {RELATIVE}"
PASSWORD = "The password it was encrypted with, if it needs one to be opened. Empty for most PDFs"
POINTS = "In points (1/72 of an inch), the first page's: 595 × 842 is A4, 612 × 792 Letter"


def password_input() -> Input:
    return Input(str, secret=True, description=PASSWORD)


def to_folder_input() -> Input:
    return Input(
        str, subtype="dir_path", description=f"Where to put it. Empty: the same folder. {RELATIVE}"
    )


def name_input(example: str) -> Input:
    return Input(
        str,
        description=f"Its name, .pdf added if it hasn't it. Empty: the PDF's name and a word, as "
        f"{example}",
    )


@node(
    "document.pdf_info",
    label="PDF Info",
    category="Document",
    cache=False,
    icon="lucide:file-text",
    search=("pdf", "pages", "page count", "metadata", "title", "author", "encrypted"),
)
class PdfInfo(Node):
    """What a PDF is: how many pages it has, its first page's size, its title and author, and
    whether it's encrypted or has a form to fill. Metadata has every field: title, author,
    subject, keywords, creator, producer, created and modified (dates as 2024-03-01T09:30:00),
    version, encrypted and form."""

    path = Input(str, subtype="file_path", description=PATH)
    password = password_input()
    pages = Output(int, description="How many pages it has")
    width = Output(float, description=POINTS)
    height = Output(float, description=POINTS)
    title = Output(str)
    author = Output(str)
    encrypted = Output(bool, description="Whether it's encrypted, with a password or without")
    has_form = Output(bool, description="Whether it has a form to fill")
    metadata = Output("json")

    async def run(self, path: str, password: str) -> dict:
        found = await self.ctx.ops.pdf_info(path, password, self.ctx.cause)
        return {
            "pages": found["pages"],
            "width": found["width"],
            "height": found["height"],
            "title": found["title"],
            "author": found["author"],
            "encrypted": found["encrypted"],
            "has_form": found["form"],
            "metadata": found,
        }


@node(
    "document.read_pdf",
    label="Read PDF",
    category="Document",
    cache=False,
    icon="lucide:file-text",
    search=("pdf", "text", "extract", "pages", "open", "import"),
)
class ReadPdf(Node):
    """The text of a PDF's pages, in reading order, as Text and as a list a page; Range picks
    which. A scanned page has no text: draw it with Render PDF Page and give the picture to a
    model that sees."""

    path = Input(str, subtype="file_path", description=PATH)
    range = Input(
        str,
        name="Pages",
        description="Which pages, from 1, as a print dialog takes them: 1-3, 5, 8- (8 to the "
        "end). Empty for every page",
    )
    password = password_input()
    text = Output(str, description="The pages' text, a blank line between pages")
    pages = Output("json", name="Page Texts", description="A string a page, in Pages' order")
    numbers = Output("json", name="Page Numbers", description="The pages read, in order")
    page_count = Output(int, description="How many pages the PDF has")

    async def run(self, path: str, range: str, password: str) -> dict:
        found = await self.ctx.ops.read_pdf(path, range, password, self.ctx.cause)
        texts = found["texts"]
        return {
            "text": "\n\n".join(t.strip("\n") for t in texts),
            "pages": texts,
            "numbers": found["pages"],
            "page_count": found["count"],
        }


@node(
    "document.render_pdf_page",
    label="Render PDF Page",
    category="Document",
    cache=False,
    icon="lucide:file-image",
    search=("pdf", "page", "picture", "image", "thumbnail", "draw", "rasterize", "vision"),
)
class RenderPdfPage(Node):
    """A PDF's page drawn as an Image, as a viewer shows it, its form's fields filled in: to
    show, to save with Save Image, or to give a model that sees a page whose layout, pictures
    or scanned text Read PDF can't give."""

    path = Input(str, subtype="file_path", description=PATH)
    page = Input(int, default=1, min=1, description="Which page, from 1")
    resolution = Input(
        float,
        default=150.0,
        min=18.0,
        max=600.0,
        soft_max=300.0,
        step=10.0,
        description="Pixels an inch: 150 is a page as a screen shows it (A4 1240 × 1754), 300 "
        "for print or small text, 72 a pixel a point",
    )
    password = password_input()
    image = Output("image")
    width = Output(int, description="In pixels")
    height = Output(int, description="In pixels")

    async def run(self, path: str, page: int, resolution: float, password: str) -> dict:
        ref, info = await self.ctx.ops.render_pdf_page(
            path, page, resolution, password, self.ctx.cause
        )
        return {"image": ref, "width": info["width"], "height": info["height"]}
