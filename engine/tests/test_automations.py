"""Automations (docs/automation/automations.md): made, listed, changed and run through the engine,
their runs, and their nodes."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from helpers import IN, OUT, group, link, node, sock, state

from jig.app import create_app
from jig.automations import Automation, Trigger
from jig.paths import Paths
from jig.runs import BACKGROUND, INTERACTIVE


def app_client(tmp_path) -> TestClient:
    return TestClient(
        create_app(
            static_dir=tmp_path / "none", paths=Paths.under(tmp_path), environ={}, log_stderr=False
        )
    )


def save(c: TestClient, wf_id: str, name: str, g: dict, asset: bool = True) -> str:
    if asset:
        g = {**g, "asset": {}}
    doc = {"id": wf_id, "name": name, "root": "root", "groups": {"root": g}}
    assert c.put(f"/api/workflows/{wf_id}", json=doc).status_code == 200
    return f"lib:{wf_id}:root"


def doubler() -> dict:
    """x → x * 2, as an asset."""
    return group(
        [IN, node("m", "math.math", values={"operation": "multiply", "b": 2}), OUT],
        [link("in", "x", "m", "a"), link("m", "result", "out", "r")],
        inputs=[sock("x", "float", "X", 1.0)],
        outputs=[sock("r", "float", "Result")],
    )


def wait_done(c: TestClient, run_id: str) -> dict:
    with c.websocket_connect(f"/api/runs/{run_id}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            pass
    return e


def queue(c: TestClient) -> dict[str, dict]:
    return {r["id"]: r for r in c.get("/api/queue").json()["runs"]}


def test_automations_are_created_listed_changed_and_deleted(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        made = c.post(
            "/api/automations",
            json={
                "name": "Nightly",
                "run": {"workflow": key},
                "inputs": {"x": {"value": 4}},
                "triggers": [{"kind": "schedule", "repeat": "cron", "cron": "0 3 * * *"}],
            },
        ).json()
        assert made["summary"] == "By cron: 0 3 * * *"
        assert made["target"]["name"] == "Doubler" and made["target"]["inputs"][0]["id"] == "x"
        assert len(made["triggers"][0]["upcoming"]) == 5 and made["next"] is not None
        stored = json.loads((tmp_path / "data" / "automations" / f"{made['id']}.json").read_text())
        assert stored["triggers"][0] == {
            "id": made["triggers"][0]["id"],
            "kind": "schedule",
            "repeat": "cron",
            "cron": "0 3 * * *",
            "timezone": "",
            "missed": "skip",
        }
        bad = c.patch(
            f"/api/automations/{made['id']}", json={"triggers": [{"repeat": "cron", "cron": "x"}]}
        )
        assert bad.status_code == 400
        changed = c.patch(f"/api/automations/{made['id']}", json={"enabled": False}).json()
        assert changed["enabled"] is False and changed["next"] is None
        listed = c.get("/api/automations").json()
        assert [a["name"] for a in listed["automations"]] == ["Nightly"]
        assert "schedule" in listed["events"]
        # A node's ID suggests it with its triggers in words, and their message to translate.
        (suggested,) = c.get("/api/suggest/automations").json()["items"]
        assert suggested["detail"] == "By cron: 0 3 * * *"
        assert suggested["detail_said"] == made["summary_said"]
        assert c.delete(f"/api/automations/{made['id']}").status_code == 200
        assert c.get(f"/api/automations/{made['id']}").status_code == 404


def test_run_now_runs_with_its_inputs_and_records_its_source(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        a = c.post(
            "/api/automations",
            json={
                "name": "Double",
                "enabled": False,
                "run": {"workflow": key},
                "inputs": {"x": {"value": 21}},
            },
        ).json()
        started = c.post(f"/api/automations/{a['id']}/run").json()
        done = wait_done(c, started["run"])
        assert done["status"] == "succeeded"
        run = queue(c)[started["run"]]
        assert run["source"]["kind"] == "automation" and run["source"]["name"] == "Double"
        assert run["source"]["trigger"]["kind"] == "manual" and run["class"] == INTERACTIVE
        results = [e for e in state(c).log.entries if e["level"] == "result"]
        assert results[-1]["outputs"][0]["value"] == 42.0
        assert results[-1]["origin"]["id"] == a["id"]
        info = c.get(f"/api/automations/{a['id']}").json()
        assert info["last"]["status"] == "succeeded" and info["last"]["run"] == started["run"]


def test_a_failing_automation_says_so_with_a_toast(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "gone", "Gone", doubler())
        a = c.post("/api/automations", json={"name": "Lost", "run": {"workflow": key}}).json()
        assert c.delete("/api/workflows/gone").status_code == 200
        target = c.get(f"/api/automations/{a['id']}").json()["target"]
        assert "missing" in target["missing"] and target["missing_said"]["id"]
        started = c.post(f"/api/automations/{a['id']}/run").json()
        assert started["run"] is None and "missing" in started["error"]
        # Why, kept with its message for the editor to translate (docs/architecture/i18n/README.md).
        assert started["error_said"] == target["missing_said"]
        # Run Now's answer is what the editor reports, so the log doesn't toast it as well.
        entry = state(c).log.entries[-1]
        assert entry["level"] == "error" and not entry.get("notify")
        last = c.get(f"/api/automations/{a['id']}").json()["last"]
        assert last["status"] == "failed" and last["error_said"] == started["error_said"]
        # A trigger's run, which nobody asked for, says so with a toast.
        ops = state(c).ops
        a_ = ops.automations.get(a["id"])
        assert a_ is not None
        fired = ops.fire_automation(a_, Trigger(id="t", kind="startup"), {})
        assert fired["run"] is None
        entry = state(c).log.entries[-1]
        assert entry["level"] == "error" and entry["notify"] is True


def test_a_workflow_or_agent_that_doesn_t_exist_isn_t_saved(tmp_path):
    # A model gave Create Automation `lib:default_summarize:root`: saved, it only failed later.
    with app_client(tmp_path) as c:
        key = save(c, "default-summarize", "Summarize Text", doubler())
        wrong = {"name": "Summary", "run": {"workflow": "lib:default_summarize:root"}}
        refused = c.post("/api/automations", json=wrong)
        assert refused.status_code == 400
        assert "no workflow 'lib:default_summarize:root'" in refused.json()["detail"]
        assert f"Did you mean '{key}'?" in refused.json()["detail"]
        nobody = c.post("/api/automations", json={"name": "Ask", "run": {"agent": "agent:nobody"}})
        assert nobody.status_code == 400 and "no agent 'agent:nobody'" in nobody.json()["detail"]
        assert len(c.get("/api/automations").json()["automations"]) == 0
        a = c.post("/api/automations", json={"name": "Summary", "run": {"workflow": key}}).json()
        moved = c.patch(f"/api/automations/{a['id']}", json={"run": {"workflow": "lib:x:root"}})
        assert moved.status_code == 400
        # Once its workflow is gone, it can still be changed, and brought back by undo.
        assert c.delete("/api/workflows/default-summarize").status_code == 200
        renamed = c.patch(f"/api/automations/{a['id']}", json={"name": "Old summary"})
        assert renamed.status_code == 200
        doc = {k: v for k, v in renamed.json().items() if k in ("id", "name", "run", "triggers")}
        assert c.delete(f"/api/automations/{a['id']}").status_code == 200
        assert c.post("/api/automations", json=doc).status_code == 200


def test_an_automation_with_nothing_to_run_is_off_until_it_has_something(tmp_path):
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        every_day = [{"kind": "schedule", "repeat": "days", "days": [0], "times": ["08:00"]}]
        a = c.post("/api/automations", json={"name": "New", "triggers": every_day}).json()
        assert a["enabled"] is False and a["awaiting_run"] is True
        url = f"/api/automations/{a['id']}"
        # Given a workflow the first time, it's on; left with nothing, it stays on.
        given = c.patch(url, json={"run": {"workflow": key}}).json()
        assert given["enabled"] is True and "awaiting_run" not in given
        assert c.patch(url, json={"run": {"workflow": None}}).json()["enabled"] is True
        # Turned off by hand, given a workflow again: it stays off.
        assert c.patch(url, json={"enabled": False}).json()["enabled"] is False
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is False
        # Undo puts the mark back as it was, and then giving it something turns it on again.
        back = c.patch(url, json={"run": {"workflow": None}, "awaiting_run": True}).json()
        assert back["enabled"] is False and back["awaiting_run"] is True
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is True

        # Said outright as it's given, what's said wins, and it never turns itself on after.
        b = c.post("/api/automations", json={"name": "Two", "triggers": every_day}).json()
        url = f"/api/automations/{b['id']}"
        assert c.patch(url, json={"enabled": False}).json()["enabled"] is False
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is False
        assert c.patch(url, json={"name": "Renamed"}).json()["enabled"] is False
        # Made off by a call: said, so never turned on by itself.
        off = {"name": "Off", "triggers": every_day, "enabled": False}
        d = c.post("/api/automations", json=off).json()
        url = f"/api/automations/{d['id']}"
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is False


def test_create_automation_node_leaves_on_unsaid_with_nothing_to_run(tmp_path):
    from test_operations import one

    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        made = one(c, "automations.create", {"name": "Waiting"}, "id")["outputs"]["r"]
        info = c.get(f"/api/automations/{made}").json()
        assert info["enabled"] is False and info["awaiting_run"] is True
        url = f"/api/automations/{made}"
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is True
        # Off is said, so it stays off.
        off = one(c, "automations.create", {"name": "Off", "enabled": False}, "id")["outputs"]["r"]
        url = f"/api/automations/{off}"
        assert c.patch(url, json={"run": {"workflow": key}}).json()["enabled"] is False
        # With a workflow, on.
        on = one(c, "automations.create", {"name": "On", "workflow": key}, "id")["outputs"]["r"]
        assert c.get(f"/api/automations/{on}").json()["enabled"] is True


def test_triggers_start_background_runs_and_skip_while_one_is_going(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        key = save(c, "dbl", "Doubler", doubler())
        a = Automation.model_validate(
            {"name": "Busy", "run": {"workflow": key}, "triggers": [{"kind": "startup"}]}
        )
        ops.create_automation(a.dump())
        startup = a.triggers[0]

        async def fire_twice():
            first = ops.fire_automation(a, startup, {"time": "now"})
            second = ops.fire_automation(a, startup, {"time": "now"})
            run = ops.runs.get(first["run"])
            await run.finished_event.wait()
            return first, second, run

        assert c.portal is not None
        first, second, run = c.portal.call(fire_twice)
        assert run.klass == BACKGROUND and run.source["trigger"]["kind"] == "startup"
        assert second == {
            "run": None,
            "skipped": "its last run hasn't finished",
            # Said beside its English, for the editor to translate
            # (docs/architecture/i18n/README.md).
            "skipped_said": {"id": "its last run hasn't finished", "values": {}},
        }
        statuses = [h["status"] for h in ops.automations.history(a.id)]
        assert statuses == ["skipped", "succeeded"]


def test_event_bindings_take_the_events_data(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        echo = group(
            [IN, OUT],
            [link("in", "t", "out", "r")],
            inputs=[sock("t", "string", "T", "none")],
            outputs=[sock("r", "string", "R")],
        )
        key = save(c, "echo", "Echo", echo)
        a = Automation.model_validate(
            {
                "name": "When",
                "run": {"workflow": key},
                "inputs": {"t": {"kind": "event", "field": "time"}},
            }
        )
        ops.create_automation(a.dump())

        async def fire():
            started = ops.fire_automation(a, Trigger(kind="startup"), {"time": "at nine"})
            run = ops.runs.get(started["run"])
            await run.finished_event.wait()
            return run

        assert c.portal is not None
        run = c.portal.call(fire)
        assert run.outputs == {"r": "at nine"}


def test_operation_nodes_manage_automations(tmp_path):
    from test_operations import one

    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        made = one(
            c,
            "automations.create",
            {
                "name": "By Node",
                "workflow": key,
                "inputs": {"X": 3},
                "triggers": [{"kind": "startup"}],
            },
            "id",
        )
        auto_id = made["outputs"]["r"]
        info = c.get(f"/api/automations/{auto_id}").json()
        assert (
            info["inputs"] == {"x": {"kind": "static", "value": 3}}
            and info["summary"] == "At start-up"
        )
        ran = one(c, "automations.run", {"id": auto_id}, "run")
        assert wait_done(c, ran["outputs"]["r"])["status"] == "succeeded"
        off = one(c, "automations.enable", {"id": auto_id, "enabled": False}, "id")
        assert off["outputs"]["r"] == auto_id
        named = one(c, "automations.update", {"id": auto_id, "changes": {"name": "Renamed"}}, "id")
        assert named["outputs"]["r"] == auto_id
        assert c.get(f"/api/automations/{auto_id}").json()["enabled"] is False
        listed = one(c, "automations.list", {}, "count", "int")
        assert listed["outputs"]["r"] == 1
        one(c, "automations.delete", {"id": auto_id}, "id")
        assert c.get("/api/automations").json()["automations"] == []
        made_entry = next(
            e for e in state(c).log.entries if e["message"] == "Created the automation “By Node”"
        )
        assert made_entry["by"]["kind"] == "run"


def test_a_disabled_automation_lists_no_next_runs(tmp_path):
    """None will happen, so the trigger's upcoming runs are empty, until it's switched on."""
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        made = c.post(
            "/api/automations",
            json={
                "name": "Nightly",
                "run": {"workflow": key},
                "triggers": [{"kind": "schedule", "repeat": "cron", "cron": "0 3 * * *"}],
                "enabled": False,
            },
        ).json()
        assert made["triggers"][0]["upcoming"] == [] and made["next"] is None
        on = c.patch(f"/api/automations/{made['id']}", json={"enabled": True}).json()
        assert len(on["triggers"][0]["upcoming"]) == 5
