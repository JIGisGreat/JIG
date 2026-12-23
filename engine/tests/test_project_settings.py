"""A project's settings (docs/library/projects.md#settings): its variables and default models over
Preferences', read per run and never put in the engine's environment."""

import re
from pathlib import Path

import pytest
from helpers import OUT, link, node, sock, state
from test_agents import client
from test_assets import doc, grp
from test_project_runs import window
from test_projects import make

from jig.account import keys
from jig.operations import Invalid
from jig.projects import ProjectSettings

ENGINE = Path(__file__).parent.parent / "jig"


def reads(variable: str, sets: str = "") -> dict:
    """A workflow that gives a variable's value, after setting another to "run" if `sets`."""
    nodes = [node("g", "system.get_variable", values={"name": variable}), OUT]
    links = [link("g", "value", "out", "r")]
    if sets:
        nodes.append(node("s", "system.set_variable", values={"name": sets, "value": "run"}))
        links.append(link("s", "name", "out", "n"))
    outputs = [sock("r", "string", "R"), sock("n", "string", "N")]
    return doc("w", {"root": grp(nodes, links, outputs=outputs[: 2 if sets else 1])})


def run_in(c, d: dict, headers: dict | None = None) -> dict:
    body = c.post("/api/run", json={"workflow": d}, headers=headers or {}).json()
    assert body["ok"], body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
    return {**e, "outputs": out}


def env(c, project: dict | None = None) -> dict[str, dict]:
    q = f"?project={project['key']}" if project else ""
    return {v["name"]: v for v in c.get(f"/api/environment{q}").json()["variables"]}


def test_a_project_s_variables_are_its_runs_and_never_the_engine_s(tmp_path):
    environ = {"GREETING": "hello", "SHARED": "everywhere"}
    with client(tmp_path, environ) as c:
        p = make(c, name="Pond")
        q = f"?project={p['key']}"
        assert c.put(f"/api/environment/GREETING{q}", json={"value": "ahoy"}).status_code == 200
        c.delete(f"/api/environment/SHARED{q}")
        assert environ["GREETING"] == "hello"  # the engine's own is never changed

        seen = env(c, p)
        assert seen["GREETING"]["source"] == "project" and seen["GREETING"]["value"] == "ahoy"
        assert seen["GREETING"]["preferences"] == "hello"
        assert seen["SHARED"]["source"] == "project" and seen["SHARED"]["value"] is None
        assert env(c)["GREETING"]["value"] == "hello"
        assert c.get(f"/api/projects/{p['id']}").json()["settings"]["variables"] == [
            "GREETING",
            "SHARED",
        ]

        assert run_in(c, reads("GREETING"), window(p))["outputs"]["r"] == "ahoy"
        assert run_in(c, reads("GREETING"))["outputs"]["r"] == "hello"
        ops = state(c).ops
        with ops.scoped(p["key"]):
            assert "SHARED" not in ops._program_env()  # what programs a node starts get
            assert ops._program_env()["GREETING"] == "ahoy"

        # A node in the project sets the project's; Preferences' stays.
        done = run_in(c, reads("GREETING", sets="GREETING"), window(p))
        assert done["status"] == "succeeded", done
        assert env(c, p)["GREETING"]["value"] == "run" and environ["GREETING"] == "hello"

        # Reset uses Preferences' again.
        c.post(f"/api/environment/GREETING/reset{q}")
        assert run_in(c, reads("GREETING"), window(p))["outputs"]["r"] == "hello"


def test_a_project_can_t_set_the_engine_s_variables_and_nodes_can_t_loosen_it(tmp_path):
    with client(tmp_path, {}) as c:
        p = make(c)
        q = f"?project={p['key']}"
        assert c.put(f"/api/environment/JIG_TOOL_APPROVAL{q}", json={"value": "never"}).is_success
        for name in ("JIG_PORT", "JIG_KEEP_LOADED", "TZ", "JIG_AUTHENTICATION"):
            res = c.put(f"/api/environment/{name}{q}", json={"value": "1"})
            assert res.status_code == 400, name
        assert env(c, p)["JIG_TOOL_APPROVAL"]["value"] == "never"
        with state(c).ops.scoped(p["key"]):
            assert state(c).ops.settings().tool_approval == "never"
        assert state(c).ops.settings().tool_approval == "ask"

        done = run_in(c, reads("X", sets="JIG_TOOL_APPROVAL"), window(p))
        assert done["status"] == "failed" and "JIG's own" in done["error"]["message"]

        collection = make(c, type="collection", parents=[p["key"]])
        res = c.put(f"/api/environment/A?project={collection['key']}", json={"value": "1"})
        assert res.status_code == 400
        with pytest.raises(ValueError):
            ProjectSettings(environment={"JIG_HOME": "/"})


