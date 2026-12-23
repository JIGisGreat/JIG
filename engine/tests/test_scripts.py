"""The Python Script node and output item lists (docs/nodes/python-script.md,
docs/graph/nodes/item-lists.md#output-items)."""

from __future__ import annotations

import asyncio
import sys
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import SETTINGS, group, link, node, sock, workflow
from test_activity import activity
from test_evaluation import registry
from test_operations import doc, root, run
from test_process import client

from jig import default_registry, scripts
from jig.compiler import compile_workflow
from jig.context import RunEnv
from jig.executor import Executor, NodeError
from jig.node import Items, Node, Output
from jig.node import node as node_type
from jig.registry import RegistryError


def script(
    c: TestClient,
    values: dict,
    inputs: list[tuple[str, str, Any]] = (),  # type: ignore[assignment]
    outputs: list[tuple[str, str]] = (),  # type: ignore[assignment]
) -> dict:
    """Run one Python Script with Mode Code (unless `values` says otherwise), its inputs as
    (name, type, value) and its outputs as (name, type), each output linked to the Output as
    it's named, Standard Output as `stdout` and Folder as `folder`. Outputs are by name, or
    {error}."""
    n = node(
        "n",
        "system.python_script",
        values={"mode": "code", **values},
        items={
            "inputs": [
                {"id": f"i{k}", "name": nm, "type": t} for k, (nm, t, _) in enumerate(inputs)
            ],
            "outputs": [
                {"id": f"o{k}", "name": nm, "type": t} for k, (nm, t) in enumerate(outputs)
            ],
        },
    )
    n["values"].update({f"i{k}": v for k, (_, _, v) in enumerate(inputs)})
    links = [link("n", f"o{k}", "out", nm) for k, (nm, _) in enumerate(outputs)]
    socks = [sock(nm, t) for nm, t in outputs]
    d = doc(
        "py",
        "Scripts",
        root(
            [n],
            [*links, link("n", "stdout", "out", "stdout"), link("n", "folder", "out", "folder")],
            [*socks, sock("stdout", "string"), sock("folder", "string")],
        ),
    )
    return run(c, d)["outputs"]


def test_a_script_gets_its_inputs_as_variables_and_gives_its_outputs(tmp_path):
    with client(tmp_path) as c:
        r = script(
            c,
            {"code": "total = count * 3\nlabel = Name_001.upper()\nprint('done')\n"},
            [("count", "int", 2), ("Name.001", "string", "jig")],
            [("total", "int"), ("label", "string")],
        )
        assert r == {
            "total": 6,
            "label": "JIG",
            "stdout": "done\n",
            "folder": str(tmp_path / "files"),
        }
        # Values arrive and leave as their types: a float output from an int, a list, a dict.
        r = script(
            c,
            {"code": "x = 1\npoint = [v * 2 for v in vec]\ndata = {'n': len(items)}\n"},
            [("vec", "vector3", [1, 2, 3]), ("items", "json", ["a", "b"])],
            [("x", "float"), ("point", "vector3"), ("data", "json")],
        )
        assert r["x"] == 1.0 and isinstance(r["x"], float)
        assert (r["point"], r["data"]) == ([2.0, 4.0, 6.0], {"n": 2})
        # A set and anything with tolist() (a NumPy array) give lists; sys.exit(0) still ends it.
        r = script(c, {"code": "import sys\ns = {1}\nsys.exit(0)\n"}, [], [("s", "json")])
        assert r["s"] == [1]


