"""Runs carry their project (docs/library/projects.md#runs-carry-their-project): from the window,
the run that started them, or what names one; and what the user or a run makes joins it."""

import pytest
from helpers import OUT, link, node, sock, state
from test_agents import client, make_agent, save
from test_assets import doc, grp, run
from test_automations import wait_done
from test_projects import get, make

from jig.operations import PLACE, user
from jig.projects import project_key


def window(p: dict, collection: dict | None = None) -> dict:
    """The headers of a request from a window in `p`, with `collection` active."""
    return {
        "x-jig-project": p["key"],
        **({"x-jig-collection": collection["key"]} if collection else {}),
    }


def says_its_project(wf_id: str = "w") -> dict:
    """A workflow that gives the name of the project it runs in and saves a file there."""
    return doc(
        wf_id,
        {
            "root": grp(
                [
                    node("g", "projects.get"),
                    node("s", "file.save_text", values={"text": "hi", "file": "made/a.txt"}),
                    OUT,
                ],
                [link("g", "name", "s", "text"), link("s", "text", "out", "r")],
                outputs=[sock("r", "string", "R")],
                asset={},
            )
        },
        "Says",
    )


def test_what_the_user_makes_in_a_window_joins_its_project_and_collection(tmp_path):
    with client(tmp_path) as c:
        p = make(c)
        bin_ = make(c, type="collection", name="Drafts", parents=[p["key"]])
        other = make(c, type="collection", name="Elsewhere")
        here = window(p, bin_)
        w = c.post("/api/layouts", json={"name": "W"}, headers=here).json()
        save(c, says_its_project())  # no window: in no project
        c.put("/api/workflows/v", json={**says_its_project("v"), "name": "V"}, headers=here)
        assert get(c, bin_["id"])["keys"] == [w["key"], "lib:v:root"]
        assert get(c, p["id"])["keys"] == [w["key"], "lib:v:root"]
        assert w["project"] == p["key"]

        # A collection that isn't in the window's project is left out; so is a project that's gone.
        c.post("/api/layouts", json={"name": "X"}, headers=window(p, other))
        assert len(get(c, p["id"])["keys"]) == 3 and get(c, other["id"])["keys"] == []
        gone = {"x-jig-project": "project:0123456789ab"}
        assert c.post("/api/layouts", json={"name": "Y"}, headers=gone).json()["project"] is None

        # A file made joins once; one inside a folder that's in it already isn't added again.
        ops = state(c).ops
        token = PLACE.set({"project": p["key"]})
        try:
            ops.make_folder("notes", cause=user())
            ops.write_file("notes/a.txt", "a", cause=user())
            ops.write_file("b.txt", "b", cause=user())
            ops.write_file("b.txt", "again", cause=user())  # there already: not made
        finally:
            PLACE.reset(token)
        files = tmp_path / "files"
        assert get(c, p["id"])["paths"] == [str(files / "notes"), str(files / "b.txt")]


def test_what_s_made_in_a_collection_joins_every_project_it_s_in(tmp_path):
    with client(tmp_path) as c:
        p, q = make(c), make(c, name="Pond")
        shared = make(c, type="collection", name="Shared", parents=[p["key"], q["key"]])
        w = c.post("/api/layouts", json={"name": "W"}, headers=window(p, shared)).json()
        for r in (p, q, shared):
            assert get(c, r["id"])["keys"] == [w["key"]]


