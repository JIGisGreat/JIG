"""Saving text and JSON, with what to do when the file is there."""

import json
from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ..common import DELIMITER, FILE, FOLDER, NUMBER, PADDING, join, saved
from .read import ENCODINGS

IF_EXISTS = [
    ("overwrite", "Overwrite"),
    ("number", "Number"),
    ("append", "Append"),
    ("prepend", "Prepend"),
    ("error", "Error"),
]


WHEN_THERE = (
    "If the file is there: overwrite it, save under the next numbered name, add to its end or "
    "start, or stop with an error"
)

ADDING = ("if_exists", ["append", "prepend"])
# Adding to a file keeps its own encoding.
REPLACING = ("if_exists", ["overwrite", "number", "error"])


SEPARATOR = (
    "Append and Prepend: put on a line of its own between the old text and the new, with a blank "
    "line either side. Empty starts the new text on a line of its own"
)


@node(
    "file.save_text",
    label="Save Text",
    category="File",
    version=3,
    side_effects="Writes a file",
    icon="lucide:save",
)
class SaveText(Node):
    """Write text to a file (text, Markdown, anything plain), in UTF-8 or another encoding,
    making folders as needed. If the file is there, If Exists overwrites it, saves under the next
    numbered name, adds the text to its end or start (in the file's own encoding), or stops with
    an error. Outputs the text, so the save can sit in the middle of a chain, and the file
    written: its path, folder and name."""

    text = Input(str, multiline=True, description="The text to write")
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="",
        placeholder="output.txt",
        subtype="file_path",
        folder="folder",
        description=FILE,
    )
    if_exists = Input("enum", options=IF_EXISTS, default="overwrite", description=WHEN_THERE)
    delimiter = Input(str, default=".", description=DELIMITER, usage_by_menu=NUMBER)
    padding = Input(int, default=3, min=1, soft_max=6, description=PADDING, usage_by_menu=NUMBER)
    separator = Input(str, description=SEPARATOR, usage_by_menu=ADDING)
    encoding = Input(
        "enum",
        options=ENCODINGS,
        default="utf-8",
        description="A character the encoding doesn't have stops the save with an error",
        usage_by_menu=REPLACING,
    )
    passed = Output(str, id="text", name="Text")
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    def run(
        self,
        text: str,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
        separator: str,
        encoding: str,
    ) -> dict:
        if not file.strip():
            raise Invalid("Name the file to save")
        path = self.ctx.ops.write_file(
            join(self.ctx, folder, file),
            text,
            cause=self.ctx.cause,
            if_exists=if_exists,
            separator=separator,
            padding=padding,
            delimiter=delimiter,
            encoding=encoding,
        )
        return {"text": text, **saved(path)}


@node(
    "file.save_json",
    label="Save JSON",
    category="File",
    version=2,
    side_effects="Writes a file",
    icon="lucide:save",
)
class SaveJSON(Node):
    """Write a JSON value to a file, making folders as needed. If the file is there, If Exists
    overwrites it, saves under the next numbered name, adds the value to its end or start, or
    stops with an error; with Indent 0, adding makes a file of one value a line (JSON Lines).
    Outputs the value, so the save can sit in the middle of a chain, and the file written: its
    path, folder and name."""

    value = Input("json", hide_value=True, description="The value to write")
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(str, default="output.json", subtype="file_path", folder="folder", description=FILE)
    indent = Input(int, default=2, min=0, soft_max=8, description="0 writes one line")
    if_exists = Input("enum", options=IF_EXISTS, default="overwrite", description=WHEN_THERE)
    delimiter = Input(str, default=".", description=DELIMITER, usage_by_menu=NUMBER)
    padding = Input(int, default=3, min=1, soft_max=6, description=PADDING, usage_by_menu=NUMBER)
    passed = Output("json", id="value", name="Value")
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    def run(
        self,
        value: Any,
        folder: str,
        file: str,
        indent: int,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        text = json.dumps(value, indent=indent or None, ensure_ascii=False) + "\n"
        path = self.ctx.ops.write_file(
            join(self.ctx, folder, file),
            text,
            cause=self.ctx.cause,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
        )
        return {"value": value, **saved(path)}
