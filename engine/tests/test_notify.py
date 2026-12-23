"""Notify (docs/architecture/operations/window.md#notify): a workflow's own notification, kept in
the tray as its others are, or a toast alone in the window that asked, with the sound it names; what
an automation's Show offers there instead; and Play Sound (#play-sound)."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import group, link, node, sock, state, workflow
from test_agents import Model, call, client, make_agent, say, wait_run
from test_resources import one_node
from test_show import TAB

from jig.operations import notifying
from jig.operations.notifications import _notes
from jig.storage import read_json


def ok(res) -> dict:
    assert res.status_code == 200, res.text
    return res.json()


def listed(c) -> dict[str, dict]:
    return {x["id"]: x for x in ok(c.get("/api/notifications"))}


def heard(ws, kind: str) -> dict:
    """The next event of `kind` on an events socket (`changed`'s of notifications)."""
    while True:
        m = ws.receive_json()
        if m["type"] == kind and (kind != "changed" or m["what"] == "notifications"):
            return m


def test_kept_in_the_tray_until_dismissed(tmp_path, monkeypatch):
    monkeypatch.setattr(notifying, "MOST_NOTICES", 3)
    with client(tmp_path) as c:
        agent = make_agent(c)
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            body = {"title": " Backup done ", "text": "12 files", "icon": "lucide:archive"}
            got = ok(c.post("/api/notifications", json={**body, "show": agent["key"]}))
            assert got["id"].startswith("notice:") and got["kept"] and got["title"] == "Backup done"
            assert got["show"]["kind"] == "agent" and got["show"]["key"] == agent["key"]
            assert heard(ws, "changed")["ids"] == [got["id"]]
        x = listed(c)[got["id"]]
        assert x["kind"] == "notice" and x["text"] == "12 files" and x["icon"] == "lucide:archive"
        assert x["from"] == "" and x["show"]["name"] == "Helper"
        # Kept in notifications.json, so every window and a restart agree.
        assert got["id"] in read_json(state(c).ops.paths.notifications)["notes"]

        # The newest are kept.
        ids = [ok(c.post("/api/notifications", json={"title": f"N{i}"}))["id"] for i in range(3)]
        assert set(ids) <= set(listed(c)) and got["id"] not in listed(c)

        done = ok(c.post("/api/notifications/dismiss", json={"ids": [ids[0]]}))
        assert done["dismissed"] == [ids[0]] and ids[0] not in listed(c)
        messages = [e["message"] for e in state(c).log.entries]
        assert "Notified “Backup done”" in messages


def test_a_toast_alone_goes_to_the_window_that_asked(tmp_path):
    with client(tmp_path) as c:
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            body = {"title": "Saved", "toast_only": True, "editor": "text"}
            got = ok(c.post("/api/notifications", json=body, headers=TAB))
            assert got["id"] == "" and not got["kept"]
            m = heard(ws, "notify")
            assert m["window"] == "tab-1" and m["notice"]["title"] == "Saved"
            assert m["notice"]["show"]["kind"] == "editor"
            # From no window, or one closed, every window shows it.
            ok(c.post("/api/notifications", json={"title": "All", "toast_only": True}))
            assert heard(ws, "notify")["window"] is None
            gone = {"x-jig-client": "tab-2"}
            ok(
                c.post(
                    "/api/notifications", json={"title": "Gone", "toast_only": True}, headers=gone
                )
            )
            assert heard(ws, "notify")["window"] is None
        assert listed(c) == {}


def test_refuses_what_isnt_a_notification(tmp_path):
    with client(tmp_path) as c:
        for body, status in [
            ({"title": " "}, 400),
            ({"title": "x" * 201}, 400),
            ({"title": "Hi", "text": "x" * 2001}, 400),
            ({"title": "Hi", "icon": "bell"}, 400),
            ({"title": "Hi", "icon": "lucide:<b>"}, 400),
            ({"title": "Hi", "show": "agent:nope"}, 404),
            ({"title": "Hi", "editor": "slideshow"}, 400),
            ({"title": "Hi", "show": "agent:x", "editor": "text"}, 400),
        ]:
            assert c.post("/api/notifications", json=body).status_code == status, body
        assert listed(c) == {}


def _one(type_: str, values: dict, out: str, out_type: str):
    wf = workflow(
        {
            "root": group(
                [node("n", type_, values=values), node("out", "core.group_output")],
                [link("n", out, "out", "r")],
                outputs=[sock("r", out_type, "R")],
            )
        }
    )
    wf.name = "Morning"
    return wf


def test_the_node_notifies_from_its_run(tmp_path):
    with client(tmp_path) as c:
        wf = _one("system.notify", {"title": "Hello", "toast_only": True}, "id", "string")
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            assert ok(c.post("/api/run", json={"workflow": wf.dump()}, headers=TAB))["ok"]
            m = heard(ws, "notify")
            assert m["window"] == "tab-1" and m["notice"]["from"] == "Morning"
        kept = _one("system.notify", {"title": "Kept", "icon": "lucide:sun"}, "id", "string")
        assert ok(c.post("/api/run", json={"workflow": kept.dump()}))["ok"]
        ops = state(c).ops

        async def idle():
            await ops.runs.idle()

        assert c.portal is not None
        c.portal.call(idle)
        (x,) = listed(c).values()
        assert x["title"] == "Kept" and x["icon"] == "lucide:sun"


def test_an_automations_show_is_offered_in_the_tray(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        ops = state(c).ops
        wf = _one("system.show", {"what": agent["key"]}, "shown", "bool")
        source = {"kind": "automation", "id": "a", "name": "Daily Digest"}

        async def run():
            r = ops.start_run(wf, source=source)[0]
            assert r is not None
            await r.finished_event.wait()
            return r

        assert c.portal is not None
        r = c.portal.call(run)
        assert r.status == "succeeded"
        (x,) = listed(c).values()
        assert x["kind"] == "notice" and x["wants"] == "Daily Digest"
        assert x["title"] == "Daily Digest wants to show “Helper”"
        assert x["show"]["key"] == agent["key"]

        # A request from no window, a script's, offers nothing: nobody's run asked.
        assert not ok(c.post("/api/show", json={"what": agent["key"]}))["shown"]
        assert len(listed(c)) == 1


def test_a_toast_from_a_run_whose_tab_closed_goes_to_every_window(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        wf = _one("system.notify", {"title": "Late", "toast_only": True}, "id", "string")

        async def run():
            r = ops.start_run(wf, window="tab-2")[0]
            assert r is not None and r.window == "tab-2"
            await r.finished_event.wait()

        with c.websocket_connect("/api/events?client=tab-1") as ws:
            assert c.portal is not None
            c.portal.call(run)
            m = heard(ws, "notify")
            assert m["window"] is None and m["notice"]["title"] == "Late"


def test_an_agent_asked_from_a_run_shows_in_its_window_and_tells_as_itself(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        tools = [
            {"kind": "node", "ref": ref, "approval": "never"}
            for ref in ("system.show", "system.notify")
        ]
        agent = make_agent(c, tools)
        Model(
            monkeypatch,
            call("show", what=agent["key"]),
            call("notify", title="Found it"),
            say("Done"),
        )
        wf = one_node(
            "chats.send_to_agent", {"agent": agent["key"], "message": "Go"}, "reply", "string"
        )
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            res = ok(c.post("/api/run", json={"workflow": wf}, headers=TAB))
            assert wait_run(c, res["run"])[-1]["status"] == "succeeded"
            m = heard(ws, "show")
            assert m["window"] == "tab-1" and m["target"]["key"] == agent["key"]
        (x,) = listed(c).values()
        assert x["title"] == "Found it" and x["from"] == "Helper"


def test_delete_everything_clears_workflows_notifications(tmp_path):
    with client(tmp_path) as c:
        ok(c.post("/api/notifications", json={"title": "Backup done"}))
        assert len(listed(c)) == 1
        body = {"confirm": "Delete Everything"}
        assert c.post("/api/delete-everything", json=body).is_success
        assert listed(c) == {}
        assert read_json(state(c).ops.paths.notifications)["notes"] == {}


def test_notifications_edited_by_hand_are_read_as_they_can_be(tmp_path, monkeypatch):
    monkeypatch.setattr(notifying, "MOST_NOTICES", 1)
    with client(tmp_path) as c:
        n = state(c).ops.notices
        n.notes.update(_notes({"junk": "Hi", "old": {"title": "Old", "at": "yesterday"}}))
        assert set(n.notes) == {"old"} and n.notes["old"]["at"] == 0.0
        new = ok(c.post("/api/notifications", json={"title": "New"}))["id"]
        assert set(listed(c)) == {new}


def test_a_notification_names_its_sound(tmp_path):
    with client(tmp_path) as c:
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            body = {"title": "Saved", "toast_only": True, "sound": "success"}
            ok(c.post("/api/notifications", json=body, headers=TAB))
            assert heard(ws, "notify")["notice"]["sound"] == "success"
        kept = ok(c.post("/api/notifications", json={"title": "Quiet", "sound": "none"}))
        assert listed(c)[kept["id"]]["sound"] == "none"
        # Its kind's by default, and nothing else but the window's sounds.
        assert ok(c.post("/api/notifications", json={"title": "Plain"}))["sound"] == ""
        bad = c.post("/api/notifications", json={"title": "Hi", "sound": "kazoo"})
        assert bad.status_code == 400


def test_play_sound_goes_to_the_window_that_asked(tmp_path):
    with client(tmp_path) as c:
        assert not ok(c.post("/api/sounds/play", json={"sound": "snap"}))["heard"]
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            got = ok(c.post("/api/sounds/play", json={"sound": "level-up"}, headers=TAB))
            assert got == {"sound": "level-up", "heard": True}
            m = heard(ws, "sound")
            assert m["window"] == "tab-1" and m["sound"] == "level-up"
            # From no window, or one closed, every window plays it.
            gone = {"x-jig-client": "tab-2"}
            ok(c.post("/api/sounds/play", json={"sound": "drop"}, headers=gone))
            assert heard(ws, "sound")["window"] is None
        for sound in ("kazoo", "", "none"):
            assert c.post("/api/sounds/play", json={"sound": sound}).status_code == 400


def test_the_nodes_play_their_sounds_from_their_run(tmp_path):
    with client(tmp_path) as c:
        played = _one("system.play_sound", {"sound": "achievement"}, "sound", "string")
        values = {"title": "Hi", "toast_only": True, "sound": "mention"}
        told = _one("system.notify", values, "id", "string")
        with c.websocket_connect("/api/events?client=tab-1") as ws:
            assert ok(c.post("/api/run", json={"workflow": played.dump()}, headers=TAB))["ok"]
            m = heard(ws, "sound")
            assert m["window"] == "tab-1" and m["sound"] == "achievement"
            assert ok(c.post("/api/run", json={"workflow": told.dump()}, headers=TAB))["ok"]
            assert heard(ws, "notify")["notice"]["sound"] == "mention"
        # A Notify saved before it had a Sound makes a notification's.
        old = _one("system.notify", {"title": "Old"}, "id", "string")
        assert ok(c.post("/api/run", json={"workflow": old.dump()}))["ok"]
        ops = state(c).ops

        async def idle():
            await ops.runs.idle()

        assert c.portal is not None
        c.portal.call(idle)
        (x,) = listed(c).values()
        assert x["title"] == "Old" and x["sound"] == ""


def test_a_run_logs_each_sound_and_notification_once(tmp_path):
    """Play Sound or Notify in a repeat zone writes its line once a run, not once a pass."""
    with client(tmp_path) as c:
        ops = state(c).ops

        def lines() -> list[str]:
            return [e["message"] for e in ops.log.entries if "“" in e["message"]]

        for run in ("r1", "r1", "r2"):
            ops.play_sound("snap", {"kind": "run", "run": run})
        ops.play_sound("drop", {"kind": "run", "run": "r1"})
        assert lines() == ["Played the sound “snap”"] * 2 + ["Played the sound “drop”"]
        # A request's is logged each time, a toast's and a kept one's alike.
        for _ in range(2):
            ok(c.post("/api/notifications", json={"title": "Hi", "toast_only": True}))
        assert lines()[-2:] == ["Notified “Hi”"] * 2


def test_the_sounds_are_the_windows_library():
    """The engine's names are the editor's files (`static/sounds/<pack>/`), every pack the same."""
    root = Path(__file__).resolve().parents[2] / "static" / "sounds"
    packs = [p for p in root.iterdir() if p.is_dir()] if root.is_dir() else []
    if not packs:
        pytest.skip("no static/sounds here")
    for pack in packs:
        assert {f.stem for f in pack.glob("*.mp3")} == set(notifying.SOUNDS), pack.name
    assert len(set(notifying.SOUNDS)) == 78
    assert notifying.sound_name("add-to-cart") == "Add to Cart"
    assert notifying.sound_name("toggle-on") == "Toggle On"


def test_a_runs_notification_says_whose_and_what_it_had_read(tmp_path):
    """A run's notification names who told, "A workflow" for one without a name, so the window
    can head it with that and it can't pass for JIG's own; one raised after reading from
    outside is marked, so an agent that lists it counts as reading others' words."""
    from jig.nodes.system.notifications import told_outside

    with client(tmp_path) as c:
        ops = state(c).ops
        assert c.portal is not None
        plain = c.portal.call(lambda: ops.notify("Plain", cause={"kind": "run", "run": "quiet"}))
        ops.untrusted.add_read("run:planted", [{"kind": "page", "url": "https://example.com"}])
        told = c.portal.call(
            lambda: ops.notify("Allow it", cause={"kind": "run", "run": "planted"})
        )
        assert plain["from"] == "A workflow" and "read" not in plain
        assert told["from"] == "A workflow" and told["read"] is True
        found = told_outside(list(listed(c).values()))
    assert found == [{"kind": "notice", "from": "A workflow", "title": "Allow it"}]
