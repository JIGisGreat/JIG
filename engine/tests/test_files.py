"""The file nodes (docs/editors/file-browser/README.md, docs/graph/nodes/README.md): Load Folder,
Load File, the saves and changes, File Info, and on-demand outputs."""

import asyncio
import json

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow

from jig import Input, Node, Output, Registry, default_registry, files
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.compiler import compile_workflow
from jig.context import RunEnv
from jig.executor import Executor, NodeError
from jig.nodes import BUILTIN_MODULES
from jig.settings import Settings

SETTINGS = Settings.from_env({})


def run_root(nodes, links, outputs, home, registry=None, cache=None, ops=None):
    reg = registry or default_registry()
    plan = compile_workflow(workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), reg)
    assert plan.ok, plan.issues
    events: list = []
    env = RunEnv(
        files=home / "files",
        settings=SETTINGS,
        tmp_root=home / "tmp",
        ops=ops or make_ops(home, SETTINGS),
    )
    out = asyncio.run(Executor(plan, events.append, None, env, cache).run())
    return out, events


@pytest.fixture(name="tree")
def file_tree(tmp_path):
    """files/: a.md, b.txt, c.png (binary), .hidden, docs/ (d.md, deep/e.md), empty/"""
    root = tmp_path / "files"
    (root / "docs" / "deep").mkdir(parents=True)
    (root / "empty").mkdir()
    (root / "a.md").write_text("# A\nalpha\nbeta\n")
    (root / "b.txt").write_text("bee")
    (root / "c.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0binary")
    (root / ".hidden").write_text("shh")
    (root / "docs" / "d.md").write_text("dee")
    (root / "docs" / "deep" / "e.md").write_text("eee")
    return root


def names(entries):
    return [e["relative"] for e in entries]


def test_load_folder_outputs_paths_names_and_metadata(tree, tmp_path):
    out, _ = run_root(
        [node("f", "file.load_folder", values={"show": "files", "types": "md, txt"})],
        [
            link("f", "path", "out", "p"),
            link("f", "contents", "out", "c"),
            link("f", "names", "out", "n"),
            link("f", "count", "out", "k"),
            link("f", "metadata", "out", "m"),
        ],
        [
            sock("p", "string"),
            sock("c", "json"),
            sock("n", "json"),
            sock("k", "int"),
            sock("m", "json"),
        ],
        tmp_path,
    )
    assert out["p"] == str(tree)
    assert out["n"] == ["a.md", "b.txt"] and out["c"] == [str(tree / "a.md"), str(tree / "b.txt")]
    assert out["k"] == 2 and out["m"]["kind"] == "folder"


def test_load_folder_types_all_keeps_every_type(tree, tmp_path):
    # H177: a model asked for every type with `all`, and the listing came back empty.
    def listed(**values):
        out, _ = run_root(
            [node("f", "file.load_folder", values={"show": "files", **values})],
            [link("f", "names", "out", "n")],
            [sock("n", "json")],
            tmp_path,
        )
        return out["n"]

    assert listed(types="all") == listed(types="*") == ["a.md", "b.txt", "c.png"]
    with pytest.raises(NodeError, match="can't leave out every type"):
        listed(types="any", exclude_types=True)


def test_load_folder_lists_the_first_so_many_and_says_how_many_there_are(tree, tmp_path):
    # QA-117: a folder of any size, Limit the first in order, Total and Truncated the rest.
    out, _ = run_root(
        [node("f", "file.load_folder", values={"limit": 2})],
        [
            link("f", "names", "out", "n"),
            link("f", "count", "out", "k"),
            link("f", "total", "out", "t"),
            link("f", "truncated", "out", "x"),
        ],
        [sock("n", "json"), sock("k", "int"), sock("t", "int"), sock("x", "bool")],
        tmp_path,
    )
    assert out == {"n": ["docs", "empty"], "k": 2, "t": 5, "x": True}
    out, _ = run_root(
        [node("f", "file.load_folder", values={"limit": 0})],
        [link("f", "count", "out", "k"), link("f", "truncated", "out", "x")],
        [sock("k", "int"), sock("x", "bool")],
        tmp_path,
    )
    assert out == {"k": 5, "x": False}


