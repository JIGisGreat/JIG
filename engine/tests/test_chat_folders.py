"""Chat folders, pinned agents and a chat's own picture, and their nodes
(docs/editors/chat/chats-list.md)."""

from __future__ import annotations

from test_agents import client, make_agent
from test_resources import one_node, run_outputs


def test_chat_folders_nest_hold_chats_and_give_them_back_when_deleted(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        work = c.post("/api/chat-folders", json={"name": "Work"}).json()
        inner = c.post("/api/chat-folders", json={"name": "Projects", "parent": "Work"}).json()
        assert inner["parent"] == work["id"]
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        assert chat["folder"] is None
        moved = c.patch(f"/api/chats/{chat['id']}", json={"folder": inner["id"]}).json()
        assert moved["folder"] == inner["id"]
        assert c.get("/api/chats").json()["chats"][0]["folder"] == inner["id"]
        # A folder can't go inside itself, or inside one of its own.
        res = c.patch(f"/api/chat-folders/{work['id']}", json={"parent": inner["id"]})
        assert res.status_code == 400
        c.patch(f"/api/chat-folders/{inner['id']}", json={"name": "Plans"})
        # Deleting a folder moves what it held to its parent.
        gone = c.delete(f"/api/chat-folders/{inner['id']}").json()
        assert gone["chats"] == [chat["id"]] and gone["name"] == "Plans"
        assert c.get(f"/api/chats/{chat['id']}").json()["folder"] == work["id"]
        # Undo brings it back with its id.
        back = c.post(
            "/api/chat-folders", json={"name": "Plans", "parent": work["id"], "id": inner["id"]}
        ).json()
        assert back["id"] == inner["id"]
        names = {f["name"] for f in c.get("/api/chat-folders").json()["folders"]}
        assert names == {"Work", "Plans"}
        c.patch(f"/api/chats/{chat['id']}", json={"folder": None})
        assert c.get(f"/api/chats/{chat['id']}").json()["folder"] is None
        assert c.patch(f"/api/chats/{chat['id']}", json={"folder": "nope"}).status_code == 404


def test_the_chat_folder_nodes_and_pinned_agents(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        out = run_outputs(c, one_node("chats.new_folder", {"name": "Ideas"}, "folder", "string"))
        fid = out["o"]
        run_outputs(
            c, one_node("chats.move", {"chat": chat["id"], "folder": "Ideas"}, "chat", "string")
        )
        assert c.get(f"/api/chats/{chat['id']}").json()["folder"] == fid
        out = run_outputs(c, one_node("chats.folders", {}, "count", "int"))
        assert out["o"] == 1
        run_outputs(c, one_node("chats.delete_folder", {"folder": fid}, "folder", "string"))
        assert c.get(f"/api/chats/{chat['id']}").json()["folder"] is None

        assert agent["pinned"] is False
        pinned = c.patch(f"/api/agents/{agent['key']}", json={"pinned": True}).json()
        assert pinned["pinned"] is True


def test_a_chat_has_a_picture_of_its_own_that_undo_brings_back(tmp_path):
    from jig.paths import Paths

    pics = tmp_path / "files"
    pics.mkdir(parents=True)
    (pics / "sky.png").write_bytes(b"\x89PNG sky")
    (pics / "sea.png").write_bytes(b"\x89PNG sea")
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        assert chat["background"] is None
        url = f"/api/chats/{chat['id']}"
        sky = c.put(f"{url}/picture", json={"path": "sky.png"}).json()["background"]
        assert sky.startswith("background-") and sky.endswith(".png")
        assert c.get(f"{url}/pictures/{sky}").content == b"\x89PNG sky"
        assert c.get(f"{url}/pictures/..%2Fx.json").status_code == 404
        sea = c.put(f"{url}/picture", json={"path": "sea.png"}).json()["background"]
        # The editor's undo puts the earlier one back by its name, kept until a restart.
        assert c.patch(url, json={"background": sky}).json()["background"] == sky
        assert c.patch(url, json={"background": "nope.png"}).status_code == 404
        (pics / "notes.txt").write_text("hi")
        assert c.put(f"{url}/picture", json={"path": "notes.txt"}).status_code == 400
        # Removing it shows the agent's again.
        assert c.put(f"{url}/picture", json={}).json()["background"] is None
        c.patch(url, json={"background": sky})
        folder = Paths.under(tmp_path).chats / chat["id"]
        assert {f.name for f in folder.iterdir()} == {sky, sea}

        other = c.post("/api/chats", json={"agent": agent["key"]}).json()
        c.put(f"/api/chats/{other['id']}/picture", json={"path": "sea.png"})
        c.delete(f"/api/chats/{other['id']}")
        assert not (Paths.under(tmp_path).chats / other["id"]).exists()

    # On the next start, pictures no chat shows go.
    with client(tmp_path):
        assert {f.name for f in folder.iterdir()} == {sky}


def test_set_chat_picture_node(tmp_path):
    (tmp_path / "files").mkdir(parents=True)
    (tmp_path / "files" / "sky.png").write_bytes(b"\x89PNG sky")
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        wf = one_node(
            "chats.set_picture", {"chat": chat["id"], "path": "sky.png"}, "chat", "string"
        )
        assert run_outputs(c, wf)["o"] == chat["id"]
        got = c.get(f"/api/chats/{chat['id']}").json()
        assert got["background"].startswith("background-")
        assert (got["background_dim"], got["background_blur"]) == (50, 0)
        wf = one_node(
            "chats.set_picture",
            {"chat": chat["id"], "path": "sky.png", "dim": 20, "blur": 8},
            "chat",
            "string",
        )
        run_outputs(c, wf)
        got = c.get(f"/api/chats/{chat['id']}").json()
        assert (got["background_dim"], got["background_blur"]) == (20, 8)


def test_a_chat_picture_has_its_own_dim_and_blur(tmp_path):
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        # Half dimmed and sharp until set, as an area's background.
        assert (chat["background_dim"], chat["background_blur"]) == (50, 0)
        url = f"/api/chats/{chat['id']}"
        got = c.patch(url, json={"background_dim": 30, "background_blur": 12}).json()
        assert (got["background_dim"], got["background_blur"]) == (30, 12)
        assert c.patch(url, json={"background_dim": 101}).status_code == 400
        assert c.patch(url, json={"background_blur": -1}).status_code == 400
