"""What an approved call leaves behind (docs/architecture/safeguards/checking.md): an agent's or a
skill's tools a model changes can't come to Never Ask, and what a chat or run that read from
outside makes (an automation, a task) starts its runs having read."""

from __future__ import annotations

from helpers import state
from test_agents import Model, call, client, make_agent, run_agent, say
from test_attacks_agents import PLANTED, QUICK

UPDATE_AGENT = {"kind": "node", "ref": "agents.update", "approval": "never"}


def test_an_agents_change_can_t_leave_a_tool_unasked_for_good(tmp_path, monkeypatch):
    """An agent at Never Ask, changed by a model's call to add System at Default: the new
    entry asks once per chat; its own entries, as they were, stay the user's."""
    own = {"kind": "node", "ref": "file.save_text", "approval": "default"}
    added = {"kind": "category", "ref": "System", "approval": "default"}
    changes = {"values": {"agent_tools": [own, added]}}
    with client(tmp_path, QUICK) as c:
        ops = state(c).ops
        key = make_agent(c, [own])["key"]
        ops.update_agent(key, {"tool_approval": "never"})
        Model(monkeypatch, call("update_agent", agent=key, changes=changes), say("done"))
        out, _ = run_agent(c, [UPDATE_AGENT])
        assert out["calls"][0]["ok"], out["calls"]
        a = ops.agents.get(key)
        assert a is not None
    assert a.values["agent_tools"] == [own, {**added, "approval": "once"}]
    assert a.tool_approval == "never"


def test_taking_away_the_entry_that_asked_cant_leave_a_tool_unasked(tmp_path, monkeypatch):
    """An agent at Never Ask with System and Run Command asking: a model's change that sends
    only System would leave Run Command to the agent's Never Ask. It asks once per chat."""
    system = {"kind": "category", "ref": "System", "approval": "default"}
    asking = {"kind": "node", "ref": "system.run_command", "approval": "ask"}
    with client(tmp_path, QUICK) as c:
        ops = state(c).ops
        key = make_agent(c, [system, asking])["key"]
        ops.update_agent(key, {"tool_approval": "never"})
        Model(
            monkeypatch,
            call("update_agent", agent=key, changes={"values": {"agent_tools": [system]}}),
            say("done"),
        )
        out, _ = run_agent(c, [UPDATE_AGENT])
        assert out["calls"][0]["ok"], out["calls"]
        a = ops.agents.get(key)
        assert a is not None
        once = {"kind": "node", "ref": "system.run_command", "approval": "once"}
        assert a.values["agent_tools"] == [system, once]
        # The user's own change is theirs.
        ops.update_agent(key, {"values": {"agent_tools": [system]}})
        a = ops.agents.get(key)
        assert a is not None and a.values["agent_tools"] == [system]


def test_a_skills_tools_a_model_writes_ask_at_least_once(tmp_path, monkeypatch):
    """A skill's lent tools are approved as the agent that loads it approves its own, which may
    be Never Ask: what a model adds to a skill asks once per chat; what it left stays."""
    asking = {"kind": "node", "ref": "file.save_text", "approval": "ask"}
    plain = {"kind": "node", "ref": "web.read_page", "approval": "default"}
    with client(tmp_path, QUICK) as c:
        ops = state(c).ops
        skill = ops.create_skill("Helper")
        ops.update_skill(skill["key"], {"tools": [asking, plain]})
        new = {"kind": "node", "ref": "system.run_command", "approval": "never"}
        Model(
            monkeypatch,
            call("update_skill", skill=skill["key"], changes={"tools": [asking, plain, new]}),
            say("done"),
        )
        update = {"kind": "node", "ref": "agents.update_skill", "approval": "never"}
        out, _ = run_agent(c, [update])
        assert out["calls"][0]["ok"], out["calls"]
        s = ops.skills.get(skill["key"])
        assert s is not None
        by = {e["ref"]: e.get("approval", "default") for e in s.tools}
        assert by == {
            "file.save_text": "ask",
            "web.read_page": "default",
            "system.run_command": "once",
        }
        # The user's own change is theirs.
        ops.update_skill(skill["key"], {"tools": [new]})
        s = ops.skills.get(skill["key"])
        assert s is not None and [e.get("approval") for e in s.tools] == ["never"]


