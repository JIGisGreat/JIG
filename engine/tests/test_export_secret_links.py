"""Secrets fed by a link (docs/library/sharing/exporting.md#secrets): a constant typed on a String
node, a workflow's or group's input default, or a value typed on a group instance, linked to a
secret input past reroutes and through groups, is left out of an export as a value typed on the
input itself is, and listed; what a Format String makes goes as it is."""

from __future__ import annotations

import json
import zipfile

from helpers import OUT, link, node, sock, state
from test_export_secrets import written
from test_import_export import client, doc
from test_import_list import ok

LEFT = ("ghp_STRING", "ghp_DEFAULT", "ghp_GROUP", "ghp_INSTANCE", "ghp_INNER")


def inner(name: str, nodes: list, links: list, inputs=(), outputs=()) -> dict:
    face = {"inputs": list(inputs), "outputs": list(outputs)}
    return {"name": name, "interface": face, "nodes": nodes, "links": links}


def workflow() -> dict:
    # A String through two reroutes, and the workflow's own input's default.
    nodes = [
        node("s", "input.string", values={"string": "ghp_STRING"}, ui={"label": "Key"}),
        node("r1", "core.reroute"),
        node("r2", "core.reroute"),
        node("a", "git.push", values={"folder": "a"}),
        node("in", "core.group_input"),
        node("b", "git.pull", values={"folder": "b"}),
        # A group whose input feeds a token, its default and the instance's value typed.
        node("gi", "core.group", group="g", values={"key": "ghp_INSTANCE"}, ui={"label": "Use"}),
        # A group whose output is a String inside it.
        node("hi", "core.group", group="h"),
        node("c", "git.clone", values={"url": "u"}),
        # Made by a node, not typed as a key: it goes.
        node("f", "text.format", values={"format": "kept_FORMAT"}),
        node("d", "git.pull", values={"folder": "d"}),
    ]
    links = [
        link("s", "string", "r1", "input"),
        link("r1", "output", "r2", "input"),
        link("r2", "output", "a", "token"),
        link("in", "token", "b", "token"),
        link("hi", "out", "c", "token"),
        link("f", "string", "d", "token"),
    ]
    root = doc("main", "Deploy", nodes, links)
    root["groups"]["root"]["interface"]["inputs"] = [
        sock("token", "string", "Token", "ghp_DEFAULT")
    ]
    g_in, g_push = node("in", "core.group_input"), node("p", "git.push", values={"folder": "g"})
    root["groups"]["g"] = inner(
        "Pusher",
        [g_in, g_push, OUT],
        [link("in", "key", "p", "token")],
        inputs=[sock("key", "string", "Key", "ghp_GROUP")],
    )
    h_s = node("s", "input.string", values={"string": "ghp_INNER"})
    root["groups"]["h"] = inner(
        "Keeper", [h_s, OUT], [link("s", "string", "out", "out")], outputs=[sock("out", "string")]
    )
    return root


def test_constants_and_defaults_linked_to_a_secret_input_are_left_out(tmp_path):
    c = client(tmp_path)
    ok(c.put("/api/workflows/main", json=workflow()))
    done = ok(c.post("/api/export", json={"workflows": ["main"], "path": "out.jig"}))
    assert sorted(done["left_out"]) == [
        "“Deploy”: Git Clone › Token (from String)",
        "“Deploy”: Git Pull › Token (from the input Token)",
        "“Deploy”: Git Push › Token (from Key)",
        "“Deploy”: Git Push › Token (from Use)",
        "“Deploy”: Git Push › Token (from the input Key)",
    ]
    text = written(done["path"])
    assert not [s for s in LEFT if s in text]
    assert "kept_FORMAT" in text
    # The links stay, and the saved workflow is as it was.
    with zipfile.ZipFile(done["path"]) as z:
        sent = json.loads(z.read("workflows/main.json"))
    assert len(sent["groups"]["root"]["links"]) == len(workflow()["groups"]["root"]["links"])
    saved = state(c).ops.library.load("main")
    assert saved.groups["root"].interface.inputs[0].default == "ghp_DEFAULT"
    assert next(n for n in saved.groups["root"].nodes if n.id == "s").values["string"]


def test_a_string_linked_elsewhere_and_a_backup_keep_theirs(tmp_path):
    c = client(tmp_path)
    nodes = [
        node("s", "input.string", values={"string": "just text"}),
        node("w", "file.save_text", values={"path": "x.txt"}),
    ]
    ok(
        c.put(
            "/api/workflows/plain",
            json=doc("plain", "Plain", nodes, [link("s", "string", "w", "text")]),
        )
    )
    done = ok(c.post("/api/export", json={"workflows": ["plain"], "path": "p.jig"}))
    assert "left_out" not in done and "just text" in written(done["path"])
    ok(c.put("/api/workflows/main", json=workflow()))
    backup = ok(c.post("/api/backup", json={"path": "b.jig"}))
    assert all(s in written(backup["path"]) for s in LEFT)


