"""Agents as assets: their pictures, properties and older forms brought up to date
(docs/ai/agents/agents.md)."""

from __future__ import annotations

from helpers import OUT, state
from test_agents import PNG, catalogue, client, make_agent, resources, save

from jig.agents import Agent
from jig.migrate import LATEST, migrate


def test_agents_are_assets_on_behaviours(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c, agent_system="Be brief")
        assert agent["key"] == f"agent:{agent['id']}"
        assert agent["base"]["usage"] == "behaviour"
        listed = c.get("/api/assets").json()["assets"]
        assert {a["key"]: a["type"] for a in listed}[agent["key"]] == "agent"

        changed = c.patch(
            f"/api/agents/{agent['id']}",
            json={
                "name": "Brief",
                "values": {"agent_system": None, "agent_model": "big"},
                "tags": ["x"],
            },
        ).json()
        assert changed["name"] == "Brief" and changed["tags"] == ["x"]
        assert "agent_system" not in changed["values"] and changed["values"]["agent_model"] == "big"

        # Only behaviours can be an agent's.
        save(
            c,
            {
                "id": "plain",
                "name": "Plain",
                "root": "root",
                "groups": {"root": {"name": "Plain", "nodes": [OUT], "links": []}},
            },
        )
        res = c.patch(f"/api/agents/{agent['id']}", json={"behaviour": "lib:plain:root"})
        assert res.status_code == 400 and "isn't a behaviour" in res.json()["detail"]
        assert c.delete(f"/api/agents/{agent['id']}").status_code == 200
        assert c.get(f"/api/agents/{agent['id']}").status_code == 404


def test_older_agents_are_brought_up_to_date():
    a = Agent.model_validate(
        {
            "format": "jig.agent",
            "version": 1,
            "id": "a",
            "asset": {"description": "Helps", "catalogue": "c1", "tags": ["x"]},
        }
    )
    assert (a.version, a.description, a.catalogue) == (3, "Helps", "c1")
    assert a.asset is not None and a.asset.tags == ["x"] and a.asset.description == ""
    # Version 2 called the behaviour its workflow.
    b = Agent.model_validate(
        {"format": "jig.agent", "version": 2, "id": "b", "workflow": "lib:default-agent:root"}
    )
    assert (b.version, b.behaviour) == (3, "lib:default-behaviour:root")
    c = Agent.model_validate({"version": 2, "id": "c", "workflow": "lib:mine:root"})
    assert c.behaviour == "lib:mine:root"


def test_agent_workflows_become_behaviours():
    doc = migrate(
        {
            "format": "jig.workflow",
            "version": 3,
            "id": "w",
            "root": "root",
            "groups": {
                "root": {
                    "name": "Mine",
                    "usage": "agent",
                    "nodes": [
                        {"id": "s", "type": "input.string", "values": {"string": "lib:x:root"}},
                        {"id": "c", "type": "agents.create", "values": {"workflow": "lib:y:root"}},
                        {"id": "g", "type": "group", "group": "lib:default-agent:root"},
                    ],
                    "links": [{"id": "l", "from": ["s", "string"], "to": ["c", "workflow"]}],
                },
                "lib:default-agent:root": {
                    "name": "Agent",
                    "link": {"workflow": "default-agent", "group": "root"},
                },
            },
        }
    )
    root = doc["groups"]["root"]
    assert doc["version"] == LATEST and root["usage"] == "behaviour"
    assert root["nodes"][1]["values"] == {"behaviour": "lib:y:root"}
    assert root["links"][0]["to"] == ["c", "behaviour"]
    assert root["nodes"][2]["group"] == "lib:default-behaviour:root"
    linked = doc["groups"]["lib:default-behaviour:root"]["link"]
    assert linked == {"workflow": "default-behaviour", "group": "root"}


