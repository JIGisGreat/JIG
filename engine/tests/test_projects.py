"""Projects and collections (docs/library/projects.md): pointers, parents, the nodes, and pointers
kept true as what they point to is deleted or moved."""

from helpers import OUT, link, node, sock, state
from test_agents import client, make_agent, save
from test_assets import ADD_TEN, doc, grp, run
from test_layouts import make_widget

from jig.projects import record_id


def make(c, **fields) -> dict:
    res = c.post("/api/projects", json={"name": "Garden", **fields})
    assert res.status_code == 200, res.text
    return res.json()


def add(c, ref: str, keys=(), paths=()) -> dict:
    res = c.post(f"/api/projects/{ref}/items", json={"keys": list(keys), "paths": list(paths)})
    assert res.status_code == 200, res.text
    return res.json()


def get(c, ref: str) -> dict:
    return c.get(f"/api/projects/{ref}").json()


def test_a_new_project_named_as_another_is_numbered(tmp_path):
    # QA-122: three News made three "Project"s, which Settings For couldn't tell apart.
    with client(tmp_path) as c:
        made = [make(c, name="Project")["name"] for _ in range(3)]
        assert made == ["Project", "Project.001", "Project.002"]
        # A collection's name isn't a project's: each kind numbers its own.
        assert make(c, type="collection", name="Project")["name"] == "Project"


def test_a_project_is_a_file_of_pointers_and_collections_sit_inside_it(tmp_path):
    with client(tmp_path) as c:
        p = make(c)
        assert p["key"] == f"project:{p['id']}" and p["projects"] == [p["key"]]
        assert (tmp_path / "data" / "projects" / f"{p['id']}.json").is_file()
        assert c.post("/api/projects", json={"name": "X", "parents": [p["key"]]}).status_code == 400
        assert c.post("/api/projects", json={"name": "  "}).status_code == 400

        bin_ = make(c, type="collection", name="Drafts", parents=[p["key"]])
        inner = make(c, type="collection", name="Old", parents=[bin_["key"]])
        assert bin_["key"] == f"collection:{bin_['id']}"
        assert inner["projects"] == [p["key"]]
        loose = make(c, type="collection", name="Loose")
        assert loose["projects"] == []

        # A collection can't go inside itself, nor into one inside it.
        url = f"/api/projects/{bin_['id']}"
        assert c.patch(url, json={"parents": [inner["key"]]}).status_code == 400
        assert c.patch(url, json={"parents": [bin_["key"]]}).status_code == 400
        assert c.patch(url, json={"colour": "red"}).status_code == 400

        listed = c.get("/api/projects").json()["projects"]
        assert [x["name"] for x in listed] == ["Garden"]
        found = c.get("/api/projects", params={"kind": "collection", "parent": p["key"]}).json()
        assert [x["name"] for x in found["projects"]] == ["Drafts"]
        assert len(c.get("/api/projects?kind=collection").json()["projects"]) == 3

        # Deleting a project takes its collections with it, and nothing it points to.
        w = make_widget(c)
        add(c, inner["id"], keys=[w["key"]])
        gone = c.delete(f"/api/projects/{p['id']}").json()
        assert gone["key"] == p["key"] and gone["unlinked"] == []
        assert [x["name"] for x in gone["deleted"]] == ["Garden", "Drafts", "Old"]
        assert [x["name"] for x in c.get("/api/projects?kind=collection").json()["projects"]] == [
            "Loose"
        ]
        assert c.get(f"/api/layouts/{w['id']}").status_code == 200


def test_what_s_added_to_a_collection_joins_its_project_and_removing_leaves_both(tmp_path):
    files = tmp_path / "files"
    (files / "notes").mkdir(parents=True)
    (files / "notes" / "a.txt").write_text("a")
    with client(tmp_path) as c:
        p = make(c)
        bin_ = make(c, type="collection", name="Drafts", parents=[p["key"]])
        w = make_widget(c)
        got = add(c, bin_["key"], keys=[w["key"], w["key"]], paths=["notes"])
        assert got["keys"] == [w["key"]]
        assert got["paths"] == [str(files / "notes")]
        assert get(c, p["id"])["keys"] == [w["key"]]

        assert c.post(f"/api/projects/{p['id']}/items", json={"paths": ["gone"]}).status_code == 404
        assert c.post(f"/api/projects/{p['id']}/items", json={"keys": ["C:x"]}).status_code == 400
        assert c.post(f"/api/projects/{p['id']}/items", json={}).status_code == 400

        items = c.get(f"/api/projects/{p['id']}/items").json()["items"]
        assert items == [
            {"key": w["key"], "kind": "layout", "name": "Adder"},
            {"path": str(files / "notes"), "kind": "folder", "name": "notes", "missing": False},
        ]
        only = c.get(f"/api/projects/{p['id']}/items", params={"kind": "folder"}).json()
        assert len(only["items"]) == 1

        # Out of the project, out of its collections too; out of a collection, still in it.
        c.post(f"/api/projects/{bin_['id']}/items/remove", json={"paths": ["notes"]})
        assert get(c, p["id"])["paths"] == [str(files / "notes")]
        c.post(f"/api/projects/{p['id']}/items/remove", json={"keys": [w["key"]]})
        assert get(c, bin_["id"])["keys"] == []

        # A collection moved into a project brings what's in it.
        loose = make(c, type="collection", name="Loose")
        add(c, loose["id"], keys=["chat:abc"])
        c.patch(f"/api/projects/{loose['id']}", json={"parents": [p["key"]]})
        assert get(c, p["id"])["keys"] == ["chat:abc"]


