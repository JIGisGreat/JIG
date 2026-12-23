"""What a chat's widget runs (docs/editors/chat/widgets.md#what-a-widget-runs): only what its
message names, and of a widget an agent showed, only what the agent could run unasked."""

from __future__ import annotations

from helpers import state
from test_agents import client, make_agent, save, wait_run
from test_assets import ADD_TEN, doc
from test_branches import on_loop
from test_chat_widgets import FORM
from test_layouts import make_widget
from test_projects import make
from test_resources import one_node


def test_a_chat_s_widget_runs_only_what_its_message_names(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        source = {
            "id": "sum",
            "name": "Sum",
            "workflow": "lib:addten:root",
            "inputs": {"x": {"kind": "control", "component": "c1"}},
        }
        p = make(c, name="Pond")
        chat = c.post("/api/chats", json={}).json()
        c.patch(f"/api/chats/{chat['id']}", json={"project": p["key"]})
        made = c.post(
            f"/api/chats/{chat['id']}/widgets", json={"layout": {**FORM, "sources": [source]}}
        ).json()
        url = f"/api/chats/{chat['id']}/messages/{made['message']}/widgets/{made['widget']}"

        def outputs(path: str, **body) -> dict:
            res = c.post(url + path, json=body)
            assert res.status_code == 200, res.text
            run_id = res.json()["run"]
            got = next(e for e in wait_run(c, run_id) if e["type"] == "result")
            return {"outputs": got["outputs"], "run": state(c).ops.runs.get(run_id)}

        got = outputs("/sources/sum/run", inputs={"x": 2, "rm": "-rf"})
        assert got["outputs"] == {"y": 12}
        # The chat's project, and the queue and the log name the chat and the widget.
        assert got["run"].place == {"project": p["key"]}
        src = got["run"].source
        assert (src["kind"], src["id"], src["widget"], src["name"]) == (
            "chat",
            chat["id"],
            made["widget"],
            "Order",
        )

        # Only what the saved message names.
        assert c.post(url + "/sources/nope/run", json={}).status_code == 404
        gone = f"/api/chats/{chat['id']}/messages/{made['message']}/widgets/nope/sources/sum/run"
        assert c.post(gone, json={}).status_code == 404
        other = c.post("/api/chats", json={}).json()
        elsewhere = url.replace(chat["id"], other["id"]) + "/sources/sum/run"
        assert c.post(elsewhere, json={}).status_code == 404

        # A saved widget by its key runs as it's saved now.
        saved = make_widget(c, sources=[{**source, "inputs": {}}])
        shown = c.post(f"/api/chats/{chat['id']}/widgets", json={"widget": saved["key"]}).json()
        by_key = f"/api/chats/{chat['id']}/messages/{shown['message']}/widgets/{shown['widget']}"
        res = c.post(by_key + "/sources/sum/run", json={"inputs": {"x": 5}})
        assert res.status_code == 200, res.text
        c.delete(f"/api/layouts/{saved['id']}")
        assert c.post(by_key + "/sources/sum/run", json={}).status_code == 404


def test_an_agent_s_widget_runs_only_what_the_agent_could_unasked(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        save(c, doc("other", {"root": ADD_TEN}, name="Other"))
        writes = one_node("file.save_text", {"text": "x", "file": "w.txt"}, "path", "string")
        save(c, {**writes, "id": "writer", "name": "Writer"})
        tools = [{"kind": "workflow", "ref": "lib:addten:root"}]
        agent = make_agent(c, [*tools, {"kind": "workflow", "ref": "lib:writer:root"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sources = [
            {"id": "sum", "name": "Sum", "workflow": "lib:addten:root", "update": "load"},
            {"id": "write", "name": "Write", "workflow": "lib:writer:root", "update": "load"},
            {"id": "other", "name": "Else", "workflow": "lib:other:root", "update": "load"},
        ]
        ops = state(c).ops
        shown = on_loop(
            c,
            ops.show_widget_in_chat,
            chat["id"],
            "",
            {**FORM, "sources": sources},
            None,
            False,
            agent["key"],
        )
        url = f"/api/chats/{chat['id']}/messages/{shown['message']}/widgets/{shown['widget']}"

        def run(source: str, manual: bool, asked: bool = False, at: str = url) -> dict:
            body = {"manual": manual, "asked": asked}
            res = c.post(f"{at}/sources/{source}/run", json=body)
            assert res.status_code == 200, res.text
            got = res.json()
            if got["run"]:
                wait_run(c, got["run"])
            return got

        # No side effects, among its tools: it runs by itself.
        assert run("sum", False)["run"]
        # Side effects that ask, or a workflow it isn't given: they wait, named.
        assert run("write", False) == {"run": None, "waits": "Writer"}
        assert run("other", False) == {"run": None, "waits": "Other"}
        # Pressed, they wait too: the agent wrote what a press runs. The user's Run, naming
        # the workflow, runs them.
        assert run("write", True) == {"run": None, "waits": "Writer"}
        assert run("write", True, asked=True)["run"] and run("other", True, asked=True)["run"]

        # Never Ask, or allowed for this chat, and it runs by itself too.
        never = [*tools, {"kind": "workflow", "ref": "lib:writer:root", "approval": "never"}]
        c.patch(f"/api/agents/{agent['id']}", json={"values": {"agent_tools": never}})
        assert run("write", False)["run"]
        asks = [*tools, {"kind": "workflow", "ref": "lib:writer:root"}]
        c.patch(f"/api/agents/{agent['id']}", json={"values": {"agent_tools": asks}})
        assert run("write", False)["run"] is None
        ops.allowed.add((f"chat:{chat['id']}", "workflow:lib:writer:root"))
        assert run("write", False)["run"]

        # Shown by the user, not an agent, it runs as anywhere.
        mine = c.post(
            f"/api/chats/{chat['id']}/widgets", json={"layout": {**FORM, "sources": sources}}
        ).json()
        theirs = f"/api/chats/{chat['id']}/messages/{mine['message']}/widgets/{mine['widget']}"
        assert run("other", False, at=theirs)["run"]

        # A saved widget an agent shows runs as anywhere, unless the agent gave it parameters.
        param = [{"id": "p", "name": "P", "type": "string"}]
        saved = make_widget(c, parameters=param, sources=sources)
        for params, runs in (({}, True), ({"P": "/important"}, False)):
            got = on_loop(
                c,
                ops.show_widget_in_chat,
                chat["id"],
                saved["key"],
                None,
                params,
                False,
                agent["key"],
            )
            at = f"/api/chats/{chat['id']}/messages/{got['message']}/widgets/{got['widget']}"
            assert bool(run("other", False, at=at)["run"]) is runs
        # Named as it's saved, to the agent and in Markdown.
        assert ops.widget_name({"widget": saved["key"]}) == "Adder"
