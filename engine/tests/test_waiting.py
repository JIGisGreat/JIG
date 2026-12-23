"""Wait For's timed waits: For a Duration and Until a Time, lending the run's turn meanwhile
(docs/nodes/dates.md#waiting-a-while)."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta

from helpers import OUT, group, link, node, sock
from test_automations import app_client, queue, wait_done

from jig import default_registry
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.executor import Executor

REG = default_registry()


def waiting(**values) -> dict:
    """The run's workflow: Wait For passing "x" on after waiting as `values` say."""
    doc = group(
        [node("w", "logic.wait_for", values={"value": "x", **values}), OUT],
        [link("w", "value", "out", "r")],
        outputs=[sock("r", "string", "R")],
    )
    return {"id": "waiting", "name": "Waiting", "root": "root", "groups": {"root": doc}}


def start(c, **values) -> str:
    body = c.post("/api/run", json={"workflow": waiting(**values)}).json()
    assert body["ok"], body
    return body["run"]


def finished_at(run: dict) -> float:
    return run["started_at"] + run["duration_ms"] / 1000


def test_a_wait_for_a_duration_lends_its_turn_and_passes_its_value_on(tmp_path):
    with app_client(tmp_path) as c:
        slow = start(c, wait="duration", duration=0.6)
        while queue(c)[slow].get("waiting_for") != "time":
            time.sleep(0.02)
        assert queue(c)[slow]["current"]["message"].startswith("Until ")
        quick = start(c)  # the main slot's free: it goes while the first waits
        assert wait_done(c, quick)["status"] == "succeeded"
        assert wait_done(c, slow)["status"] == "succeeded"
        runs = queue(c)
        assert finished_at(runs[quick]) < finished_at(runs[slow])
        assert runs[slow]["duration_ms"] >= 600


def test_a_wait_until_a_time_waits_till_then_and_a_time_past_not_at_all(tmp_path):
    with app_client(tmp_path) as c:
        soon = (datetime.now().astimezone() + timedelta(seconds=0.5)).isoformat()
        run = start(c, wait="time", until=soon)
        assert wait_done(c, run)["status"] == "succeeded"
        assert queue(c)[run]["duration_ms"] >= 300  # the clock's to the microsecond
        past = start(c, wait="time", until="2026-01-01T09:30")
        assert wait_done(c, past)["status"] == "succeeded"
        assert queue(c)[past]["duration_ms"] < 300
        empty = wait_done(c, start(c, wait="time", until=" "))
        assert empty["status"] == "failed" and "needs a Time" in empty["error"]["message"]


def test_a_duration_of_zero_and_until_done_go_on_at_once(tmp_path):
    with app_client(tmp_path) as c:
        for values in ({"wait": "duration", "duration": 0.0}, {"duration": 5.0}):
            run = start(c, **values)
            assert wait_done(c, run)["status"] == "succeeded"
            assert queue(c)[run]["duration_ms"] < 1000


def test_a_timed_wait_without_the_engine_just_waits():
    plan = compile_workflow(Workflow.model_validate(waiting(wait="duration", duration=0.2)), REG)
    started = time.perf_counter()
    assert asyncio.run(Executor(plan, lambda _: None).run()) == {"r": "x"}
    assert time.perf_counter() - started >= 0.2
