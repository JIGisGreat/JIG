"""The Run Workflow node: waiting for its run and lending its turn
(docs/graph/execution/run-queue.md#run-priority)."""

from __future__ import annotations

from helpers import OUT, group, link, node, sock, state
from test_automations import app_client, doubler, queue, save, wait_done


def caller(key: str, wait: bool = True, inputs: dict | None = None) -> dict:
    return group(
        [
            node(
                "rw",
                "workflows.run",
                values={
                    "workflow": key,
                    "inputs": {"X": 5} if inputs is None else inputs,
                    "wait": wait,
                },
            ),
            OUT,
        ],
        [link("rw", "results", "out", "r")],
        outputs=[sock("r", "json", "Results")],
    )


def test_run_workflow_waits_for_its_run_and_outputs_the_results(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        body = c.post(
            "/api/run",
            json={
                "workflow": {
                    "id": "caller",
                    "name": "Caller",
                    "root": "root",
                    "groups": {"root": caller(key)},
                }
            },
        ).json()
        parent = body["run"]
        assert wait_done(c, parent)["status"] == "succeeded"
        (child,) = [r for r in queue(c).values() if r["id"] != parent]
        assert child["source"]["kind"] == "run" and child["source"]["run"] == parent
        assert child["source"]["label"] == "Run Workflow"
        result = [e for e in state(c).log.entries if e["level"] == "result"][-1]
        assert result["outputs"][0]["value"] == {"Result": 10.0}


def test_a_waiting_run_lends_its_turn_to_the_run_it_waits_for(tmp_path):
    """A slow run waited for can't take the light slot: it goes next in the main slot, which the
    waiting run gives up, rather than the two deadlocking."""
    with app_client(tmp_path) as c:
        echo = group(
            [node("cmd", "system.run_command", values={"command": "echo hi"}), OUT],
            [link("cmd", "stdout", "out", "r")],
            outputs=[sock("r", "string", "Out")],
        )
        key = save(c, "echo", "Echo", echo)
        body = c.post(
            "/api/run",
            json={
                "workflow": {
                    "id": "caller",
                    "name": "Caller",
                    "root": "root",
                    "groups": {"root": caller(key, inputs={})},
                }
            },
        ).json()
        assert body["ok"], body
        parent = body["run"]
        done = wait_done(c, parent)
        assert done["status"] == "succeeded", done
        (child,) = [r for r in queue(c).values() if r["id"] != parent]
        assert child["reason"] == "needed by “Caller”" and child["slot"] is None
        result = [e for e in state(c).log.entries if e["level"] == "result"][-1]
        assert result["outputs"][0]["value"] == {"Out": "hi\n"}


def test_run_workflow_refuses_to_start_a_run_of_itself(tmp_path):
    with app_client(tmp_path) as c:
        save(c, "loop", "Loop", caller("lib:loop:root"))
        body = c.post(
            "/api/run",
            json={"workflow": c.get("/api/workflows/loop").json()},
        ).json()
        done = wait_done(c, body["run"])
        assert done["status"] == "failed"
        assert "would start a run of itself" in done["error"]["message"]


def test_run_workflow_without_waiting_and_with_an_unknown_input(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        d = {"id": "c", "name": "C", "root": "root", "groups": {"root": caller(key, wait=False)}}
        run_id = c.post("/api/run", json={"workflow": d}).json()["run"]
        assert wait_done(c, run_id)["status"] == "succeeded"
        bad = {**d, "groups": {"root": caller(key, inputs={"Nope": 1})}}
        run_id = c.post("/api/run", json={"workflow": bad}).json()["run"]
        done = wait_done(c, run_id)
        assert "has no input “Nope” (its inputs: X)" in done["error"]["message"]
