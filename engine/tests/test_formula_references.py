"""References in formulas moved as cells move
(docs/nodes/documents/spreadsheets.md#changing-spreadsheets): rows and columns inserted and deleted,
a sheet deleted, a shared formula copied."""

import pytest

from jig.formula_references import COLUMN, ROW, drop_sheet, shift, shift_area, translate

# Text in quotes, a function's name that looks like a cell, a table's column, a number in
# scientific notation, another workbook's sheet and a name past the last column stay as they are.
UNTOUCHED = '"A5"&LOG10(2)&Table1[A5]&1E10&[1]Data!A9&ZZZ9'


@pytest.mark.parametrize(
    ("formula", "own", "axis", "at", "count", "moved"),
    [
        # Inserted: references at or past the change move; a range across it grows.
        ("SUM(A1:A10)+B5*$C$7", "Data", ROW, 5, 2, "SUM(A1:A12)+B7*$C$9"),
        ("A4+A:B+3:5+4:9", "Data", ROW, 5, 2, "A4+A:B+3:7+4:11"),
        ("Data!B5+'It''s'!B5", "Other", ROW, 5, 1, "Data!B6+'It''s'!B5"),
        ("B5+data!B5", "Other", ROW, 5, 1, "B5+data!B6"),
        ("SUM(A1:C1)+$B$2", "Data", COLUMN, 2, 1, "SUM(A1:D1)+$C$2"),
        # Deleted: a range shrinks, a reference wholly deleted is #REF!.
        ("SUM(A1:A10)+B5+A9", "Data", ROW, 5, -3, "SUM(A1:A7)+#REF!+A6"),
        ("Data!B6:B9+3:5", "Other", ROW, 5, -2, "Data!B5:B7+3:5"),
        ("SUM(B1:C3)+D1", "Data", COLUMN, 2, -2, "SUM(#REF!)+B1"),
        (UNTOUCHED, "Data", ROW, 1, 3, UNTOUCHED),
    ],
)
def test_references_move_with_their_cells(formula, own, axis, at, count, moved):
    assert shift(formula, own, "Data", axis, at, count) == moved


def test_a_defined_names_references_move_only_with_their_sheet():
    assert shift("Data!$A$1:$A$9+A5", None, "Data", ROW, 2, 1) == "Data!$A$1:$A$10+A5"
    # An insert that would push a reference off the sheet's end stops at it.
    assert shift("A1048576", "Data", "Data", ROW, 1, 1) == "#REF!"


def test_a_deleted_sheets_references_are_ref_errors():
    assert drop_sheet("Data!A1+'Data'!B2:C3+Other!A1+A1", "data") == "#REF!+#REF!+Other!A1+A1"


def test_a_shared_formula_is_copied_with_its_relative_references():
    assert translate("A2*$B$1+B$1+$C2+SUM(A:A)", 3, 1) == "B5*$B$1+C$1+$C5+SUM(B:B)"
    assert translate("A2", -2, 0) == "#REF!"


def test_an_area_moves_and_goes_when_its_cells_do():
    assert shift_area("A1:B9 C3 A5:A6", ROW, 5, -2) == "A1:B7 C3"
    assert shift_area("A5:A6", ROW, 5, -2) is None
    assert shift_area("B2", COLUMN, 1, 2) == "D2"
