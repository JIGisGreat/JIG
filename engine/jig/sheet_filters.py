"""A sheet's AutoFilter in an XLSX or XLSM (docs/nodes/documents/spreadsheets.md#sorting-and-
filtering): a header row's columns each with the values it shows, or one or two conditions, as
LibreOffice Calc's and Excel's AutoFilters have them, kept in the file's `autoFilter` so either
program opens it filtered. The rows that don't pass are hidden, as both programs hide them, and
nothing in a cell changes. A value is matched by the text its cell shows, without regard to case;
a condition is Filter Rows' test (`table_rows.keep`), numbers compared as numbers, and a
condition of less or greater than a number passed by numbers only."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .formula_references import column, letters
from .spreadsheets import SpreadsheetError
from .table_rows import FILTERS, ORDERED, keep, number

OPERATIONS = {k for k, _ in FILTERS}
# Filter Rows' tests as XLSX's custom filters' operators; the rest are wildcards on equal.
_OPERATORS = {
    "equal": "equal",
    "not_equal": "notEqual",
    "less": "lessThan",
    "less_equal": "lessThanOrEqual",
    "greater": "greaterThan",
    "greater_equal": "greaterThanOrEqual",
}
_FROM_OPERATOR = {v: k for k, v in _OPERATORS.items()}
# What comes before `autoFilter` in a worksheet, in the order the format sets.
_BEFORE = ("sheetData", "sheetCalcPr", "sheetProtection", "protectedRanges", "scenarios")
_SNIPPET = re.compile(rb"<(\w+:)?autoFilter\b[^>]*?(?:/>|>.*?</(?:\w+:)?autoFilter>)", re.S)
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True)
_FILTER_DATABASE = "_xlnm._FilterDatabase"
# What comes before `definedNames` in a workbook, in the order the format sets.
_BEFORE_NAMES = ("sheets", "functionGroups", "externalReferences")
_TRUE = ("1", "true")

Criterion = dict[str, Any]


def _named(name: str, header: list[Any], left: int, right: int) -> int:
    """A column from 0 by its letters or its header's name, within `left` to `right`."""
    text = name.strip()
    for i, v in enumerate(header):
        if v is not None and str(v).strip().casefold() == text.casefold() and text:
            return left + i
    if text.isalpha() and len(text) <= 3 and left <= column(text.upper()) - 1 <= right:
        return column(text.upper()) - 1
    raise SpreadsheetError(
        "There's no column {column} in the cells filtered, {first} to {last}",
        column=name,
        first=letters(left + 1),
        last=letters(right + 1),
    )


def _condition(given: Any) -> dict[str, str]:
    if not isinstance(given, dict) or given.get("operation") not in OPERATIONS:
        raise SpreadsheetError(
            "A condition is an operation ({list}) and a value", list=", ".join(sorted(OPERATIONS))
        )
    value = given.get("value")
    return {"operation": given["operation"], "value": "" if value is None else str(value)}


def criterion(given: Any) -> Criterion | None:
    """One column's filter, as given: a list of the values it shows (null for empty cells), a
    condition `{operation, value}`, a list of conditions all passed, `{"any": [...]}` one of
    them passed, or `{"values": [...]}`. None, or an empty object, filters nothing."""
    if given is None or given == {}:
        return None
    if isinstance(given, dict) and "values" in given:
        given = given["values"]
        if not isinstance(given, list):
            raise SpreadsheetError("A column's values are a list")
        return {"values": [None if v in (None, "") else str(v) for v in given]}
    if isinstance(given, dict) and "conditions" in given:
        # As a filter is read back (`plain`), and as the editor's panel sends one.
        given = {"any" if given.get("any") else "all": given["conditions"]}
    if isinstance(given, dict) and ("any" in given or "all" in given):
        conditions = given.get("any", given.get("all"))
        if not isinstance(conditions, list):
            raise SpreadsheetError("A column's conditions are a list")
        found = {"conditions": [_condition(c) for c in conditions], "any": "any" in given}
    elif isinstance(given, dict):
        found = {"conditions": [_condition(given)], "any": False}
    elif isinstance(given, list) and given and all(isinstance(c, dict) for c in given):
        found = {"conditions": [_condition(c) for c in given], "any": False}
    elif isinstance(given, list):
        return {"values": [None if v in (None, "") else str(v) for v in given]}
    else:
        raise SpreadsheetError("A column's filter is a list of values, or a condition")
    if not 1 <= len(found["conditions"]) <= 2:
        raise SpreadsheetError("A column takes one or two conditions, as an AutoFilter does")
    return found


