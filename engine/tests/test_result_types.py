"""Run to Here's and a Viewer's results in Info keep their socket types, so a chart or a
picture is drawn as one (QA-61)."""

import asyncio

from helpers import OUT, group, link, node, sock, workflow
from test_live_runs import registry

from jig.cache import ResultCache
from jig.compiler import compile_workflow
from jig.log import EngineLog
from jig.runs import RunManager


def results(viewer: str, kind: str = "math.math"):
    wf = workflow(
        {
            "root": group(
                [node("m", kind, values={"a": 1.0, "b": 2.0}), node("p", "utility.preview"), OUT],
                [link("m", "result", "p", "value"), link("m", "result", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    )
    plan = compile_workflow(wf, registry(), viewer=viewer)
    assert plan.ok, plan.issues

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        runs.submit(plan, workflow={"id": "w", "name": "Wf"})
        await runs.idle()
        return [e for e in log.entries if e["level"] == "result"], log

    return asyncio.run(go())[0]


def test_run_to_here_results_have_their_socket_type():
    (entry,) = results("m")
    assert [o["type"] for o in entry["outputs"]] == ["float"]


def test_a_viewers_result_has_its_sources_type():
    (entry,) = results("p")
    assert entry["outputs"][0]["type"] == "float"


def test_a_workflow_with_no_output_node_says_so_in_its_result():
    wf = workflow({"root": group([node("m", "math.math", values={"a": 1.0, "b": 2.0})], [])})
    plan = compile_workflow(wf, registry())

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        runs.submit(plan, workflow={"id": "w", "name": "Wf"})
        await runs.idle()
        return [e for e in log.entries if e["level"] == "result"]

    (entry,) = asyncio.run(go())
    assert entry["outputs"] == [] and entry["no_output_node"] is True
