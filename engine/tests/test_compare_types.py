"""Compare's Data Type (E138): two numbers, as before, or two texts, as Blender's Compare's String,
which offers only Equal and Not Equal and compares letter for letter."""

from __future__ import annotations

import pytest
from helpers import OUT, link, node, run_root, sock

from jig.calls import NodeError


def compare(tmp_path, **kw) -> bool:
    nodes = [node("c", "logic.compare", **kw)]
    links = [link("c", "result", OUT["id"], "r")]
    out, _ = run_root(nodes, links, [sock("r", "bool")], tmp_path)
    return out["r"]


@pytest.mark.parametrize(
    ("operation", "a", "b", "result"),
    [
        ("equal", "Weekly", "Weekly", True),
        ("equal", "Weekly", "weekly", False),  # capitals count, as Blender's
        ("equal", "Weekly", "Weekly ", False),  # and spaces
        ("not_equal", "Weekly", "Daily", True),
        ("not_equal", "", "", False),
        # An operation text isn't offered is its first, Equal, as Blender sets it.
        ("greater", "Weekly", "Weekly", True),
        ("less", "a", "b", False),
    ],
)
def test_compare_of_text(tmp_path, operation, a, b, result):
    values = {"operation": operation, "a_string": a, "b_string": b}
    got = compare(tmp_path, properties={"data_type": "string"}, values=values)
    assert got is result


def test_a_compare_saved_before_it_had_a_data_type_compares_numbers(tmp_path):
    """Saved graphs are unchanged: no Data Type is Float, with A and B as they were."""
    assert compare(tmp_path, values={"operation": "greater", "a": 3.0, "b": 2.0}) is True
    assert compare(tmp_path, values={"operation": "less", "a": 3.0, "b": 2.0}) is False


def test_each_type_keeps_its_own_values(tmp_path):
    """Switching keeps Float's A and B, which a String Compare doesn't read, as Blender's pairs."""
    values = {"operation": "equal", "a": 1.0, "b": 2.0, "a_string": "x", "b_string": "x"}
    assert compare(tmp_path, properties={"data_type": "string"}, values=values) is True
    assert compare(tmp_path, values=values) is False


def test_a_text_linked_into_compare(tmp_path):
    nodes = [
        node("v", "input.string", values={"string": "Weekly"}),
        node(
            "c",
            "logic.compare",
            properties={"data_type": "string"},
            values={"operation": "equal", "b_string": "Weekly"},
        ),
    ]
    links = [link("v", "string", "c", "a_string"), link("c", "result", OUT["id"], "r")]
    out, _ = run_root(nodes, links, [sock("r", "bool")], tmp_path)
    assert out["r"] is True


def test_float_fails_on_text_that_isnt_a_number_naming_the_input(tmp_path):
    """Two texts given to Float would compare as text; it fails instead, as the wiring's twin
    gives nothing."""
    values = {"operation": "less", "a": "abc", "b": "abd"}
    with pytest.raises(NodeError, match="Compare's A isn't a number: 'abc'"):
        compare(tmp_path, values=values)
