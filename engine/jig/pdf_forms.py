"""A PDF's form read and filled (docs/nodes/documents/pdfs.md#forms) by pypdf, and flattened by
PDFium (`pdfs.flatten`), which draws each field as a viewer shows it.

A field's value is the one JSON has for it: text for a text field or a choice, a list for a list
that takes several, true or false for a checkbox, and for a radio group the name of the button
that's on, or empty for none. Read PDF Form gives them so, and Fill PDF Form takes them back."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.constants import FieldDictionaryAttributes as F
from pypdf.generic import DictionaryObject, NameObject

from . import pdfs
from .pdf_edits import guarded, opened, sealed, written
from .pdfs import PdfError

_OFF = "/Off"


def _kind(field: Any) -> str:
    """A field's kind: text, checkbox, radio, button (a push button), choice or signature."""
    flags = int(field.get("/Ff", 0) or 0)
    kind = field.get("/FT")
    if kind == "/Btn":
        if flags & F.FfBits.Radio:
            return "radio"
        return "button" if flags & F.FfBits.Pushbutton else "checkbox"
    return {"/Tx": "text", "/Ch": "choice", "/Sig": "signature"}.get(str(kind), "")


def _states(field: Any) -> list[str]:
    """A button's states but Off, without their slash: a checkbox's on (Yes), a radio group's
    buttons."""
    return [str(s).lstrip("/") for s in field.get("/_States_", []) if str(s) != _OFF]


def _fields(reader: PdfReader) -> dict[str, Any]:
    """A form's fields that hold a value, by full name, without the groups whose fields are
    named within them."""
    found = reader.get_fields() or {}
    out = {}
    for name, field in found.items():
        kids = [k.get_object() for k in field.get("/Kids", [])]
        if field.get("/FT") and not any("/T" in k for k in kids):
            out[name] = field
    return out


def _value(field: Any, kind: str) -> Any:
    """A field's value as JSON has it."""
    value = field.get("/V")
    if kind == "checkbox":
        return value is not None and str(value) != _OFF
    if kind == "radio":
        return "" if value is None or str(value) == _OFF else str(value).lstrip("/")
    if isinstance(value, list):
        return [str(v) for v in value]
    return "" if value is None else str(value)


def _options(field: Any, kind: str) -> list[str]:
    if kind in ("radio", "checkbox"):
        return _states(field)
    if kind == "choice":
        return [str(o[-1] if isinstance(o, list) else o) for o in field.get("/Opt", [])]
    return []


def read(path: Path, password: str = "") -> list[dict[str, Any]]:
    """A PDF's form's fields in the form's order: each one's name, kind, value and the options a
    radio group or choice has. Empty when it has no form."""
    reader, _ = opened(path, password)
    with guarded(path.name):
        out = []
        for name, field in _fields(reader).items():
            kind = _kind(field)
            out.append(
                {
                    "name": name,
                    "type": kind,
                    "value": _value(field, kind),
                    "options": _options(field, kind),
                }
            )
        return out


def _filled(name: str, field: Any, value: Any) -> Any:
    """A value as pypdf fills its field: a checkbox's and radio group's as a state's name."""
    kind = _kind(field)
    if kind in ("button", "signature", ""):
        raise PdfError("{field} is a {kind}, which isn't filled in", field=name, kind=kind)
    states = _states(field)
    if kind == "checkbox":
        on = value if isinstance(value, bool) else str(value or "").strip().lstrip("/")
        if on in (False, "", "false", "Off", "off"):
            return _OFF
        if on is True or on in ("true", "on", *states):
            return "/" + (states[0] if states else "Yes")
    elif kind == "radio":
        chosen = str(value or "").strip().lstrip("/")
        if not chosen:
            return _OFF
        if chosen in states:
            return "/" + chosen
    elif kind == "choice" and isinstance(value, list):
        return [str(v) for v in value]
    else:
        return "" if value is None else str(value)
    raise PdfError(
        "{field} takes one of {options}, not {value}",
        field=name,
        options=", ".join(["true", "false"] if kind == "checkbox" else states),
        value=repr(value),
    )


def fill(path: Path, values: dict[str, Any], flatten: bool = False, password: str = "") -> bytes:
    """A PDF with its form's fields filled in, by full name (`read`'s), the rest as they were.
    With `flatten`, every field is drawn into its page as it shows and the form is gone."""
    reader, keep = opened(path, password)
    with guarded(path.name):
        fields = _fields(reader)
        if not fields:
            raise PdfError("{name} has no form to fill", name=path.name)
        unknown = [name for name in values if name not in fields]
        if unknown:
            raise PdfError(
                "{name} has no field {field}: its fields are {fields}",
                name=path.name,
                field=unknown[0],
                fields=", ".join(fields),
            )
        filling = {name: _filled(name, fields[name], v) for name, v in values.items()}
        writer = PdfWriter(clone_from=reader)
        # pypdf draws a text field into a page's resources, which a page may not have.
        for page in writer.pages:
            page.setdefault(NameObject("/Resources"), DictionaryObject())
        if filling:
            writer.update_page_form_field_values(None, filling, auto_regenerate=False)
        if not flatten:
            # Viewers draw the fields again from their values, as pypdf may not have.
            writer.set_need_appearances_writer(True)
            return written(writer, keep)
        plain = written(writer)
    return sealed(pdfs.flatten(plain), keep)
