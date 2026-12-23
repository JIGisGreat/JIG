"""Render Layout (docs/editors/layout-editor/running-and-rendering.md#rendering): a layout's pages
drawn to a PDF or pictures, its data sources run first and once per item for a mail merge
(#filling)."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import FILE, FOLDER, if_exists_inputs, join, saved
from .layouts import LAYOUT


@node(
    "layouts.render",
    label="Render Layout",
    category="Layouts",
    side_effects="Writes files",
    icon="lucide:printer",
    search=("pdf", "png", "print", "export", "slides", "picture", "page"),
)
class RenderLayout(Node):
    """Draw a layout of fixed-size pages as the Layout Editor draws it, at its page size, to a
    PDF or a PNG of each page, by Chromium, which Preferences › System › Runtimes or Install Runtime
    installs. Parameters sets its parameters, by id or name; one not given takes its default.
    Its data sources that run when it's shown run first, with them. Items makes a mail merge:
    the pages once for each item, into one file.
    Pictures of several pages are named for File and numbered (slides 1.png). Outputs the file
    written, the first picture's for several: its path, folder and name; and Paths, every one.
    Pictures, videos, sound and maps from the web aren't fetched: they're drawn as empty frames,
    and Skipped lists their addresses."""

    layout = Input(str, suggest="layouts", description=LAYOUT)
    values = Input(
        "json",
        id="values",
        name="Parameters",
        default={},
        description="The layout's parameters' values, an object by id or name",
    )
    items = Input(
        "json",
        default=[],
        description=(
            "A mail merge: a list, the pages drawn once for each into one file, each item setting "
            "the parameters it names (an object's fields by id or name, else the first); empty, "
            "once"
        ),
    )
    format = Input(
        "enum",
        options=[("pdf", "PDF"), ("png", "PNG")],
        default="pdf",
        description="A PDF of every page, or a PNG picture of each",
    )
    scale = Input(
        float,
        default=2.0,
        min=0.25,
        max=4.0,
        description="PNG: its pixels for each of the page's, as a screen's pixel ratio",
        usage_by_menu=("format", "png"),
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="layout.pdf",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension is Format's",
    )
    if_exists, delimiter, padding = if_exists_inputs("overwrite")
    path = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)
    paths = Output("json", description="Every file written, in page order")
    skipped = Output(
        "json",
        description=(
            "What it left out, by address: pictures, videos, sound and maps from the web, drawn as "
            "empty frames"
        ),
    )

    async def run(
        self,
        layout: str,
        values: Any,
        items: Any,
        format: str,
        scale: float,
        folder: str,
        file: str,
        **replacing: Any,
    ) -> dict:
        done = await self.ctx.ops.render_layout(
            layout.strip(),
            join(self.ctx, folder, file),
            values,
            format,
            # Unlinked, or linked to an empty list, the pages are drawn once.
            items or None,
            scale,
            cause=self.ctx.cause,
            **replacing,
        )
        written = done.paths
        return {**saved(written[0]), "paths": [str(p) for p in written], "skipped": done.skipped}
