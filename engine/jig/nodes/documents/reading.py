"""Read Document: a document's text as Markdown."""

from ...node import Input, Node, Output, node
from ..common import RELATIVE
from .pdf import password_input


@node(
    "document.read_document",
    label="Read Document",
    category="Document",
    cache=False,
    icon="lucide:file-type",
    search=("docx", "word", "odt", "rtf", "html", "epub", "ebook", "markdown", "convert"),
)
class ReadDocument(Node):
    """A document's text as Markdown, its headings, lists, quotes, code, tables, links and
    pictures kept: DOCX (Word), ODT (LibreOffice), RTF, HTML, EPUB, PDF (its text, as Read PDF
    reads it), and Markdown, Fountain (a screenplay's) and text files as they are. A picture is
    ![its description](name) in the Markdown, and Pictures gives them as images, named by
    Picture Names (picture-1.png): save them with Save Image beside the Markdown, or give them
    to a model that sees."""

    path = Input(
        str,
        subtype="file_path",
        description="A DOCX, ODT, RTF, HTML, EPUB, PDF, Markdown, Fountain or text file. "
        + RELATIVE,
    )
    password = password_input()
    markdown = Output(str, description="Its text as Markdown")
    title = Output(str, description="Its title, from its metadata, else its first heading")
    format = Output(
        str,
        description="What it was read as: docx, odt, rtf, html, epub, pdf, markdown, fountain "
        "or text",
    )
    pictures = Output(
        "image",
        on_demand=True,
        description="Its pictures, in the order the Markdown has them. Read only when it's used",
    )
    names = Output(
        "json",
        name="Picture Names",
        description="Its pictures' names, as the Markdown links them: picture-1.png",
    )
    left_out = Output(
        "json",
        name="Left Out",
        on_demand=True,
        description="What Markdown leaves out of a DOCX or ODT, each with how many: formatting "
        "(paragraphs with formatting set by hand), comments, changes (tracked), notes "
        "(footnotes and endnotes) and boxes (text boxes). Empty for other formats. Read only "
        "when it's used",
    )

    async def run(self, path: str, password: str) -> dict:
        wanted = self.ctx.output_required("pictures")
        leaving = self.ctx.output_required("left_out")
        found = await self.ctx.ops.read_document(
            path, password, wanted, self.ctx.cause, leaving=leaving
        )
        return {
            "markdown": found["markdown"],
            "title": found["title"],
            "format": found["format"],
            "pictures": found["pictures"],
            "names": found["names"],
            "left_out": found["left_out"],
        }