def test_a_collection_can_be_in_several_projects_and_collections(tmp_path):
    with client(tmp_path) as c:
        a, b = make(c, name="A"), make(c, name="B")
        shared = make(c, type="collection", name="Shared", parents=[a["key"]])
        inner = make(c, type="collection", name="Inner", parents=[shared["key"]])
        other = make(c, type="collection", name="Other", parents=[a["key"]])
        add(c, inner["id"], keys=["chat:abc"])
        assert get(c, b["id"])["keys"] == []

        # Linked into B as well: what's in it joins B, and what's added later joins both.
        url = f"/api/projects/{shared['id']}"
        res = c.patch(url, json={"parents": [a["key"], b["key"], other["key"]]})
        assert res.status_code == 200, res.text
        assert sorted(get(c, inner["id"])["projects"]) == sorted([a["key"], b["key"]])
        assert get(c, b["id"])["keys"] == ["chat:abc"]
        add(c, inner["id"], keys=["agent:x"])
        assert get(c, a["id"])["keys"] == get(c, b["id"])["keys"] == ["chat:abc", "agent:x"]
        found = c.get("/api/projects", params={"kind": "collection", "parent": b["key"]}).json()
        assert [x["name"] for x in found["projects"]] == ["Shared"]

        # The cycle check walks every parent.
        bad = c.patch(f"/api/projects/{other['id']}", json={"parents": [inner["key"]]})
        assert bad.status_code == 400

        # A window in B with Inner active: what it makes joins Inner.
        here = {"x-jig-project": b["key"], "x-jig-collection": inner["key"]}
        w = c.post("/api/layouts", json={"name": "W"}, headers=here).json()
        assert w["key"] in get(c, inner["id"])["keys"]

        # Deleting A unlinks Shared, which B still has, and deletes Other, which only A had.
        gone = c.delete(f"/api/projects/{a['id']}").json()
        assert [x["name"] for x in gone["deleted"]] == ["A", "Other"]
        assert gone["unlinked"] == [
            {"key": shared["key"], "parents": [a["key"], b["key"], other["key"]]}
        ]
        assert get(c, shared["id"])["parents"] == [b["key"]]
        # Undone as the editor does it: made again, parents first, then linked again.
        for d in gone["deleted"]:
            assert c.post("/api/projects", json=d).status_code == 200
        for u in gone["unlinked"]:
            c.patch(f"/api/projects/{record_id(u['key'])}", json={"parents": u["parents"]})
        assert get(c, shared["id"])["parents"] == [a["key"], b["key"], other["key"]]

        # Deleting B now leaves them in A alone.
        c.delete(f"/api/projects/{b['id']}")
        assert get(c, inner["id"])["projects"] == [a["key"]]


