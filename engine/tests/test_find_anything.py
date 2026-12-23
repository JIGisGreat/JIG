"""Find Anything (docs/architecture/operations/window.md#find-anything): what's been made, found by
name, description and tags, closest first, in the window's project unless asked for all."""

from __future__ import annotations

from pathlib import Path

from helpers import state
from test_agents import client, make_agent
from test_assets import doc, grp
from test_calendar import calendar, event
from test_contacts import contact
from test_fonts import face, upload
from test_layouts import make_widget
from test_projects import add, make, one_node

from jig.themes import store


def find(c, q: str, headers: dict | None = None, **params) -> dict:
    res = c.get("/api/search", params={"q": q, **params}, headers=headers or {})
    assert res.status_code == 200, res.text
    return res.json()


def names(got: dict, kind: str | None = None) -> list[str]:
    return [r["name"] for r in got["results"] if kind is None or r["kind"] == kind]


def test_everything_made_is_found_by_name_description_and_tags(tmp_path):
    with client(tmp_path) as c:
        flow = doc("garden", {"root": grp([], [])}, name="Water the Garden")
        flow["groups"]["root"]["asset"] = {"description": "Daily", "tags": ["plants"]}
        assert c.put("/api/workflows/garden", json=flow).status_code == 200
        agent = make_agent(c)
        c.patch(f"/api/agents/{agent['id']}", json={"name": "Gardener"})
        make_widget(c, name="Rain Gauge", description="How much fell in the garden")
        c.post("/api/prompts", json={"name": "Garden Notes", "text": "Hi"})
        tl = c.post("/api/task-lists", json={"name": "Garden Jobs"}).json()
        c.post("/api/tasks", json={"title": "Weed the beds", "list": tl["id"], "tags": "garden"})
        chat = c.post("/api/chats", json={"agent": agent["key"], "title": "Garden plans"}).json()
        c.post("/api/chats", json={"agent": agent["key"], "title": "Garden", "temporary": True})
        calendar(c)
        event(c, title="Seed swap", start="2026-11-09T14:00", location="Garden centre")
        contact(c, given="Rose", family="Gardner", organization="Allotments")

        got = find(c, "garden")
        kinds = {r["kind"] for r in got["results"]}
        assert {"workflow", "agent", "layout", "prompt", "task_list", "task", "chat"} <= kinds
        assert {"event", "contact"} <= kinds and got["unsearched"] == []
        # The name before a description or tags, and a temporary chat not at all.
        assert names(got, "chat") == ["Garden plans"]
        top = got["results"][0]
        assert top["score"] >= got["results"][-1]["score"]
        wf = next(r for r in got["results"] if r["kind"] == "workflow")
        assert wf["key"] == "lib:garden:root" and wf["id"] == "garden"
        assert wf["description"] == "Daily"
        assert names(find(c, "plants"), "workflow") == ["Water the Garden"]
        ev = next(r for r in got["results"] if r["kind"] == "event")
        assert ev["key"].startswith("event:") and ev["calendar"] and ev["begins"]
        assert next(r for r in got["results"] if r["kind"] == "chat")["id"] == chat["id"]

        # Typos are forgiven, as the editor's search forgives them.
        assert "Gardener" in names(find(c, "gardner", kinds="agent"))
        # Kinds keep those; one it doesn't know is refused.
        assert {r["kind"] for r in find(c, "garden", kinds="task,layout")["results"]} == {
            "task",
            "layout",
        }
        assert c.get("/api/search", params={"q": "x", "kinds": "texts"}).status_code == 400

        # A limit of each kind, and how many each had.
        for i in range(4):
            c.post("/api/tasks", json={"title": f"Garden bed {i}", "list": tl["id"]})
        some = find(c, "garden bed", kinds="task", limit=2)
        # Weed the beds too, by its tag and a word.
        assert len(some["results"]) == 2 and some["found"]["task"] == 5
        assert names(some) == ["Garden bed 0", "Garden bed 1"]