def criteria(filters: Any, header: list[Any], left: int, right: int) -> dict[int, Criterion]:
    """Filters by column, from 0: an object keyed by a column's letters or header's name."""
    if filters in (None, "", {}):
        return {}
    if not isinstance(filters, dict):
        raise SpreadsheetError('Filters is an object keyed by column, as {"C": ["Paris"]}')
    out: dict[int, Criterion] = {}
    for name, given in filters.items():
        found = criterion(given)
        if found is not None:
            out[_named(str(name), header, left, right)] = found
    return out


def passes(found: Criterion, text: str, value: Any) -> bool:
    """Whether a cell, as it shows (`text`) and as it is (`value`), passes a column's filter."""
    if "values" in found:
        if value is None or value == "":
            return None in found["values"]
        wanted = found.setdefault("_folded", {v.casefold() for v in found["values"] if v})
        return text.casefold() in wanted
    tests = (_test(value, c["operation"], c["value"]) for c in found["conditions"])
    return any(tests) if found.get("any") else all(tests)


def _test(value: Any, operation: str, wanted: str) -> bool:
    """Filter Rows' test, but a number condition (greater than 50) is only a number's to pass,
    as Calc's and Excel's are: text such as n/a, TRUE or FALSE never is."""
    numeric = isinstance(value, int | float) and not isinstance(value, bool)
    if operation in ORDERED and not numeric and number(wanted.strip()) is not None:
        return False
    return keep(value, operation, wanted, True)


def plain(found: Criterion) -> Criterion:
    """A filter as the editor and a node are given it, without what `passes` keeps."""
    return {k: v for k, v in found.items() if not k.startswith("_")}


# ── In the file ──────────────────────────────────────────────────────────────


def _wild(text: str) -> str:
    return re.sub(r"([*?~])", r"~\1", text)


def _unwild(text: str) -> str:
    return re.sub(r"~([*?~])", r"\1", text)


def _custom(holder: Any, tag: Callable[[str], str], c: dict[str, str]) -> None:
    op, value = c["operation"], c["value"]
    element = etree.SubElement(holder, tag("customFilter"))
    if op in _OPERATORS:
        element.set("operator", _OPERATORS[op])
        element.set(
            "val",
            value if op in ("less", "less_equal", "greater", "greater_equal") else _wild(value),
        )
        return
    patterns = {"contains": "*{}*", "starts_with": "{}*", "ends_with": "*{}"}
    if op in patterns:
        element.set("val", patterns[op].format(_wild(value)))
    elif op == "empty":
        element.set("val", "")
    else:  # not_empty, as Excel writes its (Non blanks)
        element.set("operator", "notEqual")
        element.set("val", " ")


def element(tag: Callable[[str], str], ref: str, found: dict[int, Criterion], left: int) -> Any:
    """The `autoFilter` element for a range and its columns' filters."""
    auto = etree.Element(tag("autoFilter"))
    auto.set("ref", ref)
    for col in sorted(found):
        f = found[col]
        holder = etree.SubElement(auto, tag("filterColumn"))
        holder.set("colId", str(col - left))
        conditions = f.get("conditions", [])
        if "values" in f or [c["operation"] for c in conditions] == ["empty"]:
            values = f.get("values", [None])
            filters = etree.SubElement(holder, tag("filters"))
            if None in values:
                filters.set("blank", "1")
            for v in values:
                if v is not None:
                    etree.SubElement(filters, tag("filter")).set("val", v)
            continue
        custom = etree.SubElement(holder, tag("customFilters"))
        if len(conditions) > 1 and not f.get("any"):
            custom.set("and", "1")
        for c in conditions:
            _custom(custom, tag, c)
    return auto


