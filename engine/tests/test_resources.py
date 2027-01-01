"""Resources, and catalogues for things that aren't assets (docs/editors/resource-manager.md,
docs/library/assets.md#catalogues)."""

from __future__ import annotations

from helpers import OUT, group, link, node, sock, state
from test_agents import behaviour, catalogue, client, make_agent, resources, save
from test_fonts import face, upload


def plain_workflow(wf_id: str = "plain", name: str = "Plain") -> dict:
    return {"id": wf_id, "name": name, "root": "root", "groups": {"root": {"name": name}}}


def run_outputs(c, doc: dict) -> dict:
    from test_agents import wait_run

    body = c.post("/api/run", json={"workflow": doc}).json()
    assert body["ok"], body
    events = wait_run(c, body["run"])
    return next(e for e in events if e["type"] == "result")["outputs"]


def one_node(node_type: str, values: dict, socket: str, kind: str) -> dict:
    return {
        "id": "run",
        "name": "Run",
        "root": "root",
        "groups": {
            "root": group(
                [node("n", node_type, values=values), OUT],
                [link("n", socket, "out", "o")],
                outputs=[sock("o", kind)],
            )
        },
    }


def test_resources_list_every_workflow_agent_and_skill(tmp_path):
    with client(tmp_path) as c:
        save(c, plain_workflow())
        agent = make_agent(c)
        c.post("/api/skills", json={"name": "Notes"})
        found = resources(c)
        assert found["lib:plain:root"]["asset"] is False
        assert found["lib:agentwf:root"]["asset"] is True
        assert found["lib:agentwf:root"]["usage"] == "behaviour"
        assert found[agent["key"]]["asset"] is True
        assert any(r["type"] == "skill" for r in found.values())


def test_a_workflow_that_isnt_an_asset_can_be_filed_and_keeps_its_catalogue_as_one(tmp_path):
    with client(tmp_path) as c:
        save(c, plain_workflow())
        cat = catalogue(c, "Text")
        res = c.put("/api/resources/catalogue", json={"key": "plain", "catalogue": cat})
        assert res.status_code == 200, res.text
        assert resources(c)["lib:plain:root"]["catalogue"] == cat
        assert c.get("/api/workflows/plain").json()["catalogue"] == cat

        # Marking it as an asset moves the catalogue into its metadata, and clearing it back.
        res = c.patch("/api/workflows/plain/groups/root", json={"asset": {}})
        assert res.status_code == 200, res.text
        doc = c.get("/api/workflows/plain").json()
        assert doc["groups"]["root"]["asset"]["catalogue"] == cat and "catalogue" not in doc
        assert resources(c)["lib:plain:root"]["catalogue"] == cat

        c.patch("/api/workflows/plain/groups/root", json={"asset": None})
        doc = c.get("/api/workflows/plain").json()
        assert doc["catalogue"] == cat and doc["groups"]["root"].get("asset") is None


def test_the_resource_nodes(tmp_path):
    with client(tmp_path) as c:
        save(c, behaviour())
        save(c, plain_workflow())
        out = run_outputs(
            c,
            one_node(
                "assets.move_to_catalogue",
                {"resource": "plain", "catalogue": "Made/Here"},
                "key",
                "string",
            ),
        )
        assert out["o"] == "lib:plain:root"
        cats = {x["path"]: x["id"] for x in c.get("/api/assets").json()["catalogues"]}
        assert resources(c)["lib:plain:root"]["catalogue"] == cats["Made/Here"]

        out = run_outputs(
            c, one_node("assets.list_resources", {"type": "workflow"}, "count", "int")
        )
        assert out["o"] == 2
        # Every kind it lists can be asked for, a layout too.
        c.post("/api/layouts", json={"type": "layout", "name": "Deck"})
        out = run_outputs(c, one_node("assets.list_resources", {"type": "layout"}, "count", "int"))
        assert out["o"] == 1
        upload(c, face(), "Aileron.ttf")
        out = run_outputs(c, one_node("assets.list_resources", {"type": "font"}, "count", "int"))
        assert out["o"] == 1


def test_a_resource_lists_its_users_and_when_it_changed(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        save(c, plain_workflow())
        # A workflow that links the behaviour, and names itself (its own groups don't count).
        user = {
            "id": "caller",
            "name": "Caller",
            "root": "root",
            "groups": {
                "root": {
                    "name": "Caller",
                    "nodes": [node("g", "core.group", group="lib:agentwf:root")],
                },
                "lib:agentwf:root": {
                    "name": "Behaviour",
                    "link": {"workflow": "agentwf", "group": "root"},
                },
            },
        }
        save(c, user)
        found = resources(c)
        users = found["lib:agentwf:root"]["users"]
        assert [(u["kind"], u["name"]) for u in users] == [
            ("workflow", "Caller"),
            ("agent", "Helper"),
        ]
        assert users[1]["key"] == agent["key"]
        assert found["lib:plain:root"]["users"] == []
        assert found["lib:caller:root"]["users"] == []
        assert all(r["updated"] for r in found.values())


def test_renaming_or_filing_a_workflow_says_which_revisions_it_went_between(tmp_path):
    """So a window with it open takes it without reading it again, its unsaved edits kept
    (docs/editors/window/saving-and-undo.md#saving)."""
    with client(tmp_path) as c:
        save(c, plain_workflow())
        cat = catalogue(c, "Text")
        heard: list[dict] = []
        state(c).ops.listeners.add(heard.append)
        before = c.get("/api/workflows/plain").headers["x-revision"]
        res = c.put("/api/resources/catalogue", json={"key": "lib:plain:root", "catalogue": cat})
        filed = res.json()
        assert filed["was"] == before and filed["revision"] != before
        assert filed["revision"] == c.get("/api/workflows/plain").headers["x-revision"]
        named = c.patch("/api/workflows/plain/groups/root", json={"name": "Renamed"}).json()
        assert named["was"] == filed["revision"]
        places = [e.get("place") for e in heard if e.get("what") == "workflow"]
        assert places == [{"catalogue": cat}, {"name": "Renamed"}]
        assert heard[-1]["was"] == named["was"] and heard[-1]["revision"] == named["revision"]
        # Anything else is read whole.
        c.patch("/api/workflows/plain/groups/root", json={"asset": {}})
        assert "place" not in heard[-1]
        # As an asset, its catalogue is its place.
        c.put("/api/resources/catalogue", json={"key": "lib:plain:root", "catalogue": None})
        assert heard[-1]["place"] == {"catalogue": None}


def test_a_rename_with_an_asset_changed_too_is_read_whole(tmp_path):
    with client(tmp_path) as c:
        save(c, plain_workflow())
        heard: list[dict] = []
        state(c).ops.listeners.add(heard.append)
        url = "/api/workflows/plain/groups/root"
        for change in ({"name": "Marked", "asset": {}}, {"name": "Cleared", "asset": None}):
            assert c.patch(url, json=change).is_success
            assert "place" not in heard[-1], change
        # The answer has the name as it was kept.
        assert c.patch(url, json={"name": "  Tidied\u200b "}).json()["name"] == "Tidied"
        assert heard[-1]["place"] == {"name": "Tidied"}