def test_deleting_a_thing_removes_its_pointers(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        p = make(c)
        bin_ = make(c, type="collection", name="Drafts", parents=[p["key"]])
        save(c, doc("wf", {"root": ADD_TEN}, "Add Ten"))
        w = make_widget(c)
        lst = ops.create_task_list({"name": "Jobs"})
        task = ops.create_task({"title": "Dig", "list": lst["id"]})
        other = ops.create_task({"title": "Rake"})
        keys = [
            "lib:wf:root",
            w["key"],
            f"task_list:{lst['id']}",
            f"task:{task['id']}",
            f"task:{other['id']}",
            "agent:kept",
        ]
        add(c, bin_["id"], keys=keys)

        assert c.delete("/api/workflows/wf").status_code == 200
        assert c.delete(f"/api/layouts/{w['id']}").status_code == 200
        ops.delete_task(other["id"])
        assert c.delete(f"/api/task-lists/{lst['id']}").status_code == 200
        assert get(c, p["id"])["keys"] == ["agent:kept"]
        assert get(c, bin_["id"])["keys"] == ["agent:kept"]

        # A chat's own list, for its agent's steps, goes with the chat, and so do its pointers.
        chat = c.post("/api/chats", json={"agent": make_agent(c)["key"]}).json()
        steps = ops.create_task_list({"id": f"chat-{chat['id']}", "name": "S", "chat": chat["id"]})
        step = ops.create_task({"title": "Look", "list": steps["id"]})
        add(c, bin_["id"], keys=[f"task_list:{steps['id']}", f"task:{step['id']}"])
        assert c.delete(f"/api/chats/{chat['id']}").status_code == 200
        assert get(c, p["id"])["keys"] == ["agent:kept"]
        assert get(c, bin_["id"])["keys"] == ["agent:kept"]


def test_a_file_moved_or_deleted_in_jig_takes_its_pointers_with_it(tmp_path):
    files = tmp_path / "files"
    (files / "notes" / "deep").mkdir(parents=True)
    (files / "notes" / "deep" / "a.txt").write_text("a")
    (files / "b.txt").write_text("b")
    with client(tmp_path) as c:
        ops = state(c).ops
        p = make(c)
        add(c, p["id"], paths=["notes", "notes/deep/a.txt", "b.txt"])

        ops.move_file("notes", name="kept")
        assert get(c, p["id"])["paths"] == [
            str(files / "kept"),
            str(files / "kept" / "deep" / "a.txt"),
            str(files / "b.txt"),
        ]
        ops.delete_file("kept", contents=True)
        assert get(c, p["id"])["paths"] == [str(files / "b.txt")]

        # One gone outside JIG shows as missing, a folder (no extension) as a folder.
        (files / "old").mkdir()
        add(c, p["id"], paths=["old"], keys=["agent:kept"])
        there = c.get(f"/api/projects/{p['id']}/items?kind=files").json()["items"][0]
        assert (there["mime"], there["size"]) == ("text/plain", (files / "b.txt").stat().st_size)
        assert there["modified"]
        (files / "b.txt").unlink()
        (files / "old").rmdir()
        items = c.get(f"/api/projects/{p['id']}/items?kind=files").json()["items"]
        assert [(i["kind"], i["missing"]) for i in items] == [("file", True), ("folder", True)]
        assert len(c.get(f"/api/projects/{p['id']}/items").json()["items"]) == 3


def test_the_nodes_make_a_project_and_fill_it(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "a.txt").write_text("a")
    with client(tmp_path) as c:
        made = run(
            c,
            doc(
                "w",
                {
                    "root": grp(
                        [
                            node("p", "projects.create", values={"name": "Pond"}),
                            node(
                                "b",
                                "projects.create",
                                values={"kind": "collection", "name": "Fish"},
                            ),
                            node("a", "projects.add", values={"paths": "a.txt\n"}),
                            node("i", "projects.list_items"),
                            OUT,
                        ],
                        [
                            link("p", "project", "b", "parent"),
                            link("b", "project", "a", "project"),
                            link("a", "project", "i", "project"),
                            link("i", "count", "out", "r"),
                        ],
                        outputs=[sock("r", "int", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        assert made["outputs"] == {"r": 1}
        (pond,) = c.get("/api/projects").json()["projects"]
        assert pond["name"] == "Pond" and pond["paths"] == [str(tmp_path / "files" / "a.txt")]


def one_node(c, type_: str, values: dict, output: str, kind: str) -> object:
    """Run one node and give one of its outputs."""
    made = run(
        c,
        doc(
            "w",
            {
                "root": grp(
                    [node("n", type_, values=values), OUT],
                    [link("n", output, "out", "r")],
                    outputs=[sock("r", kind, "R")],
                )
            },
        ),
    )
    assert made["status"] == "succeeded", made
    return made["outputs"]["r"]


def test_every_project_node_takes_a_collection(tmp_path):
    with client(tmp_path) as c:
        a, b = make(c, name="A"), make(c, name="B")
        fish = make(c, type="collection", name="Fish", parents=[a["key"]])
        key = fish["key"]
        assert one_node(c, "projects.get", {"project": key}, "name", "string") == "Fish"
        listed = one_node(
            c, "projects.list", {"kind": "collection", "parent": a["key"]}, "count", "int"
        )
        assert listed == 1
        one_node(c, "projects.add", {"project": key, "keys": "chat:abc\n"}, "project", "string")
        assert get(c, a["id"])["keys"] == ["chat:abc"]
        items = {"project": key}
        assert one_node(c, "projects.list_items", items, "count", "int") == 1
        changes = {"parents": f"{a['key']}\n{b['key']}"}
        one_node(c, "projects.update", {"project": key, "changes": changes}, "project", "string")
        assert get(c, fish["id"])["parents"] == [a["key"], b["key"]]
        assert get(c, b["id"])["keys"] == ["chat:abc"]
        one_node(c, "projects.remove", {"project": key, "keys": ["chat:abc"]}, "project", "string")
        assert get(c, fish["id"])["keys"] == [] and get(c, b["id"])["keys"] == ["chat:abc"]
        one_node(c, "projects.delete", {"project": key}, "project", "string")
        assert c.get(f"/api/projects/{fish['id']}").status_code == 404

        # Their Project fields suggest collections under a heading of their own.
        got = c.get("/api/suggest/projects").json()["items"]
        assert [(x["label"], x["group"], x.get("detail")) for x in got] == [
            ("A", "Projects", None),
            ("B", "Projects", None),
        ]
