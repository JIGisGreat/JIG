"""Set PDF Metadata, Read PDF Form, Fill PDF Form and Encrypt PDF."""

from typing import Any

from ...node import Input, Items, Node, Output, Panel, node
from ..common import FIELDS, changes_with, if_exists_inputs
from .pdf import PASSWORD, PATH, name_input, password_input, to_folder_input

DATE = "As 2024-03-01 or 2024-03-01T09:30:00-05:00"


def _field(id: str, description: str = "") -> Input:
    return Input(str, id=id, default="", description=description or f"Its {id}")


@node(
    "document.set_pdf_metadata",
    label="Set PDF Metadata",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:file-pen",
    search=("pdf", "title", "author", "subject", "keywords", "properties", "info"),
)
class SetPdfMetadata(Node):
    """Set a PDF's metadata, into a new PDF: the fields picked as sockets, and Changes, what to
    set (title, author, subject, keywords, creator, producer, created and modified), empty or
    null removing a field; the rest are kept. Outputs the new PDF's path. The original is left
    as it is, and a PDF that needed a password to be opened is written with it again."""

    path = Input(str, subtype="file_path", description=PATH)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them; "
        "empty or null removes one",
    )
    fields = Items(
        fields=[
            _field("title"),
            _field("author", "Who wrote it"),
            _field("subject", "What it's about"),
            _field("keywords", "Words to find it by, commas between"),
            _field("creator", "The program it was made in"),
            _field("producer", "The program that made it a PDF"),
            _field("created", f"When it was made. {DATE}"),
            _field("modified", f"When it was last changed. {DATE}"),
        ],
        description=FIELDS,
    )
    to_folder = to_folder_input()
    name = name_input("report edited.pdf")
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    edited = Output(str, id="path", name="Path")

    async def run(
        self,
        path: str,
        changes: Any,
        fields: dict[str, Any],
        to_folder: str,
        name: str,
        password: str,
        **replacing: Any,
    ) -> dict:
        target = await self.ctx.ops.set_pdf_metadata(
            path,
            changes_with(changes, fields),
            to_folder,
            name,
            password,
            cause=self.ctx.cause,
            **replacing,
        )
        return {"path": str(target)}


@node(
    "document.read_pdf_form",
    label="Read PDF Form",
    category="Document",
    cache=False,
    icon="lucide:clipboard-list",
    search=("pdf", "form", "fields", "acroform", "fillable"),
)
class ReadPdfForm(Node):
    """A PDF's form: its fields' values by name, as Fill PDF Form takes them, and each field's
    name, type (text, checkbox, radio, choice, button or signature), value and options (a radio
    group's buttons, a choice's items). A checkbox's value is true or false, a radio group's the
    name of the button that's on (empty for none), a list that takes several a list, and the
    rest text. Empty when it has no form."""

    path = Input(str, subtype="file_path", description=PATH)
    password = password_input()
    values = Output("json", description="The fields' values, an object by name")
    form_fields = Output(
        "json",
        id="fields",
        name="Fields",
        description="A list of the fields: name, type, value and options",
    )

    async def run(self, path: str, password: str) -> dict:
        found = await self.ctx.ops.pdf_form(path, password, self.ctx.cause)
        return {"values": {f["name"]: f["value"] for f in found}, "fields": found}


@node(
    "document.fill_pdf_form",
    label="Fill PDF Form",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:clipboard-pen",
    search=("pdf", "form", "fields", "acroform", "fillable", "flatten"),
)
class FillPdfForm(Node):
    """Fill a PDF's form into a new PDF: Values sets fields by name, as Read PDF Form gives them
    (true or false for a checkbox, a button's name for a radio group), and the rest are kept.
    Flatten draws them into the pages, so they can't be changed. Outputs the new PDF's path. The
    original is left as it is, and a PDF that needed a password to be opened is written with it
    again."""

    path = Input(str, subtype="file_path", description=PATH)
    values = Input(
        "json",
        default={},
        description="An object of the fields to fill, their names from Read PDF Form",
    )
    flatten = Input(
        bool,
        description="Draw the fields into the pages as they show, so they can no longer be "
        "changed, and drop the form",
    )
    to_folder = to_folder_input()
    name = name_input("report filled.pdf")
    password = password_input()
    if_exists, delimiter, padding = if_exists_inputs("error")
    filled = Output(str, id="path", name="Path")

    async def run(
        self,
        path: str,
        values: Any,
        flatten: bool,
        to_folder: str,
        name: str,
        password: str,
        **replacing: Any,
    ) -> dict:
        target = await self.ctx.ops.fill_pdf_form(
            path, values, flatten, to_folder, name, password, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


ALLOW = "Whether one who opens it with New Password may"


@node(
    "document.encrypt_pdf",
    label="Encrypt PDF",
    category="Document",
    side_effects="Writes a PDF",
    icon="lucide:file-lock",
    search=("pdf", "password", "protect", "secure", "decrypt", "remove password", "permissions"),
    panels=(Panel("permissions", "Permissions"),),
)
class EncryptPdf(Node):
    """Encrypt a PDF with AES-256 into a new PDF, which any PDF viewer opens with New Password.
    Owner Password opens it with every right, New Password with those allowed; without an Owner
    Password one is made up when a right is taken away. With neither password and every right
    allowed, it's written unencrypted, its password taken off. Outputs the new PDF's path. The
    original is left as it is."""

    path = Input(str, subtype="file_path", description=PATH)
    new_password = Input(
        str,
        secret=True,
        description="The password it's opened with. Empty: it opens without one",
    )
    owner_password = Input(
        str,
        secret=True,
        description="The password that opens it with every right, to print, copy and change "
        "it. Empty: New Password",
    )
    allow_printing = Input(bool, default=True, description=f"{ALLOW} print it", panel="permissions")
    allow_copying = Input(
        bool, default=True, description=f"{ALLOW} copy its text and pictures", panel="permissions"
    )
    allow_changes = Input(
        bool,
        default=True,
        description=f"{ALLOW} change it: edit, comment, fill its form",
        panel="permissions",
    )
    to_folder = to_folder_input()
    name = name_input("report encrypted.pdf, or report decrypted.pdf with neither password")
    password = Input(str, secret=True, name="Current Password", description=PASSWORD)
    if_exists, delimiter, padding = if_exists_inputs("error")
    encrypted = Output(str, id="path", name="Path")

    async def run(
        self,
        path: str,
        new_password: str,
        owner_password: str,
        allow_printing: bool,
        allow_copying: bool,
        allow_changes: bool,
        to_folder: str,
        name: str,
        password: str,
        **replacing: Any,
    ) -> dict:
        allowed = {"printing": allow_printing, "copying": allow_copying, "changes": allow_changes}
        target = await self.ctx.ops.encrypt_pdf(
            path,
            new_password,
            owner_password,
            tuple(key for key, on in allowed.items() if on),
            to_folder,
            name,
            password,
            cause=self.ctx.cause,
            **replacing,
        )
        return {"path": str(target)}