def test_in_a_project_only_what_it_has_is_found_unless_all_are_asked(tmp_path):
    with client(tmp_path) as c:
        p = make(c, name="Orchard")
        other = make(c, name="Garage")
        here = {"x-jig-project": p["key"]}
        # Made in the window's project, it joins it.
        c.post("/api/layouts", json={"name": "Apple Count"}, headers=here)
        make_widget(c, name="Apple Press")
        tl = c.post("/api/task-lists", json={"name": "Apple Jobs"}).json()
        inbox_task = c.post("/api/tasks", json={"title": "Apple pie"}).json()
        c.post("/api/tasks", json={"title": "Apple tart", "list": tl["id"]})
        add(c, p["id"], keys=[f"task:{inbox_task['id']}"])
        drafts = make(c, type="collection", name="Apple Drafts", parents=[p["key"]])
        make(c, type="collection", name="Apple Bin", parents=[other["key"]])

        got = find(c, "apple", headers=here)
        assert names(got, "layout") == ["Apple Count"]
        # The tasks it has, but not lists it doesn't (the Inbox is always listed).
        assert names(got, "task") == ["Apple pie"] and names(got, "task_list") == []
        assert names(got, "collection") == ["Apple Drafts"]
        # A list it has whole brings its tasks.
        add(c, p["id"], keys=[f"task_list:{tl['id']}"])
        assert set(names(find(c, "apple", headers=here), "task")) == {"Apple pie", "Apple tart"}
        # Projects are always found, to go to another.
        assert names(find(c, "garage", headers=here), "project") == ["Garage"]

        every = find(c, "apple", headers=here, all_projects=True)
        assert set(names(every, "layout")) == {"Apple Count", "Apple Press"}
        assert set(names(every, "collection")) == {"Apple Drafts", "Apple Bin"}
        # Or another project named, which must be there.
        assert names(find(c, "apple", project=drafts["key"]), "layout") == []
        assert c.get("/api/search", params={"q": "a", "project": "project:nope"}).status_code == 404


def test_find_anything_is_a_node_in_the_runs_project(tmp_path):
    with client(tmp_path) as c:
        p = make(c, name="Orchard")
        c.post("/api/layouts", json={"name": "Apple Count"}, headers={"x-jig-project": p["key"]})
        make_widget(c, name="Apple Press")
        # In the run's project, as the window's is the request's.
        c.headers["x-jig-project"] = p["key"]
        found = one_node(c, "library.find_anything", {"query": "apple"}, "results", "json")
        assert isinstance(found, list) and [r["name"] for r in found] == ["Apple Count"]
        values = {"query": "apple", "all_projects": True, "kinds": ["layout"]}
        assert one_node(c, "library.find_anything", values, "count", "int") == 2
        # A run whose project is gone finds as outside one, as the window does.
        assert c.delete(f"/api/projects/{p['id']}").status_code == 200
        assert one_node(c, "library.find_anything", values, "count", "int") == 2


def test_chats_events_and_contacts_names_are_kept_between_their_changes(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"], "title": "Garden plans"}).json()
        calendar(c)
        ev = event(c, title="Seed swap", start="2026-11-09T14:00")
        person = contact(c, given="Rose", family="Gardner")
        db = state(c).ops.chats.db
        reads: list[str] = []
        one = db.one

        async def counted(which, text, variables=None):
            if text.lstrip().startswith("SELECT") and "FROM" in text:
                table = text.split("FROM")[1].split()[0]
                if table in ("chat", "event", "contact"):
                    reads.append(table)
            return await one(which, text, variables)

        db.one = counted
        assert names(find(c, "")) and sorted(reads) == ["chat", "contact", "event"]
        # Searched again, nothing has changed: nothing is read.
        reads.clear()
        assert names(find(c, "seed"), "event") == ["Seed swap"] and reads == []

        # Each change is found by the next search.
        assert c.patch(f"/api/chats/{chat['id']}", json={"title": "Bean rows"}).is_success
        reads.clear()
        assert names(find(c, "bean"), "chat") == ["Bean rows"] and "chat" in reads
        assert c.patch(f"/api/calendar-events/{ev['id']}", json={"title": "Bulb swap"}).is_success
        assert names(find(c, "bulb"), "event") == ["Bulb swap"]
        assert c.delete(f"/api/contacts/{person['id']}").is_success
        assert names(find(c, "rose"), "contact") == []
        reads.clear()
        find(c, "rose")
        assert reads == []


def test_themes_and_fonts_are_found_and_shown(tmp_path):
    with client(tmp_path) as c:
        theme = c.post("/api/themes", json={"name": "Harbour Fog", "tags": ["misty"]}).json()
        font = upload(c, face(), "Harbour-Regular.ttf")
        c.patch(f"/api/fonts/{font['id']}", json={"name": "Harbour Sans"})
        got = find(c, "harbour")
        assert names(got, "theme") == ["Harbour Fog"] and names(got, "font") == ["Harbour Sans"]
        assert names(find(c, "misty"), "theme") == ["Harbour Fog"]
        found = {r["kind"]: (r["key"], r["id"]) for r in got["results"]}
        assert found["theme"] == (theme["key"], theme["id"])
        assert found["font"] == (font["key"], font["id"])
        # The built-in ones too, part of the app.
        themes = state(c).ops.themes
        # `conftest.py` leaves them out of the store; they're beside it.
        themes.built_in_folder, themes._built_in = Path(store.__file__).parent / "built_in", None
        assert names(find(c, "jig default", kinds="theme"))[0] == "JIG Default"
        # Show takes their keys, as the command palette opens them.
        for key in (theme["key"], font["key"]):
            res = c.post("/api/show", json={"what": key})
            assert res.status_code == 200 and res.json()["key"] == key, res.text
