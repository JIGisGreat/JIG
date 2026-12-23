"""The text, JSON and save nodes, the run's scratch folder, and coercion (docs/nodes/data.md,
docs/graph/nodes/README.md)."""

import asyncio
from pathlib import Path

import pytest
from helpers import OUT, SETTINGS, group, link, node, run_root, sock, workflow

from jig import default_registry
from jig.compiler import compile_workflow
from jig.context import RunEnv
from jig.executor import NodeError
from jig.nodes.text.strings import SpecialCharacter
from jig.runs import Run
from jig.types import coerce


@pytest.mark.parametrize(
    ("type_", "values", "expected"),
    [
        ("text.replace", {"string": "a-b-c", "find": "-", "replace": "+"}, {"string": "a+b+c"}),
        ("text.slice", {"string": "abcdef", "position": 2, "length": 3}, {"string": "cde"}),
        ("text.trim", {"string": "  hi \n"}, {"string": "hi"}),
        ("text.case", {"case": "sentence", "string": "hELLO"}, {"string": "Hello"}),
        ("text.find", {"string": "abcabc", "search": "c"}, {"first": 2, "count": 2, "found": True}),
        ("text.split", {"string": "a,b", "delimiter": ","}, {"list": ["a", "b"]}),
        ("text.value_to_string", {"value": 2.0 / 3, "decimals": 2}, {"string": "0.67"}),
        ("data.parse_json", {"string": '```json\n{"a": [1, 2]}\n```'}, {"value": {"a": [1, 2]}}),
        ("math.clamp", {"value": 5.0, "min": 1.0, "max": 0.0}, {"result": 1.0}),
        ("math.math", {"operation": "sqrt", "a": 9.0}, {"result": 3.0}),
        ("math.math", {"operation": "logarithm", "a": -1.0, "b": 10.0}, {"result": 0.0}),
    ],
)
def test_simple_nodes(tmp_path, type_, values, expected):
    spec = default_registry().nodes[type_]
    outs = [sock(o.id, default_registry().socket_type(spec, o, {})) for o in spec.outputs]
    out, _ = run_root(
        [node("n", type_, values=values)],
        [link("n", o.id, "out", o.id) for o in spec.outputs],
        outs,
        tmp_path,
    )
    assert out == expected


def test_get_json_value_and_json_to_string(tmp_path):
    out, _ = run_root(
        [
            node("p", "data.parse_json", values={"string": '{"items": [{"name": "x"}]}'}),
            node("g", "data.get_json_value", values={"path": "items.0.name"}),
            node("s", "data.json_to_string", values={"indent": 0}),
        ],
        [
            link("p", "value", "g", "value"),
            link("p", "value", "s", "value"),
            link("g", "value", "out", "v"),
            link("g", "found", "out", "f"),
            link("s", "string", "out", "s"),
        ],
        [sock("v", "any"), sock("f", "bool"), sock("s", "string")],
        tmp_path,
    )
    assert out == {"v": "x", "f": True, "s": '{"items": [{"name": "x"}]}'}


def test_json_converts_to_json_text_not_python_repr(tmp_path):
    out, _ = run_root(
        [node("p", "data.parse_json", values={"string": '{"a": true}'})],
        [link("p", "value", "out", "s")],
        [sock("s", "string")],
        tmp_path,
    )
    assert out == {"s": '{"a": true}'}


def test_save_then_read_text_relative_to_files_folder(tmp_path):
    out, _ = run_root(
        [
            node("save", "file.save_text", values={"text": "héllo", "file": "notes/a.txt"}),
            node("read", "file.load"),
        ],
        [link("save", "path", "read", "file"), link("read", "contents", "out", "t")],
        [sock("t", "string")],
        tmp_path,
    )
    assert out == {"t": "héllo"}
    assert (tmp_path / "files" / "notes" / "a.txt").read_text() == "héllo"


def test_save_text_with_if_exists_error_refuses_existing_file(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "a.txt").write_text("keep")
    with pytest.raises(NodeError, match="If Exists is Error"):
        run_root(
            [node("s", "file.save_text", values={"file": "a.txt", "if_exists": "error"})],
            [link("s", "path", "out", "p")],
            [sock("p", "string")],
            tmp_path,
        )
    assert (tmp_path / "files" / "a.txt").read_text() == "keep"