def test_a_plain_listing_comes_a_page_at_a_time_in_one_order(tmp_path):
    # QA-117: pages of a big folder, numbers in names read as numbers, folders first.
    for i in range(30):
        (tmp_path / f"file{i}.txt").write_text("")
    (tmp_path / "Zed").mkdir()
    (tmp_path / "élan.txt").write_text("")
    whole, total = files.list_page(tmp_path)
    assert total == 32 and len(whole) == 32
    order = names(whole)
    assert order[:4] == ["Zed", "élan.txt", "file0.txt", "file1.txt"]
    assert order.index("file2.txt") < order.index("file10.txt")
    pages = [files.list_page(tmp_path, offset=o, limit=7) for o in range(0, 32, 7)]
    assert [n for page, t in pages for n in names(page)] == order
    assert all(t == 32 for _, t in pages)
    # A change to the folder is listed at once, not the order kept from before.
    (tmp_path / "file100.txt").write_text("")
    assert files.list_page(tmp_path, limit=1)[1] == 33
    with pytest.raises(ValueError, match="below 0"):
        files.list_page(tmp_path, offset=-1)


def test_load_file_of_any_type_works_until_its_contents_are_used(tree, tmp_path):
    outs = [link("l", "name", "out", "n"), link("l", "extension", "out", "e")]
    out, _ = run_root(
        [node("l", "file.load", values={"file": "c.png"})],
        outs,
        [sock("n", "string"), sock("e", "string")],
        tmp_path,
    )
    assert out == {"n": "c.png", "e": "png"}
    with pytest.raises(NodeError, match="isn't text"):
        run_root(
            [node("l", "file.load", values={"file": "c.png"})],
            [*outs, link("l", "contents", "out", "c")],
            [sock("n", "string"), sock("e", "string"), sock("c", "string")],
            tmp_path,
        )