def test_agents_can_stop_being_assets(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        cat = catalogue(c, "Helpers")
        c.put("/api/resources/catalogue", json={"key": agent["key"], "catalogue": cat})
        res = c.patch(f"/api/agents/{agent['id']}", json={"asset": False, "description": "Helps"})
        assert res.status_code == 200, res.text
        info = res.json()
        assert (info["asset"], info["catalogue"], info["description"]) == (False, cat, "Helps")
        assert agent["key"] not in {a["key"] for a in c.get("/api/assets").json()["assets"]}
        assert resources(c)[agent["key"]]["catalogue"] == cat

        res = c.patch(f"/api/agents/{agent['id']}", json={"asset": {"tags": ["x"]}})
        assert res.json()["asset"] is True and res.json()["tags"] == ["x"]
        assert agent["key"] in {a["key"] for a in c.get("/api/assets").json()["assets"]}


def test_agent_pictures_are_copied_into_its_folder_and_come_back_with_undo(tmp_path):
    pic = tmp_path / "me.png"
    pic.write_bytes(PNG)
    with client(tmp_path) as c:
        agent = make_agent(c)
        aid = agent["id"]
        res = c.put(f"/api/agents/{aid}/pictures/avatar", json={"path": str(pic)})
        assert res.status_code == 200, res.text
        first = res.json()["avatar"]
        assert first.startswith("avatar-") and first.endswith(".png")
        got = c.get(f"/api/agents/{aid}/pictures/{first}")
        assert got.content == PNG and got.headers["content-type"] == "image/png"
        pic.write_bytes(PNG + b"2")
        second = c.put(f"/api/agents/{aid}/pictures/avatar", json={"path": str(pic)}).json()[
            "avatar"
        ]
        assert second != first
        # Undo puts the earlier one back: it's still there.
        assert c.patch(f"/api/agents/{aid}", json={"avatar": first}).json()["avatar"] == first
        assert c.patch(f"/api/agents/{aid}", json={"avatar": "../x.png"}).status_code == 400
        assert c.patch(f"/api/agents/{aid}", json={"avatar": "avatar-none.png"}).status_code == 400
        (tmp_path / "notes.txt").write_text("x")
        assert (
            c.put(
                f"/api/agents/{aid}/pictures/avatar", json={"path": str(tmp_path / "notes.txt")}
            ).status_code
            == 400
        )
        # Deleting and making it again (undo) brings its pictures back.
        doc = c.get(f"/api/agents/{aid}").json()
        c.delete(f"/api/agents/{aid}")
        c.post(
            "/api/agents",
            json={"id": aid, "name": doc["name"], "behaviour": doc["behaviour"], "avatar": first},
        )
        assert c.get(f"/api/agents/{aid}/pictures/{first}").status_code == 200
    # On the next start, pictures no agent shows are gone.
    with client(tmp_path) as c:
        assert c.get(f"/api/agents/{aid}/pictures/{first}").status_code == 200
        assert c.get(f"/api/agents/{aid}/pictures/{second}").status_code == 404


def test_an_agent_chat_background_has_its_own_dim_and_blur(tmp_path):
    from test_resources import one_node, run_outputs

    pic = tmp_path / "files" / "sky.png"
    pic.parent.mkdir(parents=True)
    pic.write_bytes(PNG)
    with client(tmp_path) as c:
        agent = make_agent(c)
        assert (agent["background_dim"], agent["background_blur"]) == (50, 0)
        got = c.patch(
            f"/api/agents/{agent['id']}", json={"background_dim": 70, "background_blur": 4}
        ).json()
        assert (got["background_dim"], got["background_blur"]) == (70, 4)
        assert (
            c.patch(f"/api/agents/{agent['id']}", json={"background_blur": 41}).status_code == 400
        )
        # Set Agent Picture sets them with the background, and leaves them for the avatar.
        values = {
            "agent": agent["key"],
            "slot": "background",
            "path": "sky.png",
            "dim": 10,
            "blur": 2,
        }
        run_outputs(c, one_node("agents.set_picture", values, "agent", "string"))
        got = c.get(f"/api/agents/{agent['id']}").json()
        assert got["background"] and (got["background_dim"], got["background_blur"]) == (10, 2)
        values = {**values, "slot": "avatar", "dim": 90}
        run_outputs(c, one_node("agents.set_picture", values, "agent", "string"))
        assert c.get(f"/api/agents/{agent['id']}").json()["background_dim"] == 10


def test_agent_custom_properties_and_size(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c, agent_system="x" * 400)
        props = [
            {"name": "Notes", "type": "text", "value": "Keep it short"},
            {"name": "Docs", "type": "link", "value": "https://example.com"},
        ]
        got = c.patch(f"/api/agents/{agent['id']}", json={"properties": props}).json()
        assert got["properties"] == props
        size = c.get(f"/api/agents/{agent['id']}/size").json()
        assert size["chars"]["system"] == 400 and size["tokens"] == 100 and size["model"] == "tiny"


def test_the_list_gives_each_behaviour_once(tmp_path, monkeypatch):
    """Agents on one behaviour share what it takes, given once rather than with each: 200 agents
    were 723 KB (QA-158). Its inputs are worked out once too, and List Agents still gives each
    agent's whole."""
    from jig.operations import Operations

    with client(tmp_path) as c:
        first = make_agent(c)
        for i in range(5):
            c.post("/api/agents", json={"name": f"A{i}", "behaviour": first["behaviour"]})
        worked: list[str] = []
        real = Operations.target_info
        monkeypatch.setattr(
            Operations, "target_info", lambda self, key: (worked.append(key), real(self, key))[1]
        )
        listed = c.get("/api/agents").json()
        assert len(listed["agents"]) == 6 and worked == [first["behaviour"]]
        assert all(a["base"] == {"key": first["behaviour"]} for a in listed["agents"])
        assert listed["behaviours"] == {first["behaviour"]: first["base"]}
        assert all(a["base"] == first["base"] for a in state(c).ops.list_agents())