def test_save_text_numbers_appends_and_prepends_when_the_file_exists(tmp_path):
    folder = tmp_path / "files" / "notes"
    folder.mkdir(parents=True)
    (folder / "a.txt").write_text("one")

    def save(text, **values):
        out, _ = run_root(
            [node("s", "file.save_text", values={"text": text, "file": "notes/a.txt", **values})],
            [link("s", "path", "out", "p"), link("s", "file_name", "out", "n")],
            [sock("p", "string"), sock("n", "string")],
            tmp_path,
        )
        return out

    # Numbered as Blender numbers a copy, counting on from a number already there.
    assert save("two", if_exists="number")["n"] == "a.001.txt"
    assert save("three", if_exists="number")["n"] == "a.002.txt"
    assert save("four", if_exists="number", padding=1)["n"] == "a.1.txt"
    assert (folder / "a.001.txt").read_text() == "two"
    out, _ = run_root(
        [node("s", "file.save_text", values={"file": "notes/a.002.txt", "if_exists": "number"})],
        [link("s", "file_name", "out", "n")],
        [sock("n", "string")],
        tmp_path,
    )
    assert out == {"n": "a.003.txt"}

    # Another delimiter; a number of another width is part of the name, as a date is.
    assert save("five", if_exists="number", delimiter="_")["n"] == "a_001.txt"
    (folder / "r_2026.txt").write_text("")
    assert save("six", file="notes/r_2026.txt", if_exists="number", delimiter="_")["n"] == (
        "r_2026_001.txt"
    )
    assert save("seven", file="notes/a_001.txt", if_exists="number", delimiter="_")["n"] == (
        "a_002.txt"
    )

    # Without a separator the new text starts on a line of its own; with one, the separator is
    # on its own line with a blank line either side.
    save("+", if_exists="append")
    assert (folder / "a.txt").read_text() == "one\n+"
    save("two\n", if_exists="append", separator="---")
    assert (folder / "a.txt").read_text() == "one\n+\n\n---\n\ntwo\n"
    save("zero\n\n", if_exists="prepend", separator="===")
    assert (folder / "a.txt").read_text() == "zero\n\n===\n\none\n+\n\n---\n\ntwo\n"
    save("top", if_exists="prepend")
    assert (folder / "a.txt").read_text().startswith("top\nzero\n")
    # Adding to a file that isn't there makes it.
    save("new", file="notes/b.txt", if_exists="append", separator="---")
    assert (folder / "b.txt").read_text() == "new"


def test_a_save_runs_when_only_its_passed_through_text_is_used(tmp_path):
    """Its Text output linked onward is enough to pull it, without linking its Path."""
    out, _ = run_root(
        [
            node("s", "file.save_text", values={"text": "kept", "folder": "out", "file": "a.txt"}),
            node("u", "text.case", values={"case": "upper"}),
        ],
        [link("s", "text", "u", "string"), link("u", "string", "out", "t")],
        [sock("t", "string")],
        tmp_path,
    )
    assert out == {"t": "KEPT"}
    assert (tmp_path / "files" / "out" / "a.txt").read_text() == "kept"


def test_save_json_passes_its_value_through_and_appends_a_line_a_value(tmp_path):
    def save(value):
        out, _ = run_root(
            [
                node(
                    "s",
                    "file.save_json",
                    values={
                        "value": value,
                        "file": "log.jsonl",
                        "indent": 0,
                        "if_exists": "append",
                    },
                ),
            ],
            [link("s", "value", "out", "v"), link("s", "folder", "out", "f")],
            [sock("v", "json"), sock("f", "string")],
            tmp_path,
        )
        return out

    assert save({"n": 1}) == {"v": {"n": 1}, "f": str(tmp_path / "files")}
    save({"n": 2})
    assert (tmp_path / "files" / "log.jsonl").read_text() == '{"n": 1}\n{"n": 2}\n'


def test_run_scratch_folder_is_removed_when_the_run_ends(tmp_path):
    from jig import Input, Node, Output, Registry
    from jig import node as node_decorator
    from jig.nodes import BUILTIN_MODULES

    seen = {}

    @node_decorator("test.scratch")
    class Scratch(Node):
        x = Input(float)
        y = Output(float)

        def run(self, x):
            (self.ctx.tmp / "f").write_text("x")
            seen["tmp"] = self.ctx.tmp
            return {"y": x}

    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    reg.register(Scratch)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [node("s", "test.scratch"), OUT],
                    [link("s", "y", "out", "y")],
                    outputs=[sock("y", "float")],
                )
            }
        ),
        reg,
    )
    env = RunEnv(files=tmp_path, settings=SETTINGS, tmp_root=tmp_path / "tmp")

    async def go():
        r = Run(plan, {}, env)
        await r.execute()
        return r

    r = asyncio.run(go())
    assert r.status == "succeeded"
    assert seen["tmp"].parent == tmp_path / "tmp" and not seen["tmp"].exists()


def test_text_coerces_to_bool():
    assert [coerce(v, "bool") for v in ("on", "True", "off", "default", "", 1, 0)] == [
        True,
        True,
        False,
        False,
        False,
        True,
        False,
    ]


def test_relative_paths_resolve_against_the_files_folder(tmp_path):
    from jig.context import NodeContext

    ctx = NodeContext("n", RunEnv(files=tmp_path, settings=SETTINGS), lambda e: None)
    assert ctx.path("a/b.txt") == tmp_path / "a" / "b.txt"
    assert ctx.path("~/x") == Path.home() / "x"
    assert ctx.path("/abs") == Path("/abs")


def test_special_character():
    sc = SpecialCharacter()
    assert sc.run("newline", 1) == {"string": "\n"}
    assert sc.run("tab", 3) == {"string": "\t\t\t"}
    assert sc.run("crlf", 1) == {"string": "\r\n"}
    assert sc.run("space", 0) == {"string": ""}