def test_load_file_and_save_text_keep_a_files_encoding(tmp_path):
    folder = tmp_path / "files"
    folder.mkdir()
    (folder / "old.txt").write_bytes("Crème brûlée\r\n".encode("cp1252"))
    out, _ = run_root(
        [
            node("l", "file.load", values={"file": "old.txt"}),
            node("s", "file.save_text", values={"file": "copy.txt"}),
        ],
        [
            link("l", "contents", "s", "text"),
            link("l", "encoding", "s", "encoding"),
            link("l", "encoding", "out", "e"),
            link("s", "path", "out", "p"),
        ],
        [sock("e", "string"), sock("p", "string")],
        tmp_path,
    )
    assert out["e"] == "windows-1252"
    assert (folder / "copy.txt").read_bytes() == (folder / "old.txt").read_bytes()
    # Adding to a file keeps its encoding, whatever Encoding says.
    appending = {"text": "Été", "file": "old.txt", "if_exists": "append"}
    run_root(
        [node("s", "file.save_text", values=appending)],
        [link("s", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
    )
    assert (folder / "old.txt").read_bytes() == "Crème brûlée\r\nÉté".encode("cp1252")


def test_load_file_joins_folder_and_file(tree, tmp_path):
    out, _ = run_root(
        [node("l", "file.load", values={"folder": "docs", "file": "d.md"})],
        [link("l", "contents", "out", "c"), link("l", "path", "out", "p")],
        [sock("c", "string"), sock("p", "string")],
        tmp_path,
    )
    assert out == {"c": "dee", "p": str(tree / "docs" / "d.md")}


def test_a_preview_watching_an_on_demand_output_gets_it_computed(tree, tmp_path):
    out, events = run_root(
        [node("l", "file.load", values={"file": "b.txt"}), node("v", "utility.preview")],
        [link("l", "name", "out", "n"), link("l", "contents", "v", "value")],
        [sock("n", "string")],
        tmp_path,
    )
    assert [e["value"] for e in events if e["type"] == "preview"] == ["bee"]


def test_save_json_copy_move_delete_and_make_folder(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    seen = []
    ops.listeners.add(seen.append)
    out, _ = run_root(
        [
            node("j", "data.parse_json", values={"string": '{"a": [1, "é"]}'}),
            node("s", "file.save_json", values={"folder": "out", "file": "v.json"}),
            node("c", "file.copy", values={"name": "w.json"}),
            node("m", "file.move", values={"to_folder": "moved"}),
            node("d", "file.make_folder", values={"path": "made/inner"}),
        ],
        [
            link("j", "value", "s", "value"),
            link("s", "path", "c", "path"),
            link("c", "path", "m", "path"),
            link("m", "path", "out", "m"),
            link("d", "path", "out", "d"),
        ],
        [sock("m", "string"), sock("d", "string")],
        tmp_path,
        ops=ops,
    )
    base = tmp_path / "files"
    assert json.loads((base / "out" / "v.json").read_text()) == {"a": [1, "é"]}
    assert out["m"] == str(base / "moved" / "w.json") and (base / "moved" / "w.json").exists()
    assert not (base / "out" / "w.json").exists() and (base / "made" / "inner").is_dir()
    # Every change is announced, with the run's node as its cause, and logged.
    changed = [e for e in seen if e["what"] == "files"]
    assert len(changed) == 4 and all(e["by"]["kind"] == "run" for e in changed)
    moved = next(e for e in changed if str(base / "moved") in e["paths"])
    assert str(base / "out") in moved["paths"]
    assert any(e["message"].startswith("Moved") for e in ops.log.entries)

    with pytest.raises(NodeError, match="isn't empty"):
        run_root(
            [node("x", "file.delete", values={"path": "made"})],
            [link("x", "path", "out", "p")],
            [sock("p", "string")],
            tmp_path,
        )
    run_root(
        [node("x", "file.delete", values={"path": "made", "contents": True})],
        [link("x", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
    )
    assert not (base / "made").exists()


def test_file_info_reports_what_is_there_without_failing(tree, tmp_path):
    out, _ = run_root(
        [
            node("a", "file.info", values={"path": "docs"}),
            node("b", "file.info", values={"path": "nope"}),
        ],
        [link("a", "is_folder", "out", "f"), link("b", "exists", "out", "e")],
        [sock("f", "bool"), sock("e", "bool")],
        tmp_path,
    )
    assert out == {"f": True, "e": False}


def test_on_demand_outputs_are_computed_only_when_used_and_cached_apart(tmp_path):
    calls = []

    @node_decorator("test.lazy")
    class Lazy(Node):
        x = Input(float)
        cheap = Output(float)
        costly = Output(float, on_demand=True)

        def run(self, x):
            want = self.ctx.output_required("costly")
            calls.append(want)
            return {"cheap": x, **({"costly": x * 10} if want else {})}

    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    reg.register(Lazy)
    cache = ResultCache()
    nodes = [node("l", "test.lazy", values={"x": 2.0})]

    out, _ = run_root(
        nodes, [link("l", "cheap", "out", "a")], [sock("a", "float")], tmp_path, reg, cache
    )
    assert out == {"a": 2.0} and calls == [False]
    # Now Costly is used: the cached result without it can't be reused.
    both = [link("l", "cheap", "out", "a"), link("l", "costly", "out", "b")]
    out, _ = run_root(nodes, both, [sock("a", "float"), sock("b", "float")], tmp_path, reg, cache)
    assert out == {"a": 2.0, "b": 20.0} and calls == [False, True]
    run_root(nodes, both, [sock("a", "float"), sock("b", "float")], tmp_path, reg, cache)
    assert calls == [False, True]
    desc = {n["id"]: n for n in reg.descriptor()["nodes"]}["test.lazy"]
    assert desc["outputs"][1]["on_demand"] is True


def test_a_name_from_outside_is_made_safe():
    from jig.files import NAME_BYTES, safe_file_name

    assert safe_file_name("report.pdf") == "report.pdf"
    assert safe_file_name("..\\..\\evil/../x.txt") == "x.txt"
    assert safe_file_name("a\x00b\x1f.txt") == "ab.txt"
    assert safe_file_name("invoice‮gpj.exe") == "invoicegpj.exe"
    assert safe_file_name("zero​width﻿.txt") == "zerowidth.txt"
    assert safe_file_name("👩‍💻 notes.md") == "👩‍💻 notes.md"
    assert safe_file_name('a<b>:c"|?*.txt') == "a_b__c____.txt"
    assert safe_file_name(" .hidden. ") == "hidden"
    assert safe_file_name("\x00..", "attachment") == "attachment"
    long = safe_file_name("é" * 300 + ".pdf")
    assert long.endswith(".pdf") and len(long.encode()) <= NAME_BYTES
    assert "�" not in long