def test_a_run_is_in_its_window_s_project_and_a_run_it_starts_too(tmp_path):
    with client(tmp_path) as c:
        p = make(c, name="Pond")
        bin_ = make(c, type="collection", name="Fish", parents=[p["key"]])
        save(c, says_its_project("inner"))
        outer = doc(
            "outer",
            {
                "root": grp(
                    [
                        node(
                            "r",
                            "workflows.run",
                            values={"workflow": "lib:inner:root", "wait": True},
                        ),
                        OUT,
                    ],
                    [link("r", "results", "out", "r")],
                    outputs=[sock("r", "json", "R")],
                )
            },
        )
        body = c.post("/api/run", json={"workflow": outer}, headers=window(p, bin_)).json()
        assert body["ok"], body
        done = wait_done(c, body["run"])
        assert done["status"] == "succeeded", done
        queued = {r["id"]: r for r in c.get("/api/queue").json()["runs"]}
        assert all(
            r["place"] == {"project": p["key"], "collection": bin_["key"]} for r in queued.values()
        )
        made = str(tmp_path / "files" / "made")
        assert get(c, bin_["id"])["paths"] == [made] and get(c, p["id"])["paths"] == [made]

        # Outside any project, Get Project with no key says so.
        alone = run(c, says_its_project("x"))
        assert alone["status"] == "failed" and "isn't in a project" in alone["error"]["message"]


def test_automations_widgets_and_chats_name_the_project_their_runs_run_in(tmp_path):
    with client(tmp_path) as c:
        p = make(c, name="Pond")
        save(c, says_its_project())
        a = c.post(
            "/api/automations",
            json={"name": "A", "run": {"workflow": "lib:w:root"}},
            headers=window(p),
        ).json()
        assert a["project"] == p["key"] and "automation:" + a["id"] in get(c, p["id"])["keys"]
        started = c.post(f"/api/automations/{a['id']}/run").json()  # no window: still its project
        assert wait_done(c, started["run"])["status"] == "succeeded"
        assert state(c).ops.runs.get(started["run"]).place == {"project": p["key"]}

        # Moved out of any project, its runs are in none.
        c.patch(f"/api/automations/{a['id']}", json={"project": None})
        started = c.post(f"/api/automations/{a['id']}/run", headers=window(p)).json()
        wait_done(c, started["run"])
        assert state(c).ops.runs.get(started["run"]).place == {}
        bad = c.patch(f"/api/automations/{a['id']}", json={"project": "collection:abc"})
        assert bad.status_code == 400

        w = c.patch(
            f"/api/layouts/{c.post('/api/layouts', json={'name': 'W'}).json()['id']}",
            json={"project": p["key"]},
        ).json()
        assert w["project"] == p["key"]

        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}, headers=window(p)).json()
        assert chat["project"] == p["key"] and f"chat:{chat['id']}" in get(c, p["id"])["keys"]
        temp = c.post(
            "/api/chats", json={"agent": agent["key"], "temporary": True}, headers=window(p)
        ).json()
        assert f"chat:{temp['id']}" not in get(c, p["id"])["keys"]
        c.patch(f"/api/chats/{temp['id']}", json={"temporary": False})
        assert f"chat:{temp['id']}" in get(c, p["id"])["keys"]
        moved = c.patch(f"/api/chats/{chat['id']}", json={"project": ""}).json()
        assert moved["project"] is None

        # Update Chat's Project is picked as a socket, as Update Automation's is: not picked, it's
        # kept; picked and left empty, the chat's turns run in none.
        def update_chat(values: dict, picked: bool) -> dict:
            fields = [{"id": "project", "name": "Project", "type": "string"}] if picked else []
            n = node("n", "chats.update", values={"chat": chat["id"], **values})
            n["items"] = {"fields": fields}
            out = [sock("r", "string", "R")]
            d = doc("u", {"root": grp([n, OUT], [link("n", "chat", "out", "r")], outputs=out)})
            assert run(c, d)["status"] == "succeeded"
            return c.get(f"/api/chats/{chat['id']}").json()

        assert update_chat({"project": p["key"]}, True)["project"] == p["key"]
        assert update_chat({"title": "Kept in Pond"}, False)["project"] == p["key"]
        assert update_chat({"project": ""}, True)["project"] is None


def test_a_project_s_key_is_checked():
    assert project_key("") is None and project_key(None) is None
    assert project_key("0123456789ab") == "project:0123456789ab"
    with pytest.raises(ValueError):
        project_key("collection:0123456789ab")