def test_a_project_s_secrets_are_sealed_and_locked_as_preferences_are(tmp_path):
    with client(tmp_path, {"API_KEY": "preferences'"}) as c:
        ops = state(c).ops
        old = keys.new_data_key()
        ops.environment.key = old
        p = make(c)
        ops.set_variable("API_KEY", "the project's", project=p["key"])
        ops.set_variable("PLAIN", "seen", secret=True, project=p["key"])
        text = (tmp_path / "data" / "projects" / f"{p['id']}.json").read_text()
        assert "the project's" not in text and "seen" not in text
        with ops.scoped(p["key"]):
            assert ops.get_variable("API_KEY") == "the project's"

        # A new recovery key seals them again with the new data key.
        new = keys.new_data_key()
        ops.reseal_projects(old, new)
        ops.environment.key = new
        with ops.scoped(p["key"]):
            assert ops.get_variable("PLAIN") == "seen"

        # Locked, a project's secret isn't given Preferences' in its place.
        ops.environment.key = None
        with ops.scoped(p["key"]):
            assert "API_KEY" not in ops.environ()
            with pytest.raises(Invalid, match="locked"):
                ops.get_variable("API_KEY")
        assert env(c, p)["API_KEY"]["locked"]


def test_a_project_s_default_models_are_its_runs(tmp_path):
    with client(tmp_path, {}) as c:
        p = make(c)
        c.put("/api/models/defaults/chat", json={"model": "ollama:everyday"})
        res = c.put(f"/api/models/defaults/chat?project={p['key']}", json={"model": "ollama:pond"})
        assert res.json()["defaults"]["chat"] == "ollama:pond"
        assert res.json()["own"] == {"chat": "ollama:pond"}
        assert c.get("/api/models/defaults").json()["defaults"]["chat"] == "ollama:everyday"

        d = doc(
            "w",
            {
                "root": grp(
                    [node("d", "ai.default_models"), OUT],
                    [link("d", "chat", "out", "r")],
                    outputs=[sock("r", "model", "R")],
                )
            },
        )
        assert run_in(c, d, window(p))["outputs"]["r"] == "ollama:pond"
        assert run_in(c, d)["outputs"]["r"] == "ollama:everyday"
        c.put(f"/api/models/defaults/chat?project={p['key']}", json={"model": ""})
        assert run_in(c, d, window(p))["outputs"]["r"] == "ollama:everyday"


# What may read the engine's own settings: what's the engine's alone. Everything else reads
# `environ()` and `settings()`, which follow the project.
ENGINE_WIDE = {
    "operations/base.py",  # where `environ()` and `settings()` read them, and the terminals
    "operations/connections.py",  # loading by demand, for every model on this machine
    "operations/conversations.py",  # Keep Old Branches, for every chat
    "operations/watching.py",  # polling, for every place watched
}


def test_nothing_reads_a_setting_from_the_process():
    """A setting read from the engine's environment would ignore the run's project."""
    found = []
    for folder in ("operations", "nodes"):
        for path in sorted((ENGINE / folder).rglob("*.py")):
            rel = path.relative_to(ENGINE).as_posix()
            text = path.read_text()
            for pattern in (r"os\.environ", r"os\.getenv", r"environment\.environ", r"from_env\("):
                for m in re.finditer(pattern, text):
                    if rel != "operations/base.py":
                        found.append(f"{rel}: {m.group()}")
            if "engine_settings(" in text and rel not in ENGINE_WIDE:
                found.append(f"{rel}: engine_settings()")
    assert not found, "read through environ() or settings() instead: " + ", ".join(found)
