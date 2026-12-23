"""Merge PDFs, Split PDF, Extract Pages and Rotate Pages."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import RELATIVE, if_exists_inputs
from .pdf import PATH, name_input, password_input, to_folder_input

PAGES = "Which pages, from 1, as a print dialog takes them: 1-3, 5, 8- (8 to the end)"


@node(
    "document.merge_pdfs",
    label="Merge PDFs",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:files",
    search=("pdf", "combine", "join", "concatenate", "append", "pages"),
)
class MergePdfs(Node):
    """Put PDFs' pages one after another into one PDF, in Paths' order, with their bookmarks and
    forms. Outputs the new PDF's path. The originals are left as they are, and if any needed a
    password to be opened, the new one is written with it."""

    paths = Input(
        "json",
        default=[],
        description=f"The PDFs to merge, a list of paths in order. {RELATIVE}",
    )
    to_folder = Input(
        str,
        subtype="dir_path",
        description=f"Where to put it. Empty: the first PDF's folder. {RELATIVE}",
    )
    name = name_input("report merged.pdf, the first PDF's")
    password = Input(
        str,
        secret=True,
        description="The password any of them needs to be opened. Empty for most PDFs",
    )
    if_exists, delimiter, padding = if_exists_inputs("error")
    merged = Output(str, id="path", name="Path")

    async def run(
        self, paths: Any, to_folder: str, name: str, password: str, **replacing: Any
    ) -> dict:
        target = await self.ctx.ops.merge_pdfs(
            paths, to_folder, name, password, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


@node(
    "document.split_pdf",
    label="Split PDF",
    category="Document",
    side_effects="Writes PDFs",
    icon="lucide:scissors",
    search=("pdf", "pages", "separate", "burst", "cut"),
)
class SplitPdf(Node):
    """Cut a PDF into PDFs of a few pages each, named for it and their pages (report 01.pdf, or
    report 01-03.pdf), the last with what's left. Outputs their paths in order. With If Exists
    Error, nothing is written if any is there. The original is left as it is, and a PDF that
    needed a password to be opened is written with it again."""

    path = Input(str, subtype="file_path", description=PATH)
    every = Input(
        int, name="Pages Per File", default=1, min=1, description="How many pages each PDF has"
    )
    to_folder = Input(
        str,
        subtype="dir_path",
        description="Where to put them, made if it isn't there. Empty: a folder beside the PDF "
        f"named for it. {RELATIVE}",
    )
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    paths = Output("json", description="The new PDFs' paths, in page order")
    count = Output(int, description="How many PDFs were written")

    async def run(
        self, path: str, every: int, to_folder: str, password: str, **replacing: Any
    ) -> dict:
        written = await self.ctx.ops.split_pdf(
            path, every, to_folder, password, cause=self.ctx.cause, **replacing
        )
        return {"paths": [str(p) for p in written], "count": len(written)}


@node(
    "document.extract_pages",
    label="Extract Pages",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:file-output",
    search=("pdf", "pages", "reorder", "delete pages", "remove pages", "select", "subset"),
)
class ExtractPages(Node):
    """Take some of a PDF's pages into a new PDF, in the order given: a page given twice is
    there twice, so it reorders and repeats pages too, and leaving pages out deletes them.
    Outputs the new PDF's path. The original is left as it is, and a PDF that needed a password
    to be opened is written with it again."""

    path = Input(str, subtype="file_path", description=PATH)
    pages = Input(str, description=f"{PAGES}, in the order wanted. Empty for every page")
    to_folder = to_folder_input()
    name = name_input("report pages 1-3.pdf")
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    extracted = Output(str, id="path", name="Path")

    async def run(
        self, path: str, pages: str, to_folder: str, name: str, password: str, **replacing: Any
    ) -> dict:
        target = await self.ctx.ops.extract_pdf_pages(
            path, pages, to_folder, name, password, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


ANGLES = [("90", "90° Clockwise"), ("180", "180°"), ("270", "90° Counter-Clockwise")]


@node(
    "document.rotate_pages",
    label="Rotate Pages",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:rotate-cw",
    search=("pdf", "turn", "orientation", "landscape", "portrait", "upside down"),
)
class RotatePages(Node):
    """Turn a PDF's pages, as a viewer turns them, into a new PDF; the pages not picked are as
    they were. Outputs the new PDF's path. The original is left as it is, and a PDF that needed
    a password to be opened is written with it again."""

    path = Input(str, subtype="file_path", description=PATH)
    angle = Input("enum", options=ANGLES, default="90", description="How far to turn them")
    pages = Input(str, description=f"{PAGES}. Empty for every page")
    to_folder = to_folder_input()
    name = name_input("report rotated.pdf")
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    rotated = Output(str, id="path", name="Path")

    async def run(
        self,
        path: str,
        angle: str,
        pages: str,
        to_folder: str,
        name: str,
        password: str,
        **replacing: Any,
    ) -> dict:
        target = await self.ctx.ops.rotate_pdf_pages(
            path, int(angle), pages, to_folder, name, password, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}
