"""Tasks sent to their agents, and agents finding and taking theirs
(docs/ai/agents/agents.md#tasks-for-agents)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from test_agents import (
    Model,
    call,
    chats_titled,
    client,
    make_agent,
    replied,
    run_agent,
    say,
    send,
    wait_for,
    wait_run,
)


def test_a_task_assigned_to_an_agent_is_sent_to_it(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Done: I wrote the summary."))
    with client(tmp_path) as c:
        agent = make_agent(c)
        task = c.post(
            "/api/tasks",
            json={"title": "Summarize the inbox", "notes": "Be brief", "assignee": agent["key"]},
        ).json()
        ran = c.post(f"/api/tasks/{task['id']}/run").json()
        assert ran.get("run"), ran
        wait_run(c, ran["run"])
        (chat,) = chats_titled(c, "Summarize the inbox")
        msgs = replied(c, chat["id"], ran["run"])["messages_list"]
        # The chat is the task's, among its links and in its run's history entry.
        done = wait_for(lambda: (t := task_of(c, task["id"]))["links"] and t)
        assert done["links"] == [{"kind": "chat", "target": chat["id"], "label": ""}]
        (entry,) = [h for h in done["history"] if h.get("run") == ran["run"]]
        assert entry["chat"] == chat["id"]
    sent = model.requests[0]["messages"][-1]["content"]
    assert sent.startswith("Please do this task: Summarize the inbox\n\nBe brief")
    assert task["id"] in sent
    assert msgs[1]["content"] == "Done: I wrote the summary."


def task_of(c: TestClient, task_id: str) -> dict:
    lists = c.get("/api/tasks").json()["lists"]
    return next(t for lst in lists for t in lst["tasks"] if t["id"] == task_id)


def test_a_chat_whose_agent_changes_a_task_is_among_its_links(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        task = c.post("/api/tasks", json={"title": "Water the plants"}).json()
        Model(
            monkeypatch,
            call("complete_task", id=task["id"]),
            say("Done"),
            call("complete_task", id=task["id"]),
            say("Done again"),
        )
        complete = {"kind": "node", "ref": "tasks.complete", "approval": "never"}
        agent = make_agent(c, tools=[complete])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        for text in ("Water them", "Once more"):
            sent = send(c, chat["id"], text)
            wait_run(c, sent["run"])
            replied(c, chat["id"], sent["run"])
        done = task_of(c, task["id"])
    # Once, however often it changes it.
    assert done["status"] == "done"
    assert done["links"] == [{"kind": "chat", "target": chat["id"], "label": ""}]
    (entry,) = [h for h in done["history"] if h["text"] == "Marked done"]
    assert entry["by"]["source"] == {
        "kind": "chat",
        "id": chat["id"],
        "title": "Water them",
        "agent": {"key": agent["key"], "name": agent["name"]},
    }


def test_an_agent_finds_the_tasks_assigned_to_it(tmp_path, monkeypatch):
    # a87c: List Tasks had no way to say "mine", and an agent doesn't know its own key.
    def listed(body: dict) -> str:
        return body["messages"][-1]["content"]

    with client(tmp_path) as c:
        helper = make_agent(c, tools=[{"kind": "node", "ref": "tasks.list"}])
        for title, who in (("Mine", helper["key"]), ("Yours", "user")):
            c.post("/api/tasks", json={"title": title, "assignee": who})
        task = c.post("/api/tasks", json={"title": "Do yours", "assignee": helper["key"]}).json()

        # Its turn, from a task's Run.
        model = Model(monkeypatch, call("list_tasks", assignee="me"), say("Two"))
        wait_run(c, c.post(f"/api/tasks/{task['id']}/run").json()["run"])
        wait_for(lambda: len(model.requests) == 2)
        assert "Mine" in listed(model.requests[1]) and "Yours" not in listed(model.requests[1])

        # Its turn when another agent asks it.
        model = Model(
            monkeypatch,
            call("helper", message="What are your tasks?"),
            call("list_tasks", assignee="me"),
            say("Two"),
            say("It has two"),
        )
        out, _ = run_agent(c, [{"kind": "agent", "ref": helper["key"]}])
        assert out["reply"] == "It has two"
        assert "Mine" in listed(model.requests[2]) and "Yours" not in listed(model.requests[2])


def test_an_agent_takes_a_task_with_update_task(tmp_path, monkeypatch):
    # N1: Update Task's Changes read "me" as the user, as a task's model does without an agent.
    with client(tmp_path) as c:
        helper = make_agent(c, tools=[{"kind": "node", "ref": "tasks.update", "approval": "never"}])
        other = c.post("/api/tasks", json={"title": "Water the plants"}).json()
        task = c.post("/api/tasks", json={"title": "Do it", "assignee": helper["key"]}).json()
        model = Model(
            monkeypatch,
            call("update_task", id=other["id"], changes={"assignee": "me"}),
            say("Taken"),
        )
        wait_run(c, c.post(f"/api/tasks/{task['id']}/run").json()["run"])
        wait_for(lambda: len(model.requests) == 2)
        lists = c.get("/api/tasks").json()["lists"]
        (taken,) = [t for lst in lists for t in lst["tasks"] if t["id"] == other["id"]]
        assert taken["assignee"] == helper["key"]


def shipped(monkeypatch) -> None:
    """The defaults JIG ships, the default behaviour and its Name Chat among them."""
    from pathlib import Path

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")


def test_a_task_for_an_agent_on_the_default_behaviour_is_answered(tmp_path, monkeypatch):
    # Name Chat updated chat "" on a task's turn, which has none, and failed every one.
    shipped(monkeypatch)
    model = Model(monkeypatch, say("Done."))
    with client(tmp_path) as c:
        agent = c.post("/api/agents", json={"name": "Clerk", "values": {"agent_model": "tiny"}})
        task = c.post(
            "/api/tasks", json={"title": "File the notes", "assignee": agent.json()["key"]}
        ).json()
        ran = c.post(f"/api/tasks/{task['id']}/run").json()
        events = wait_run(c, ran["run"])
        (chat,) = chats_titled(c, "File the notes")
        reply = replied(c, chat["id"], ran["run"])["messages_list"][-1]
    assert events[-1]["status"] == "succeeded", events[-1]
    assert reply["status"] == "done" and reply["content"] == "Done."
    # No chat to name: the naming call isn't made.
    assert not model.named


def test_a_tasks_reply_leaves_out_jigs_naming_call(tmp_path, monkeypatch):
    # What JIG's naming call does isn't the reply's, in a task's or an automation's chat as in
    # one's own (`_post_reply`): a behaviour whose Name Chat names another chat still runs it.
    import json
    from pathlib import Path

    from jig import sharing

    shipped(monkeypatch)
    model = Model(monkeypatch, say("Done."))
    with client(tmp_path) as c:
        named = c.post("/api/chats", json={"agent": "agent:assistant"}).json()["id"]
        path = Path(sharing.DEFAULTS_DIR) / "workflows" / "default-behaviour.json"
        doc = {**json.loads(path.read_text()), "id": "naming", "name": "Naming"}
        root = doc["groups"][doc["root"]]
        root["links"] = [lk for lk in root["links"] if lk["to"] != ["name", "chat"]]
        root["nodes"] = [
            n if n["id"] != "name" else {**n, "values": {**n.get("values", {}), "chat": named}}
            for n in root["nodes"]
        ]
        assert c.put("/api/workflows/naming", json=doc).status_code == 200
        values = {"agent_model": "tiny"}
        made = {"name": "Clerk", "behaviour": "lib:naming:root", "values": values}
        agent = c.post("/api/agents", json=made)
        assert agent.status_code == 200, agent.text
        task = c.post(
            "/api/tasks", json={"title": "File the notes", "assignee": agent.json()["key"]}
        ).json()
        ran = c.post(f"/api/tasks/{task['id']}/run").json()
        wait_run(c, ran["run"])
        (chat,) = chats_titled(c, "File the notes")
        reply = replied(c, chat["id"], ran["run"])["messages_list"][-1]
    assert model.named, "the naming call ran"
    assert reply["status"] == "done" and reply["content"] == "Done."
    assert "written" not in reply and "thinking" not in reply
    assert not [s for s in reply["activity"]["steps"] if str(s.get("node", "")).startswith("name/")]
