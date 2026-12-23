"""An XLSX or XLSM opened to change (docs/nodes/documents/spreadsheets.md#changing-spreadsheets):
its parts held as bytes, the XML ones read by lxml when asked for and written back as changed, every
other part kept as it was, so styles, charts, pictures and macros stay. Sheets are found, added and
deleted here; their cells are changed in `xlsx_editing`."""

from __future__ import annotations

import posixpath
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import formula_references as refs
from .spreadsheets import SpreadsheetError, pick_sheet

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_WORKSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
_CALC_CHAIN = "/calcChain"
_EXTENSION_F = "{http://schemas.microsoft.com/office/excel/2006/main}f"
_OFFICE_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
# What a sheet has of its own, deleted with it.
_ITS_OWN = ("/table", "/comments", "/threadedComment", "/vmlDrawing")


def _is_ole(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            return f.read(8) == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    except OSError:
        return False


def rels_of(part: str) -> str:
    """The relationships part of `part`: xl/_rels/workbook.xml.rels."""
    folder, name = posixpath.split(part)
    return posixpath.join(folder, "_rels", name + ".rels")


def target_of(part: str, target: str) -> str:
    """A relationship's target as a part's name, from the part it's of."""
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), target))


class Package:
    """An XLSX's parts by name, the ones read as XML kept parsed until `save`."""

    def __init__(self, path: Path) -> None:
        self.name = path.name
        try:
            with zipfile.ZipFile(path) as z:
                self.infos = z.infolist()
                self.data = {i.filename: z.read(i) for i in self.infos}
        except (zipfile.BadZipFile, OSError) as e:
            if _is_ole(path):  # an XLSX with a password is one, its workbook encrypted inside
                said = "{name} has a password, which JIG can't open"
                raise SpreadsheetError(said, name=path.name) from e
            raise SpreadsheetError("{name} can't be read: {error}", name=path.name, error=e) from e
        self.parsed: dict[str, Any] = {}
        self.made: dict[str, str] = {}  # what's been added, by what it's for: a date's style
        root = self.xml("_rels/.rels")
        main = next((r for r in root if r.get("Type", "").endswith("/officeDocument")), None)
        if main is None:
            raise SpreadsheetError("{name} has no workbook in it", name=path.name)
        self.book_part = target_of("", main.get("Target", ""))
        self.book = self.xml(self.book_part)
        self.ns = etree.QName(self.book).namespace
        self._drop_calc_chain()

    def xml(self, part: str) -> Any:
        if part not in self.parsed:
            if part not in self.data:
                raise SpreadsheetError("{name} has no part {part}", name=self.name, part=part)
            try:
                self.parsed[part] = etree.fromstring(self.data[part], _PARSER)
            except etree.XMLSyntaxError as e:
                raise SpreadsheetError(
                    "{name} can't be read: {error}", name=self.name, error=e
                ) from e
        return self.parsed[part]

    def tag(self, name: str) -> str:
        return f"{{{self.ns}}}{name}"

    def rels(self, part: str) -> Any:
        """`part`'s relationships, an empty list made when it has none."""
        name = rels_of(part)
        if name not in self.data and name not in self.parsed:
            self.parsed[name] = etree.Element(f"{_RELS}Relationships", nsmap={None: _RELS[1:-1]})
        return self.xml(name)

    def related(self, part: str, kind: str) -> list[str]:
        """The parts `part` relates to of a kind, by its type's end: `/table`, `/comments`."""
        if rels_of(part) not in self.data:
            return []
        rels = self.rels(part)
        return [
            target_of(part, r.get("Target", ""))
            for r in rels
            if r.get("Type", "").endswith(kind) and r.get("TargetMode") != "External"
        ]

    @property
    def rel_ns(self) -> str:
        """The namespace of a sheet's relationship id, as the workbook has it."""
        for sheet in self.sheets():
            for key in sheet.attrib:
                if etree.QName(key).localname == "id" and etree.QName(key).namespace:
                    return etree.QName(key).namespace
        return _OFFICE_RELS

    def sheets(self) -> list[Any]:
        """The workbook's `<sheet>`s, in order."""
        found = self.book.find(self.tag("sheets"))
        return [] if found is None else list(found)

    def sheet_part(self, sheet: Any) -> str:
        rid = next((v for k, v in sheet.attrib.items() if etree.QName(k).localname == "id"), "")
        rel = next((r for r in self.rels(self.book_part) if r.get("Id") == rid), None)
        if rel is None:
            raise SpreadsheetError("{name} has no part for a sheet", name=self.name)
        return target_of(self.book_part, rel.get("Target", ""))

    def _worksheet(self, sheet: Any) -> bool:
        """Whether a `<sheet>` is a worksheet, with cells, not a chart sheet."""
        try:
            return "chartsheet" not in self.sheet_part(sheet)
        except SpreadsheetError:
            return False

    def find(self, sheet: str) -> tuple[int, Any]:
        """A sheet by its name or number from 1, empty the first shown, and its place from 0."""
        sheets = self.sheets()
        names = [s.get("name", "") for s in sheets]
        shown = [s.get("state", "visible") == "visible" and self._worksheet(s) for s in sheets]
        index = pick_sheet(names, shown, sheet)
        if self.sheet_part(sheets[index]) not in self.data:
            raise SpreadsheetError("{name} has no sheets", name=self.name)
        return index, sheets[index]

    def formulas(self) -> list[tuple[str | None, Any]]:
        """Every formula's element there is, with the sheet it's in (None for a defined name's
        or a chart's): cells', those in newer Excel's extension (`x14` conditional formats and
        validations, sparklines), defined names', charts' series."""
        out: list[tuple[str | None, Any]] = []
        for sheet in self.sheets():
            part = self.sheet_part(sheet)
            if part in self.data:
                found = self.xml(part).iter(self.tag("f"), _EXTENSION_F)
                out += [(sheet.get("name"), f) for f in found]
        names = self.book.find(self.tag("definedNames"))
        out += [(None, d) for d in ([] if names is None else names)]
        for part in self.data:
            if part.startswith("xl/charts/chart") and part.endswith(".xml"):
                out += [(None, f) for f in self.xml(part).iter("{*}f")]
        return out

    def add_sheet(self, name: str, position: int) -> None:
        """An empty sheet `name` put at `position` from 0 (the end when past it)."""
        sheets = self.sheets()
        for s in sheets:
            if s.get("name", "").casefold() == name.casefold():
                raise SpreadsheetError("There's a sheet {sheet} already", sheet=s.get("name"))
        n = 1
        while f"xl/worksheets/sheet{n}.xml" in self.data:
            n += 1
        part = f"xl/worksheets/sheet{n}.xml"
        self.data[part] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="{self.ns}">'
            "<sheetData/></worksheet>"
        ).encode()
        rels = self.rels(self.book_part)
        ids = {r.get("Id") for r in rels}
        rid = next(f"rId{i}" for i in range(1, len(ids) + 2) if f"rId{i}" not in ids)
        etree.SubElement(
            rels,
            f"{_RELS}Relationship",
            Id=rid,
            Type=f"{self.rel_ns}/worksheet",
            Target=posixpath.relpath(part, posixpath.dirname(self.book_part)),
        )
        types = self.xml("[Content_Types].xml")
        etree.SubElement(types, f"{_TYPES}Override", PartName=f"/{part}", ContentType=_WORKSHEET)
        position = min(position, len(sheets))
        new = etree.Element(self.tag("sheet"))
        new.set("name", name)
        new.set("sheetId", str(max((int(s.get("sheetId", 0)) for s in sheets), default=0) + 1))
        new.set(f"{{{self.rel_ns}}}id", rid)
        holder = self.book.find(self.tag("sheets"))
        if holder is None:
            raise SpreadsheetError("{name} has no sheets", name=self.name)
        holder.insert(position, new)
        self._renumber(lambda i: i + 1 if i >= position else i)

    def delete_sheet(self, sheet: str) -> str:
        """A sheet deleted, the references to it #REF!; its name."""
        index, found = self.find(sheet)
        name = found.get("name", "")
        rest = [s for s in self.sheets() if s is not found]
        if not any(s.get("state", "visible") == "visible" for s in rest):
            raise SpreadsheetError("Sheet {sheet} is the workbook's last sheet shown", sheet=name)
        part = self.sheet_part(found)
        rid = next(v for k, v in found.attrib.items() if etree.QName(k).localname == "id")
        found.getparent().remove(found)
        rels = self.rels(self.book_part)
        for r in rels:
            if r.get("Id") == rid:
                rels.remove(r)
        for kind in _ITS_OWN:
            for own in self.related(part, kind):
                self.remove(own)
        self.remove(part)
        names = self.book.find(self.tag("definedNames"))
        for d in [] if names is None else list(names):
            if d.get("localSheetId") == str(index):
                d.getparent().remove(d)
        self._renumber(lambda i: None if i == index else i - 1 if i > index else i)
        for _, f in self.formulas():
            if f.text:
                f.text = refs.drop_sheet(f.text, name)
        return name

    def remove(self, part: str) -> None:
        """A part and its relationships taken out, and its content type."""
        for p in (part, rels_of(part)):
            self.data.pop(p, None)
            self.parsed.pop(p, None)
        types = self.xml("[Content_Types].xml")
        for o in types.findall(f"{_TYPES}Override"):
            if o.get("PartName") == f"/{part}":
                types.remove(o)

    def _renumber(self, place: Any) -> None:
        """Defined names' and the view's sheet places, after a sheet is added or deleted."""
        names = self.book.find(self.tag("definedNames"))
        for d in [] if names is None else names:
            if d.get("localSheetId") is not None:
                d.set("localSheetId", str(place(int(d.get("localSheetId")))))
        for view in self.book.iter(self.tag("workbookView")):
            for key in ("activeTab", "firstSheet"):
                if view.get(key) is not None:
                    new = place(int(view.get(key)))
                    view.set(key, str(0 if new is None else new))

    def _drop_calc_chain(self) -> None:
        """calcChain.xml, the order Excel last computed in, which a change would make wrong:
        taken out, as Excel makes it again."""
        rels = self.rels(self.book_part)
        for r in list(rels):
            if r.get("Type", "").endswith(_CALC_CHAIN):
                self.remove(target_of(self.book_part, r.get("Target", "")))
                rels.remove(r)

    def save(self) -> bytes:
        out = BytesIO()
        names = [i.filename for i in self.infos if i.filename in self.data]
        names += [n for n in self.parsed if n not in self.data]
        names += [n for n in self.data if n not in names]
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name in names:
                if name in self.parsed:
                    data = etree.tostring(
                        self.parsed[name], xml_declaration=True, encoding="UTF-8", standalone=True
                    )
                else:
                    data = self.data[name]
                z.writestr(name, data)
        return out.getvalue()