def test_a_script_file_runs_as_python_would_run_it(tmp_path):
    with client(tmp_path) as c:
        tools = tmp_path / "files" / "tools"
        tools.mkdir(parents=True)
        (tools / "helper.py").write_text("def twice(x):\n    return x * 2\n")
        (tools / "main.py").write_text(
            "import os, sys\nfrom helper import twice\n"
            "result = twice(n)\nwhere = os.getcwd()\n"
            "main = __name__ == '__main__' and __file__.endswith('main.py')\n"
        )
        (tmp_path / "files" / "work").mkdir()
        r = script(
            c,
            {"mode": "file", "script": "tools/main.py", "folder": "work"},
            [("n", "int", 21)],
            [("result", "int"), ("where", "string"), ("main", "bool")],
        )
        assert r["result"] == 42
        assert r["where"] == r["folder"] == str(tmp_path / "files" / "work")
        assert r["main"] is True
        # The script's folder, not the runner's, is first on sys.path: a script named like a
        # module the runner uses doesn't shadow it.
        (tools / "json.py").write_text("raise ImportError('shadowed')\n")
        r = script(c, {"mode": "file", "script": "tools/main.py"}, [("n", "int", 1)], [])
        assert "error" not in r, r
        r = script(c, {"mode": "file", "script": "tools/missing.py"})
        assert "there's no script" in r["error"]
        assert "give Script a .py file" in script(c, {"mode": "file"})["error"]


def test_a_script_s_errors_say_what_and_where(tmp_path):
    with client(tmp_path) as c:
        r = script(c, {"code": "\n".join(["x = 1", "raise ValueError('nope')"])})
        assert r["error"].endswith("ValueError: nope, at line 2 of the code")
        r = script(c, {"code": "def f(:\n"})
        assert "SyntaxError" in r["error"] and "line 1" in r["error"]
        r = script(c, {"code": "y = 1\n"}, [], [("x", "int")])
        assert "the script didn't set x, for the output x" in r["error"]
        r = script(c, {"code": "x = object()\n"}, [], [("x", "json")])
        assert "x: a object can't be an output's value" in r["error"]
        r = script(c, {"code": "import sys\nsys.exit(3)\n"})
        assert "the script exited with 3" in r["error"]
        r = script(c, {"code": "import time\ntime.sleep(10)\n", "timeout": 0.5})
        assert "the Python code took longer than 0.5 s and was stopped" in r["error"]
        r = script(c, {"code": ""}, [("a b", "int", 1), ("a_b", "int", 2)])
        assert "'a b' and 'a_b' are both the variable a_b" in r["error"]
        # The traceback streams onto the node, without the runner's own frames.
        body = c.post(
            "/api/run",
            json={
                "workflow": doc(
                    "py",
                    "Scripts",
                    root(
                        [node("n", "system.python_script", values={"mode": "code", "code": "1/0"})],
                        [link("n", "stdout", "out", "o")],
                        [sock("o", "string")],
                    ),
                )
            },
        ).json()
        streamed = ""
        with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
            while (e := ws.receive_json())["type"] != "done":
                if e["type"] == "node_stream":
                    streamed += e["text"]
        assert "ZeroDivisionError" in streamed and "script_runner" not in streamed


def test_a_script_runs_with_the_python_it_s_given(tmp_path):
    with client(tmp_path) as c:
        venv = tmp_path / "files" / "env" / "bin"
        venv.mkdir(parents=True)
        (venv / "python").symlink_to(sys.executable)
        code = {"code": "import sys\nexe = sys.executable\n"}
        r = script(c, {**code, "python": "env"}, [], [("exe", "string")])
        assert r["exe"] == str(venv / "python")
        r = script(c, {**code, "python": "env/bin/python"}, [], [("exe", "string")])
        assert r["exe"] == str(venv / "python")
        assert script(c, {**code, "python": ""}, [], [("exe", "string")])["exe"] == sys.executable
        assert "on the PATH" in script(c, {**code, "python": "no-such-python-x"})["error"]
        (tmp_path / "files" / "empty").mkdir()
        assert "not a virtual environment" in script(c, {**code, "python": "empty"})["error"]
        assert "no Python at" in script(c, {**code, "python": "/no/such/python"})["error"]


def test_a_script_run_is_logged(tmp_path):
    with client(tmp_path) as c:
        script(c, {"code": "pass"})
    assert any("Ran the Python code with" in e.get("message", "") for e in activity(tmp_path))