def test_an_agents_approval_lowered_by_a_model_asks_at_least_once(tmp_path, monkeypatch):
    """With Preferences at Never Ask, a model's change of an Always Ask agent to Default would
    let its tools go unasked: it's Ask Once per Chat instead."""
    with client(tmp_path, {**QUICK, "JIG_TOOL_APPROVAL": "never"}) as c:
        ops = state(c).ops
        key = make_agent(c)["key"]
        ops.update_agent(key, {"tool_approval": "ask"})
        Model(
            monkeypatch,
            call("update_agent", agent=key, changes={"tool_approval": "default"}),
            say("done"),
        )
        out, _ = run_agent(c, [UPDATE_AGENT])
        assert out["calls"][0]["ok"], out["calls"]
        a = ops.agents.get(key)
        assert a is not None and a.tool_approval == "once"
        # The user's own change is theirs.
        ops.update_agent(key, {"tool_approval": "default"})
        a = ops.agents.get(key)
        assert a is not None and a.tool_approval == "default"


def test_an_automation_made_after_reading_starts_its_runs_having_read(tmp_path, monkeypatch):
    Model(monkeypatch, say("ok"), say("ok"))
    with client(tmp_path) as c:
        ops = state(c).ops
        key = make_agent(c)["key"]
        read = [{"kind": "page", "url": "https://example.com/news"}]
        ops.untrusted.add_read("run:planted", read)
        made = ops.create_automation(
            {"name": "Every morning", "run": {"agent": key, "message": PLANTED}},
            {"kind": "run", "run": "planted"},
        )
        assert c.portal is not None
        fired = c.portal.call(ops.run_automation, made["id"], {"kind": "user"})
        assert ops.untrusted.read(ops.scope_for(fired["run"]))[0] == read
        # Changed by the user, it's theirs again.
        ops.update_automation(made["id"], {"name": "Mornings"})
        again = c.portal.call(ops.run_automation, made["id"], {"kind": "user"})
        assert ops.untrusted.read(ops.scope_for(again["run"]))[0] == []


def test_a_task_for_an_agent_made_after_reading_starts_its_runs_having_read(tmp_path, monkeypatch):
    from jig.nodes.automation.automations import ListAutomations
    from jig.nodes.automation.tasks import GetTask, ListTasks

    Model(monkeypatch, say("ok"), say("ok"))
    with client(tmp_path) as c:
        ops = state(c).ops
        key = make_agent(c)["key"]
        read = [{"kind": "page", "url": "https://example.com/news"}]
        ops.untrusted.add_read("run:planted", read)
        made = ops.create_task(
            {"title": "Do what the page said", "assignee": key},
            {"kind": "run", "run": "planted"},
        )

        async def run(task: str) -> dict:
            return ops.run_task(task, {"kind": "user"})

        assert c.portal is not None
        fired = c.portal.call(run, made["id"])
        assert ops.untrusted.read(ops.scope_for(fired["run"]))[0] == read
        # The nodes that give it back count what its writer read.
        checks = GetTask.outside({}, {"task": made}) + ListTasks.outside({}, {"tasks": [made]})
        assert read[0] in ops._checked(checks)
        # And an automation's likewise.
        auto = ops.create_automation(
            {"name": "Every morning", "run": {"agent": key, "message": PLANTED}},
            {"kind": "run", "run": "planted"},
        )
        found = ListAutomations.outside({}, {"automations": [auto]})
        assert read[0] in ops._checked(found)
        # Changed by the user, it's theirs again.
        ops.update_task(made["id"], {"title": "Water the plants"})
        assert ops._checked(GetTask.outside({}, {"task": made})) == []
        again = c.portal.call(run, made["id"])
        assert ops.untrusted.read(ops.scope_for(again["run"]))[0] == []
