"""Run sources and priority (docs/graph/execution/run-queue.md#run-priority)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

from helpers import OUT, group, link, node, sock, workflow

from jig import Input, Node, Output, Registry
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.log import EngineLog
from jig.nodes import BUILTIN_MODULES
from jig.runs import BACKGROUND, INTERACTIVE, Choice, QueueRules, RunManager, choose
from jig.settings import Settings

RULES = QueueRules(max_wait=300, pass_limit=3, light_slots=1)


def fake(name: str, klass: str = INTERACTIVE, queued: float = 0, quick: bool = True, **kw) -> Any:
    """A made-up run: only what `choose` reads."""
    return SimpleNamespace(
        name=name,
        klass=klass,
        queued_at=queued,
        quick=quick,
        passed=kw.get("passed", 0),
        run_next=kw.get("run_next", False),
        needed_by=kw.get("needed_by"),
    )


def pick(waiting: list[Any], now: float) -> Choice:
    choice = choose(waiting, now=now, rules=RULES)
    assert choice is not None
    return choice


GATES: dict[str, asyncio.Event] = {}


@node_decorator("test.gate11", cache=False)
class Gate(Node):
    name = Input(str)
    value = Output(float)

    async def run(self, name):
        await GATES[name].wait()
        return {"value": 1.0}


@node_decorator("test.slow_gate", cache=False, slow=True)
class SlowGate(Node):
    name = Input(str)
    value = Output(float)

    async def run(self, name):
        await GATES[name].wait()
        return {"value": 1.0}


@node_decorator("test.write_gate", cache=False, side_effects="Writes a file")
class WriteGate(Node):
    name = Input(str)
    value = Output(float)

    async def run(self, name):
        await GATES[name].wait()
        return {"value": 1.0}


def registry() -> Registry:
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    reg.register(Gate)
    reg.register(SlowGate)
    reg.register(WriteGate)
    return reg


def gated(name: str, type_: str = "test.gate11"):
    wf = workflow(
        {
            "root": group(
                [node("g", type_, values={"name": name}), OUT],
                [link("g", "value", "out", "r")],
                outputs=[sock("r", "float", "Result")],
            )
        }
    )
    plan = compile_workflow(wf, registry())
    assert plan.ok, plan.issues
    return plan


def test_interactive_runs_go_before_background_ones():
    bg = fake("bg", BACKGROUND, queued=0)
    mine = fake("mine", queued=10)
    choice = pick([bg, mine], now=20)
    assert choice.run is mine


def test_a_background_run_that_waited_too_long_goes_first_and_says_why():
    bg = fake("Morning summary", BACKGROUND, queued=0)
    mine = fake("mine", queued=10)
    choice = pick([bg, mine], now=301)
    assert choice.run is bg and str(choice.reason) == "has waited 5 min"


def test_quick_runs_pass_slow_ones_a_few_times_at_most():
    slow = fake("slow", quick=False, queued=0)
    quick = fake("quick", queued=5)
    choice = pick([slow, quick], now=10)
    assert choice.run is quick and str(choice.reason) == "quick" and choice.passed == [slow]
    slow.passed = 3
    assert pick([slow, quick], now=10).run is slow
    slow.passed = 0  # nor once it has waited the maximum
    assert pick([slow, quick], now=400).run is slow


def test_a_run_another_is_waiting_for_goes_first_then_run_next():
    waiter = fake("Parent")
    a, b, c = fake("a"), fake("b", run_next=True), fake("c", BACKGROUND, needed_by=waiter)
    choice = pick([a, b, c], now=0)
    assert choice.run is c and str(choice.reason) == "needed by “Parent”"
    c.needed_by = None
    choice = pick([a, b, c], now=0)
    assert choice.run is b and str(choice.reason) == "moved up"


def test_nothing_waiting_chooses_nothing():
    assert choose([], now=0, rules=RULES) is None


def test_a_light_run_goes_beside_a_slow_one_but_not_beside_a_light_one():
    async def go():
        GATES.update({k: asyncio.Event() for k in "abcd"})
        runs = RunManager(log=EngineLog())
        slow = runs.submit(gated("a", "test.slow_gate"))
        light = runs.submit(gated("b"))
        await asyncio.sleep(0.01)
        assert (slow.status, slow.slot, light.status, light.slot) == (
            "running",
            "main",
            "running",
            "light",
        )
        assert slow.summary()["light"] is False and light.summary()["light"] is True
        GATES["a"].set()
        GATES["b"].set()
        await runs.idle()
        first = runs.submit(gated("c"))
        second = runs.submit(gated("d"))
        await asyncio.sleep(0.01)
        assert (first.status, second.status) == ("running", "queued")
        GATES["c"].set()
        GATES["d"].set()
        await runs.idle()
        assert second.status == "succeeded"

    asyncio.run(go())


def test_runs_with_side_effects_keep_to_the_main_slot_so_they_never_overlap():
    async def go():
        GATES.update({k: asyncio.Event() for k in "stuv"})
        runs = RunManager(log=EngineLog(), rules=lambda: QueueRules(light_slots=2))
        runs.submit(gated("s", "test.slow_gate"))
        write1 = runs.submit(gated("t", "test.write_gate"))
        write2 = runs.submit(gated("u", "test.write_gate"))
        light = runs.submit(gated("v"))
        await asyncio.sleep(0.01)
        # Room for two beside the slow run, but only the run that writes nothing takes it.
        assert (write1.light, write1.quick, light.light) == (False, True, True)
        assert (write1.status, write2.status, light.slot) == ("queued", "queued", "light")
        GATES["s"].set()
        GATES["v"].set()
        await asyncio.sleep(0.01)
        assert (write1.slot, write2.status) == ("main", "queued")
        GATES["t"].set()
        await asyncio.sleep(0.01)
        assert (write1.status, write2.slot) == ("succeeded", "main")
        GATES["u"].set()
        await runs.idle()

    asyncio.run(go())


def test_light_slots_can_be_turned_off():
    async def go():
        GATES.update(e=asyncio.Event(), f=asyncio.Event())
        runs = RunManager(log=EngineLog(), rules=lambda: QueueRules(light_slots=0))
        slow = runs.submit(gated("e", "test.slow_gate"))
        light = runs.submit(gated("f"))
        await asyncio.sleep(0.01)
        assert (slow.status, light.status) == ("running", "queued")
        GATES["e"].set()
        GATES["f"].set()
        await runs.idle()

    asyncio.run(go())


def test_run_next_puts_a_waiting_run_first():
    async def go():
        GATES.update({k: asyncio.Event() for k in "ghi"})
        runs = RunManager(log=EngineLog(), rules=lambda: QueueRules(light_slots=0))
        running = runs.submit(gated("g"))
        older = runs.submit(gated("h"))
        newer = runs.submit(gated("i"))
        assert runs.move_next(newer.id)
        assert not runs.move_next(running.id)  # not waiting
        for k in "ghi":
            GATES[k].set()
        await runs.idle()
        assert newer.started_at is not None and older.started_at is not None
        assert newer.started_at <= older.started_at
        assert newer.reason["reason"] == "moved up"

    asyncio.run(go())


def test_queue_rules_come_from_settings():
    s = Settings.from_env(
        {"JIG_RUN_MAX_WAIT": "60", "JIG_RUN_PASS_LIMIT": "5", "JIG_LIGHT_RUNS": "x"}
    )
    assert (s.run_max_wait, s.run_pass_limit, s.light_runs) == (60, 5, 1)