def test_variable_names():
    assert scripts.variable("Value.001") == "Value_001"
    assert scripts.variable("2nd") == "_2nd"
    assert scripts.variable("class") == "class_"
    assert scripts.variable("my value") == "my_value"
    with pytest.raises(scripts.ScriptError):
        scripts.variables(["a.b", "a b"], "inputs")


def test_output_items_are_sockets_a_link_can_come_from():
    reg = default_registry()
    desc = next(d for d in reg.descriptor()["nodes"] if d["id"] == "system.python_script")
    outputs = next(lst for lst in desc["items"] if lst["id"] == "outputs")
    assert outputs["output"] is True
    assert "output" not in next(lst for lst in desc["items"] if lst["id"] == "inputs")

    items = {"outputs": [{"id": "o1", "name": "count", "type": "int"}]}
    wf = workflow(
        {
            "root": group(
                [node("s", "system.python_script", items=items), node("out", "core.group_output")],
                [link("s", "o1", "out", "r")],
                outputs=[sock("r", "string")],
            )
        }
    )
    plan = compile_workflow(wf, reg)
    assert plan.ok, plan.issues
    # An int item into a string socket converts, as any output's link does.
    assert plan.outputs["r"].chain == ("int", "string")
    assert plan.nodes["s"].outputs == {"stdout": "string", "folder": "string", "o1": "int"}
    assert plan.nodes["s"].output_items == {"outputs": [("o1", "count", "int")]}
    assert "outputs" not in plan.nodes["s"].items

    # Run to Here shows every output, items too.
    plan = compile_workflow(wf, reg, viewer="s")
    assert [p.id for p in plan.probes] == ["stdout", "folder", "o1"]

    # A link from an item that isn't there is an issue.
    wf.groups["root"].links[0].from_ = ("s", "gone")
    assert any("has no output “gone”" in i.message for i in compile_workflow(wf, reg).issues)


def test_a_node_tool_gives_its_output_items():
    from jig.agents import ToolEntry, node_tool

    reg = default_registry()
    entry = ToolEntry.model_validate(
        {
            "kind": "node",
            "ref": "system.python_script",
            "items": {
                "inputs": [{"id": "i1", "name": "text", "type": "string"}],
                "outputs": [{"id": "o1", "name": "words", "type": "int"}],
            },
        }
    )
    tool = node_tool(reg.nodes["system.python_script"], reg, entry)
    assert ("o1", "words", "int") in tool.outputs
    params = tool.schema()["function"]["parameters"]["properties"]
    assert "text" in params and "words" not in params


def test_an_output_list_is_named_and_typed_by_hand():
    @node_type("test.numbered_outputs")
    class Numbered(Node):
        outs = Items(types=["int"], numbered=True, output=True)

        def run(self, outs):
            return {"outs": {}}

    with pytest.raises(RegistryError, match="is outputs"):
        registry(Numbered)

    @node_type("test.clash")
    class Clash(Node):
        outs = Output(int)
        more = Items(types=["int"], id="outs", output=True)

        def run(self, outs):
            return {}

    with pytest.raises(RegistryError, match="must be unique"):
        registry(Clash)


def test_run_must_return_an_output_list_s_items(tmp_path):
    @node_type("test.gives")
    class Gives(Node):
        outs = Items(types=["int", "string"], output=True)

        def run(self, outs):
            assert outs == {"a": "int", "b": "string"}
            return {"outs": {"a": 1}}

    reg = registry(Gives)
    items = {
        "outs": [
            {"id": "x", "name": "a", "type": "int"},
            {"id": "y", "name": "b", "type": "string"},
        ]
    }
    wf = workflow(
        {
            "root": group(
                [node("g", "test.gives", items=items), node("out", "core.group_output")],
                [link("g", "x", "out", "r")],
                outputs=[sock("r", "int")],
            )
        }
    )
    plan = compile_workflow(wf, reg)
    assert plan.ok, plan.issues
    env = RunEnv(files=tmp_path / "f", settings=SETTINGS, tmp_root=tmp_path / "t")
    with pytest.raises(NodeError, match=r"did not return items \['b'\]"):
        asyncio.run(Executor(plan, lambda e: None, None, env).run())