def linked(wid: str, name: str) -> dict:
    """An instance's link entry, to `wid`'s root."""
    return {"name": name, "link": {"workflow": wid, "group": "root"}}


def test_the_walk_follows_link_keys_into_the_packages_other_workflows(tmp_path):
    c = client(tmp_path)
    # Keeper: a String to its output. Pusher: its input, with a default, to a token.
    keeper = doc("keeper", "Keeper", [node("s", "input.string", values={"string": "ghp_KEPT"})])
    keeper["groups"]["root"]["links"] = [link("s", "string", "out", "out")]
    keeper["groups"]["root"]["interface"]["outputs"] = [sock("out", "string")]
    pusher = doc(
        "pusher",
        "Pusher",
        [node("in", "core.group_input"), node("p", "git.push", values={"folder": "p"})],
        [link("in", "key", "p", "token")],
    )
    pusher["groups"]["root"]["interface"]["inputs"] = [sock("key", "string", "Key", "ghp_DEF")]
    nodes = [
        node("k", "core.group", group="lib:keeper:root"),
        node("a", "git.push", values={"folder": "a"}),
        node("u", "core.group", group="lib:pusher:root", values={"key": "ghp_TYPED"}),
    ]
    main = doc("main", "Deploy", nodes, [link("k", "out", "a", "token")])
    main["groups"] |= {"lib:keeper:root": linked("keeper", "Keeper")}
    main["groups"] |= {"lib:pusher:root": linked("pusher", "Pusher")}
    for wf in (keeper, pusher, main):
        ok(c.put(f"/api/workflows/{wf['id']}", json=wf))
    done = ok(c.post("/api/export", json={"workflows": ["main"], "path": "out.jig"}))
    assert sorted(done["left_out"]) == [
        "“Deploy”: Git Push › Token (from String in “Keeper”)",
        "“Pusher”: Git Push › Token (from Pusher in “Deploy”)",
        "“Pusher”: Git Push › Token (from the input Key)",
    ]
    text = written(done["path"])
    assert not [s for s in ("ghp_KEPT", "ghp_DEF", "ghp_TYPED") if s in text]


def test_a_constant_whose_input_is_linked_is_walked_past(tmp_path):
    c = client(tmp_path)
    nodes = [
        node("s1", "input.string", values={"string": "ghp_FIRST"}),
        node("s2", "input.string", values={"string": "stale"}),
        node("a", "git.push", values={"folder": "a"}),
    ]
    links = [link("s1", "string", "s2", "string"), link("s2", "string", "a", "token")]
    ok(c.put("/api/workflows/main", json=doc("main", "Deploy", nodes, links)))
    done = ok(c.post("/api/export", json={"workflows": ["main"], "path": "out.jig"}))
    assert sorted(done["left_out"]) == ["“Deploy”: Git Push › Token (from String)"] * 2
    assert "ghp_FIRST" not in written(done["path"])


def test_a_widget_data_sources_typed_value_for_a_secret_is_left_out(tmp_path):
    c = client(tmp_path)
    pusher = doc(
        "pusher",
        "Pusher",
        [node("in", "core.group_input"), node("p", "git.push", values={"folder": "p"})],
        [link("in", "key", "p", "token")],
    )
    face = pusher["groups"]["root"]["interface"]
    face["inputs"] = [sock("key", "string", "Key"), sock("note", "string", "Note")]
    ok(c.put("/api/workflows/pusher", json=pusher))
    typed = {"kind": "static", "value": "ghp_WIDGET"}
    inputs = {"key": typed, "note": {"kind": "static", "value": "kept_NOTE"}}
    source = {"name": "Push", "workflow": "lib:pusher:root", "inputs": inputs}
    widget = ok(c.post("/api/layouts", json={"name": "Status"}))
    ok(c.patch(f"/api/layouts/{widget['id']}", json={"sources": [source]}))
    item = f"layout:{widget['id']}"
    done = ok(c.post("/api/export", json={"items": [item], "path": "w.jig"}))
    assert done["left_out"] == [
        "“Pusher”: Git Push › Token (from the data source Push in “Status”)"
    ]
    text = written(done["path"])
    assert "ghp_WIDGET" not in text and "kept_NOTE" in text
    # The saved widget is as it was.
    saved = ok(c.get(f"/api/layouts/{widget['id']}"))
    assert saved["sources"][0]["inputs"]["key"]["value"] == "ghp_WIDGET"
