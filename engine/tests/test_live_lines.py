"""The line a live run leaves in Info (docs/graph/execution/caching-and-live-runs.md#live-runs):
one per burst of an area's workflow, the last's, written once it's quiet, or as the engine stops,
and none when the last failed or had a Viewer."""

import asyncio

from helpers import OUT, group, link, node, sock, workflow
from test_live_runs import registry

from jig import Node, Output, Registry
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.compiler import compile_workflow
from jig.log import EngineLog
from jig.runs import RunManager, outcome


@node_decorator("test.fail")
class Fail(Node):
    value = Output(float)

    def run(self):
        raise ValueError("no")


def lines_registry() -> Registry:
    reg = registry()
    reg.register(Fail)
    return reg


def math_branches():
    wf = workflow(
        {
            "root": group(
                [
                    node("a", "math.math", values={"a": 1.0, "b": 2.0}),
                    node("b", "math.math", values={"a": 1.0, "b": 2.0}),
                    OUT,
                ],
                [link("a", "result", "out", "a"), link("b", "result", "out", "b")],
                outputs=[sock("a", "float"), sock("b", "float")],
            )
        }
    )
    return compile_workflow(wf, lines_registry())


def test_a_live_run_with_no_viewer_leaves_one_line_in_info(monkeypatch):
    monkeypatch.setattr(outcome, "QUIET", 0.05)

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        plan = math_branches()
        outputs = [{"id": "a", "name": "A", "type": "float"}, {"id": "b", "name": "B"}]
        workflow = {"id": "w", "name": "Wf"}
        live = runs.submit(plan, workflow=workflow, outputs=outputs, live="w:area")
        await runs.idle()
        assert not [e for e in log.entries if e.get("run") == live.id]  # it waits to be quiet
        await asyncio.sleep(0.2)
        lines = [e for e in log.entries if e.get("run") == live.id]
        assert len(lines) == 1 and lines[0]["level"] == "info"
        assert "Live run of “Wf” finished" in lines[0]["message"]
        assert "B = 3" in lines[0]["message"]
        # Nothing else of the run is recorded.
        assert not [e for e in log.entries if e.get("type") == "run"]

    asyncio.run(go())


def test_a_burst_of_live_runs_leaves_one_line_the_last_ones(monkeypatch):
    monkeypatch.setattr(outcome, "QUIET", 0.15)

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        outputs = [{"id": "a", "name": "A", "type": "float"}]
        made = []
        for _ in range(5):  # one after another, as a value is dragged
            made.append(runs.submit(math_branches(), outputs=outputs, live="w:area"))
            await runs.idle()
        await asyncio.sleep(0.5)
        lines = [e for e in log.entries if "Live run of" in e.get("message", "")]
        assert len(lines) == 1 and lines[0]["run"] == made[-1].id

    asyncio.run(go())


def failing():
    wf = workflow(
        {
            "root": group(
                [node("f", "test.fail"), OUT],
                [link("f", "value", "out", "a")],
                outputs=[sock("a", "float")],
            )
        }
    )
    return compile_workflow(wf, lines_registry())


def test_a_failure_after_a_success_drops_the_success_line(monkeypatch):
    monkeypatch.setattr(outcome, "QUIET", 0.15)

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        outputs = [{"id": "a", "name": "A", "type": "float"}]
        wf = {"id": "w", "name": "Wf"}
        runs.submit(math_branches(), workflow=wf, outputs=outputs, live="w:area")
        await runs.idle()
        bad = runs.submit(failing(), workflow=wf, outputs=outputs, live="w:area")
        await runs.idle()
        assert bad.status == "failed"
        await asyncio.sleep(0.5)
        assert not [e for e in log.entries if "Live run of" in e.get("message", "")]

    asyncio.run(go())


def test_another_workflow_in_the_area_keeps_the_first_ones_line(monkeypatch):
    monkeypatch.setattr(outcome, "QUIET", 0.15)

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        outputs = [{"id": "a", "name": "A", "type": "float"}]
        for wf in ({"id": "w", "name": "One"}, {"id": "v", "name": "Two"}):
            runs.submit(math_branches(), workflow=wf, outputs=outputs, live="w:area")
            await runs.idle()
        await asyncio.sleep(0.5)
        lines = [e["message"] for e in log.entries if "Live run of" in e.get("message", "")]
        assert len(lines) == 2 and "“One”" in lines[0] and "“Two”" in lines[1]

    asyncio.run(go())


def test_a_waiting_line_is_written_as_the_engine_stops(monkeypatch):
    monkeypatch.setattr(outcome, "QUIET", 60)

    async def go():
        log = EngineLog()
        runs = RunManager(cache=ResultCache(), log=log)
        outputs = [{"id": "a", "name": "A", "type": "float"}]
        live = runs.submit(math_branches(), outputs=outputs, live="w:area")
        await runs.idle()
        assert not [e for e in log.entries if e.get("run") == live.id]
        outcome.flush_live()
        assert len([e for e in log.entries if e.get("run") == live.id]) == 1
        assert not outcome._waiting

    asyncio.run(go())
