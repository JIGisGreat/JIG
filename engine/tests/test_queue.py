"""The run queue (docs/graph/execution/run-queue.md)."""

import asyncio

from helpers import OUT, group, link, node, sock, workflow

from jig import Input, Node, Output, Registry
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.context import CALLING
from jig.log import EngineLog
from jig.nodes import BUILTIN_MODULES
from jig.runs import RunManager

GATES: dict[str, asyncio.Event] = {}


@node_decorator("test.gate", cache=False)
class Gate(Node):
    """Waits until the test opens the gate named by `name`."""

    name = Input(str)
    value = Output(float)

    async def run(self, name):
        await GATES[name].wait()
        self.ctx.log(f"gate {name} opened")
        return {"value": 1.0}


SAW: list[object] = []


@node_decorator("test.calling", cache=False)
class Calling(Node):
    """Keeps the model's call it runs inside, if any."""

    value = Output(float)

    def run(self):
        SAW.append(CALLING.get())
        return {"value": 1.0}


def registry() -> Registry:
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    reg.register(Gate)
    reg.register(Calling)
    return reg


def gated(name: str):
    wf = workflow(
        {
            "root": group(
                [node("g", "test.gate", values={"name": name}, ui={"label": "Gate"}), OUT],
                [link("g", "value", "out", "r")],
                outputs=[sock("r", "float", "Result")],
            )
        }
    )
    plan = compile_workflow(wf, registry())
    assert plan.ok, plan.issues
    return plan


def test_runs_execute_one_at_a_time_in_order():
    async def go():
        GATES.update(a=asyncio.Event(), b=asyncio.Event())
        runs = RunManager(log=EngineLog())
        first = runs.submit(gated("a"), workflow={"id": "a", "name": "A"})
        second = runs.submit(gated("b"), workflow={"id": "b", "name": "B"})
        await asyncio.sleep(0.01)
        assert (first.status, second.status) == ("running", "queued")
        assert first.summary()["current"]["label"] == "Gate"
        GATES["b"].set()  # the second can't overtake the first
        await asyncio.sleep(0.01)
        assert second.status == "queued"
        GATES["a"].set()
        await runs.idle()
        assert (first.status, second.status) == ("succeeded", "succeeded")
        assert first.started_at is not None and second.started_at is not None
        assert first.started_at <= second.started_at
        assert second.summary()["done"] == second.summary()["total"] == 1

    asyncio.run(go())


def test_cancelling_a_queued_run_takes_it_off_the_queue():
    async def go():
        GATES.update(c=asyncio.Event(), d=asyncio.Event())
        runs = RunManager(log=EngineLog())
        first = runs.submit(gated("c"))
        second = runs.submit(gated("d"))
        await asyncio.sleep(0.01)
        assert runs.cancel(second.id)
        assert second.status == "cancelled" and second.events[-1]["type"] == "done"
        assert runs.cancel(first.id)  # and the running one stops
        await runs.idle()
        assert first.status == "cancelled"
        assert not runs.cancel(first.id)
        runs.clear_finished()
        assert runs.summaries() == []

    asyncio.run(go())


def test_cancel_all_stops_the_runs_queued_together_and_no_others():
    async def go():
        GATES.update(e=asyncio.Event())
        runs = RunManager(log=EngineLog())
        batch = [runs.submit(gated("e"), batch="b1") for _ in range(3)]
        other = runs.submit(gated("e"))
        await asyncio.sleep(0.01)
        assert batch[0].status == "running" and batch[0].summary()["batch"] == "b1"
        # From any of them, the running one included; none of the rest starts in its place.
        assert runs.cancel(batch[1].id, batch=True)
        await asyncio.sleep(0.01)
        assert [r.status for r in batch] == ["cancelled"] * 3
        assert other.status == "running" and "batch" not in other.summary()
        GATES["e"].set()
        await runs.idle()
        assert other.status == "succeeded"

    asyncio.run(go())


def test_a_run_started_inside_a_models_call_isnt_in_that_call():
    """Run Workflow inside a tool call starts a run of its own, whose nodes aren't asked about
    as the call's are (docs/ai/tools/asking-before-reading.md)."""
    wf = workflow(
        {
            "root": group(
                [node("c", "test.calling"), OUT],
                [link("c", "value", "out", "r")],
                outputs=[sock("r", "float", "Result")],
            )
        }
    )
    plan = compile_workflow(wf, registry())
    assert plan.ok, plan.issues

    async def go():
        runs = RunManager(log=EngineLog())
        token = CALLING.set(object())
        try:
            run = runs.submit(plan)
        finally:
            CALLING.reset(token)
        await runs.idle()
        assert run.status == "succeeded"

    SAW.clear()
    asyncio.run(go())
    assert SAW == [None]