def _read_custom(c: Any) -> dict[str, str]:
    op = c.get("operator", "equal")
    value = c.get("val", "")
    if op == "notEqual" and value == " ":
        return {"operation": "not_empty", "value": ""}
    if op == "equal" and value == "":
        return {"operation": "empty", "value": ""}
    if op == "equal":
        inner = value[1:-1] if len(value) > 1 else ""
        if value.startswith("*") and value.endswith("*") and "*" not in inner.replace("~*", ""):
            return {"operation": "contains", "value": _unwild(inner)}
        if value.endswith("*") and not value.endswith("~*") and "*" not in value[:-1]:
            return {"operation": "starts_with", "value": _unwild(value[:-1])}
        if value.startswith("*") and "*" not in value[1:].replace("~*", ""):
            return {"operation": "ends_with", "value": _unwild(value[1:])}
    return {"operation": _FROM_OPERATOR.get(op, "equal"), "value": _unwild(value)}


def read(auto: Any) -> tuple[str, dict[int, Criterion]]:
    """An `autoFilter`'s range, and its columns' filters by their place in it from 0; a filter
    by colour, the top ten or a date's period (Excel's) isn't read, so it filters nothing."""
    found: dict[int, Criterion] = {}
    for holder in auto:
        if etree.QName(holder).localname != "filterColumn":
            continue
        col = int(holder.get("colId", "0"))
        for kind in holder:
            name = etree.QName(kind).localname
            if name == "filters":
                values: list[Any] = [
                    f.get("val", "") for f in kind if etree.QName(f).localname == "filter"
                ]
                if kind.get("blank") in _TRUE:
                    values.append(None)
                found[col] = {"values": values}
            elif name == "customFilters":
                conditions = [
                    _read_custom(c) for c in kind if etree.QName(c).localname == "customFilter"
                ]
                if conditions:
                    found[col] = {"conditions": conditions, "any": kind.get("and") not in _TRUE}
    return auto.get("ref", ""), found


def from_sheet(data: bytes) -> tuple[str, dict[int, Criterion]] | None:
    """A sheet part's AutoFilter, found after its cells without parsing them."""
    end = data.rfind(b"sheetData>")
    found = _SNIPPET.search(data, max(end, 0))
    if found is None:
        return None
    text = re.sub(rb"<(/?)\w+:", rb"<\1", found[0])
    try:
        return read(etree.fromstring(text, _PARSER))
    except etree.XMLSyntaxError:
        return None


def put(root: Any, tag: Callable[[str], str], auto: Any | None) -> None:
    """The sheet's `autoFilter` set to `auto`, or taken out when None, in its place."""
    there = root.find(tag("autoFilter"))
    if there is not None:
        if auto is None:
            root.remove(there)
        else:
            there.addnext(auto)
            root.remove(there)
        return
    if auto is None:
        return
    after = None
    for child in root:
        if etree.QName(child).localname in _BEFORE:
            after = child
    if after is None:
        raise SpreadsheetError("The sheet has no cells to filter")
    after.addnext(auto)


def name_range(book: Any, tag: Callable[[str], str], index: int, sheet: str, ref: str | None):
    """The workbook's hidden name for a sheet's filtered cells, `_xlnm._FilterDatabase`, as
    Excel keeps it: set to `ref`, or taken out when None."""
    names = book.find(tag("definedNames"))
    there = None
    for d in [] if names is None else names:
        if d.get("name") == _FILTER_DATABASE and d.get("localSheetId") == str(index):
            there = d
    if ref is None:
        if there is not None:
            there.getparent().remove(there)
        return
    if names is None:
        names = etree.Element(tag("definedNames"))
        before = [c for c in book if etree.QName(c).localname in _BEFORE_NAMES]
        if not before:
            return
        before[-1].addnext(names)
    if there is None:
        there = etree.SubElement(names, tag("definedName"))
        there.set("name", _FILTER_DATABASE)
        there.set("localSheetId", str(index))
        there.set("hidden", "1")
    quoted = "'" + sheet.replace("'", "''") + "'"
    ends = [re.sub(r"([A-Z]+)(\d+)", r"$\1$\2", e) for e in ref.split(":")]
    there.text = f"{quoted}!{':'.join(ends)}"
