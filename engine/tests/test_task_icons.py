"""A task list's icon and a task's, with their colours (docs/automation/tasks.md#model)."""

from __future__ import annotations

import json

from helpers import link, node, sock
from test_automations import app_client
from test_operations import doc, one, root, run


def test_a_list_takes_an_icon_and_its_colour(tmp_path):
    with app_client(tmp_path) as c:
        lst = c.post("/api/task-lists", json={"name": "Home", "icon": "lucide:house"}).json()
        url = f"/api/task-lists/{lst['id']}"
        assert (lst["icon"], lst["icon_colour"]) == ("lucide:house", None)
        coloured = c.patch(url, json={"icon_colour": "accent", "name": ""}).json()
        assert coloured["name"] == "Home" and coloured["icon_colour"] == "accent"
        assert c.patch(url, json={"icon_colour": "red"}).status_code == 400
        stored = json.loads((tmp_path / "data" / "tasks" / f"{lst['id']}.json").read_text())
        assert (stored["icon"], stored["icon_colour"]) == ("lucide:house", "accent")
        cleared = c.patch(url, json={"icon": "", "icon_colour": None}).json()
        assert (cleared["icon"], cleared["icon_colour"]) == (None, None)
        bare = json.loads((tmp_path / "data" / "tasks" / f"{lst['id']}.json").read_text())
        assert "icon" not in bare and "icon_colour" not in bare

        made = {"name": "Bot", "icon": "lucide:bot", "icon_colour": "#00ff88"}
        bot = one(c, "tasks.create_list", made, "list", "json")["outputs"]["r"]
        assert (bot["icon"], bot["icon_colour"]) == ("lucide:bot", "#00ff88")
        # Update Task List changes only the fields picked: the name stays.
        picked = [{"id": "icon_colour", "name": "Icon Colour", "type": "string"}]
        update = node(
            "n",
            "tasks.update_list",
            values={"list": bot["id"], "icon_colour": "primary"},
            items={"fields": picked},
        )
        d = doc(
            "ops", "Ops", root([update], [link("n", "list_out", "out", "r")], [sock("r", "json")])
        )
        got = run(c, d)["outputs"]["r"]
        assert (got["name"], got["icon"], got["icon_colour"]) == ("Bot", "lucide:bot", "primary")


def test_a_task_takes_an_icon_and_its_colour(tmp_path):
    with app_client(tmp_path) as c:
        t = c.post("/api/tasks", json={"title": "Pack", "icon": "lucide:plane"}).json()
        assert (t["icon"], t["icon_colour"]) == ("lucide:plane", None)
        url = f"/api/tasks/{t['id']}"
        coloured = c.patch(url, json={"icon_colour": "accent"}).json()
        assert coloured["icon_colour"] == "accent"
        assert coloured["history"][0]["text"] == "Changed the icon"
        assert c.patch(url, json={"icon_colour": "red"}).status_code == 400
        both = c.patch(url, json={"icon": "lucide:star", "icon_colour": "#00ff88"}).json()
        assert both["history"][0]["text"] == "Changed the icon"
        cleared = c.patch(url, json={"icon": "", "icon_colour": None}).json()
        assert (cleared["icon"], cleared["icon_colour"]) == (None, None)

        made = {"title": "Fix", "icon": "lucide:bug", "icon_colour": "primary"}
        bug = one(c, "tasks.create", made, "task", "json")["outputs"]["r"]
        assert (bug["icon"], bug["icon_colour"]) == ("lucide:bug", "primary")
        # Update Task changes only the fields picked: an empty icon is none.
        picked = [{"id": "icon", "name": "Icon", "type": "string"}]
        update = node(
            "n", "tasks.update", values={"id": bug["id"], "icon": ""}, items={"fields": picked}
        )
        d = doc("ops", "Ops", root([update], [link("n", "task", "out", "r")], [sock("r", "json")]))
        got = run(c, d)["outputs"]["r"]
        assert (got["title"], got["icon"], got["icon_colour"]) == ("Fix", None, "primary")
