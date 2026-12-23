"""Show (docs/architecture/operations/window.md#show): one thing shown in the window that asked, a
request's or a run's, as the command palette opens it; nothing from no window."""

from __future__ import annotations

from helpers import group, link, node, sock, state, workflow
from test_agents import client, make_agent
from test_automations import save
from test_run_workflow import caller

from jig.operations import CLIENT
from jig.operations.showing import EDITORS
from jig.registry import default_registry
from jig.runs import BACKGROUND
from jig.sharing.views import CONTENT

TAB = {"x-jig-client": "tab-1"}


def show(c, headers: dict | None = None, **body) -> dict:
    res = c.post("/api/show", json=body, headers=headers or {})
    assert res.status_code == 200, res.text
    return res.json()


def shown(ws) -> dict:
    """The next `show` event on an events socket."""
    while (m := ws.receive_json())["type"] != "show":
        pass
    return m


def test_show_goes_to_the_window_that_asked(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        (tmp_path / "files").mkdir(exist_ok=True)
        (tmp_path / "files" / "notes.md").write_text("Hi")
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            got = show(c, TAB, what=agent["key"])
            assert got["shown"] and got["kind"] == "agent" and got["name"] == "Helper"
            m = shown(ws)
            assert m["window"] == "tab-1" and m["target"]["key"] == agent["key"]
            assert m["target"]["id"] == agent["id"]

            # A file by its path, with what the palette opens it by; an editor by its type.
            got = show(c, TAB, what="notes.md")
            assert got["kind"] == "file" and got["extension"] == "md" and got["mime"]
            assert shown(ws)["target"]["path"] == str(tmp_path / "files" / "notes.md")
            got = show(c, TAB, editor="text")
            assert got["name"] == "Text Editor" and shown(ws)["target"]["kind"] == "editor"

            # A workspace of the saved layout, by its name in any case or its id.
            layout = {
                "version": 1,
                "active": "w1",
                "workspaces": [
                    {"id": "w1", "name": "Home", "home": True},
                    {"id": "w2", "name": "Database"},
                    {"id": "w3", "name": "My Garden"},
                ],
            }
            assert c.put("/api/layout", json=layout).status_code == 200
            got = show(c, TAB, what="workspace:database")
            assert got["kind"] == "workspace" and got["id"] == "w2" and got["name"] == "Database"
            assert shown(ws)["target"]["key"] == "workspace:w2"
            assert show(c, TAB, what="workspace:w1")["name"] == "Home"
            assert shown(ws)["target"]["id"] == "w1"
            assert show(c, TAB, what="workspace:my garden")["id"] == "w3"
            shown(ws)

            # A page of the docs, at a heading, named as the docs link to each other.
            got = show(c, TAB, what="doc:editors/window/forms#tooltips")
            assert got["kind"] == "doc"
            assert got["key"] == "doc:docs/editors/window/forms.md#tooltips"
            assert got["id"] == "docs/editors/window/forms.md#tooltips"
            assert got["name"] == "Forms and tooltips › Tooltips"
            assert shown(ws)["target"]["kind"] == "doc"
            assert show(c, TAB, what="doc:docs/README.md")["id"] == "docs/README.md"
            shown(ws)

            # Another tab's, or a script's without one, isn't shown: no window is that tab.
            assert not show(c, {"x-jig-client": "tab-2"}, what=agent["key"])["shown"]
            assert not show(c, what=agent["key"])["shown"]
        # The tab gone, nothing is shown there either.
        assert not show(c, TAB, what=agent["key"])["shown"]
        messages = [e["message"] for e in state(c).log.entries]
        assert "Showed the agent “Helper”" in messages
        assert "Didn't show the agent “Helper”: no window to show it in" in messages


def test_show_refuses_what_names_nothing(tmp_path):
    with client(tmp_path) as c:
        for body, status in [
            ({}, 400),
            ({"what": "agent:nope", "editor": "text"}, 400),
            ({"editor": "nowhere"}, 400),
            ({"what": "agent:nope"}, 404),
            ({"what": "texts:x"}, 400),
            ({"what": "missing.md"}, 404),
            ({"what": "workspace:Nowhere"}, 404),
            ({"what": "doc:nowhere"}, 404),
            ({"what": "doc:editors/window/forms#nowhere"}, 404),
        ]:
            assert c.post("/api/show", json=body).status_code == status, body


def _showing(what: str) -> dict:
    return workflow(
        {
            "root": group(
                [
                    node("s", "system.show", values={"what": what}),
                    node("out", "core.group_output"),
                ],
                [link("s", "shown", "out", "r")],
                outputs=[sock("r", "bool", "Shown")],
            )
        }
    ).dump()


def test_a_run_shows_in_the_window_it_was_started_from(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            res = c.post("/api/run", json={"workflow": _showing(agent["key"])}, headers=TAB)
            assert res.json()["ok"], res.text
            m = shown(ws)
            assert m["window"] == "tab-1" and m["target"]["kind"] == "agent"
        ops = state(c).ops
        run = ops.runs.get(res.json()["run"])
        assert run is not None and run.window == "tab-1"


def test_runs_keep_their_window_and_automations_have_none(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        wf = workflow({"root": group([], [])})

        async def start():
            CLIENT.set("tab-1")
            return (
                ops.start_run(wf)[0],
                ops.start_run(wf, source={"kind": "automation", "id": "a", "name": "A"})[0],
                ops.start_run(wf, window="tab-2")[0],
                # A dashboard's or a widget's data refreshing.
                ops.start_run(wf, klass=BACKGROUND)[0],
            )

        assert c.portal is not None
        mine, auto, given, background = c.portal.call(start)
        assert mine is not None and mine.window == "tab-1"
        assert auto is not None and auto.window is None
        assert given is not None and given.window == "tab-2"
        assert background is not None and background.window is None


def test_run_workflows_run_shows_in_its_parents_window(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        g = _showing(agent["key"])["groups"]["root"]
        key = save(c, "shower", "Shower", g)
        wf = {
            "id": "caller",
            "name": "Caller",
            "root": "root",
            "groups": {"root": caller(key, inputs={})},
        }
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            assert c.post("/api/run", json={"workflow": wf}, headers=TAB).json()["ok"]
            m = shown(ws)
            assert m["window"] == "tab-1" and m["target"]["key"] == agent["key"]


def test_a_tab_reconnecting_stays_a_window(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.window_opened("tab-1")
        ops.window_opened("tab-1")  # its new socket opens before the old one closes
        ops.window_closed("tab-1")
        assert ops._windows["tab-1"] == 1
        ops.window_closed("tab-1")
        assert "tab-1" not in ops._windows


def test_an_agent_asks_before_it_shows():
    nodes = {n["id"]: n for n in default_registry().descriptor()["nodes"]}
    assert nodes["system.show"]["side_effects"] and "side_effects" not in nodes["system.notify"]


def test_shows_editors_are_the_editor_types():
    # A canvas's own area is no editor type: there's nothing to show in one.
    assert set(EDITORS) == set(CONTENT) - {"canvas"}
