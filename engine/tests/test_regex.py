"""The regex nodes."""

import pytest
from helpers import link, node, sock
from test_files import run_root

from jig.executor import NodeError


def test_match_regex_finds_matches_and_groups(tmp_path):
    vals = {"string": "a1 b22\nc333", "pattern": r"(?P<letter>[a-z])(?P<digits>\d+)"}
    out, _ = run_root(
        [node("m", "text.match_regex", values=vals)],
        [
            link("m", "match", "out", "m"),
            link("m", "groups", "out", "g"),
            link("m", "matches", "out", "all"),
            link("m", "count", "out", "n"),
        ],
        [sock("m", "string"), sock("g", "json"), sock("all", "json"), sock("n", "int")],
        tmp_path,
    )
    assert out == {
        "m": "a1",
        "g": {"letter": "a", "digits": "1"},
        "all": ["a1", "b22", "c333"],
        "n": 3,
    }
    out, _ = run_root(
        [
            node(
                "m",
                "text.match_regex",
                values={"string": "x\nY", "pattern": "^y$", "multiline": True, "ignore_case": True},
            )
        ],
        [link("m", "match", "out", "m")],
        [sock("m", "string")],
        tmp_path,
    )
    assert out == {"m": "Y"}


def test_filter_by_regex_keeps_lines_or_list_items(tmp_path):
    out, _ = run_root(
        [
            node(
                "f",
                "text.filter_regex",
                values={"value": "keep 1\ndrop\nkeep 2", "pattern": r"^keep"},
            )
        ],
        [link("f", "value", "out", "s"), link("f", "count", "out", "n")],
        [sock("s", "string"), sock("n", "int")],
        tmp_path,
    )
    assert out == {"s": "keep 1\nkeep 2", "n": 2}
    out, _ = run_root(
        [
            node("j", "data.parse_json", values={"string": '["a.md", "b.txt", "c.MD"]'}),
            node(
                "f",
                "text.filter_regex",
                properties={"data_type": "json"},
                values={"pattern": r"\.md$", "ignore_case": True, "invert": True},
            ),
        ],
        [link("j", "value", "f", "value"), link("f", "value", "out", "l")],
        [sock("l", "json")],
        tmp_path,
    )
    assert out == {"l": ["b.txt"]}


def test_bad_patterns_say_so(tmp_path):
    with pytest.raises(NodeError, match="isn't a valid regular expression"):
        run_root(
            [node("m", "text.match_regex", values={"string": "x", "pattern": "("})],
            [link("m", "count", "out", "n")],
            [sock("n", "int")],
            tmp_path,
        )


def test_replace_string_with_regex_and_ignore_case(tmp_path):
    def replace(**values):
        out, _ = run_root(
            [node("r", "text.replace", values=values)],
            [link("r", "string", "out", "s")],
            [sock("s", "string")],
            tmp_path,
        )
        return out["s"]

    assert (
        replace(string="2026-10-04", find=r"(\d+)-(\d+)-(\d+)", replace=r"\3/\2/\1", regex=True)
        == "04/10/2026"
    )
    assert replace(string="A a", find="a", replace=r"\1", ignore_case=True) == r"\1 \1"
    assert replace(string="a.b", find=".", replace="-") == "a-b"
