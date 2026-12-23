"""Names have one rule, in names.py: no control or bidi characters, at most NAME_LIMIT
characters, and a workflow never nameless (docs/PHILOSOPHY.md#modularity, QA-70)."""

from __future__ import annotations

import asyncio
import json

import test_agents
from helpers import make_ops, node
from test_import_export import client, doc
from test_saved_workspaces import TILED

from jig.document import Workflow
from jig.names import NAME_LIMIT, clean_name, unique_name
from jig.tasks import Task, TaskList

RLO = "‮"


def test_clean_name_strips_control_and_bidi_and_cuts():
    assert clean_name(f"  a{RLO}b\x00c\nd​e  ") == "abcde"
    assert clean_name("👨‍👩 family") == "👨‍👩 family"  # joiners stay
    assert clean_name("x" * 100_000) == "x" * NAME_LIMIT
    assert clean_name("\x00", "Untitled") == "Untitled"


def test_a_saved_workflow_has_a_clean_name(tmp_path):
    c = client(tmp_path)
    d = doc("w", f"Bad{RLO}\x00name")
    assert c.put("/api/workflows/w", json=d).status_code == 200
    assert c.get("/api/workflows/w").json()["name"] == "Badname"
    d = doc("w", "y" * 100_000)
    assert c.put("/api/workflows/w", json=d).status_code == 200
    got = c.get("/api/workflows/w").json()
    assert len(got["name"]) == NAME_LIMIT
    assert all(len(g["name"]) <= NAME_LIMIT for g in got["groups"].values())


def test_an_empty_workflow_name_becomes_untitled(tmp_path):
    c = client(tmp_path)
    d = doc("w", "")
    d["name"] = "\x00 "
    assert c.put("/api/workflows/w", json=d).status_code == 200
    assert c.get("/api/workflows/w").json()["name"] == "Untitled"


def test_renaming_a_workflow_uses_the_rule(tmp_path):
    c = client(tmp_path)
    assert c.put("/api/workflows/w", json=doc("w", "Name")).status_code == 200
    res = c.patch("/api/workflows/w/groups/root", json={"name": f"New{RLO}" + "z" * 400})
    assert res.status_code == 200, res.text
    got = c.get("/api/workflows/w").json()
    assert got["name"].startswith("New") and RLO not in got["name"]
    assert len(got["name"]) == NAME_LIMIT


# What a person or agent might type: hidden characters that hide what's written, and too long.
ODD = "  A\u202eb\x00c\td\u2066e\u200bf\u2060g\ufeff\x85"
BAD = ODD + "x" * 300
CLEAN = "Abcdefg" + "x" * (NAME_LIMIT - 7)
FLAG = "🏴\U000e0067\U000e0062\U000e0073\U000e0063\U000e0074\U000e007f"  # Scotland's
RTL = "שלום‏ 2"  # Hebrew with an RLM


def test_clean_name_keeps_what_scripts_and_emoji_need():
    assert clean_name(ODD) == "Abcdefg"
    for kept in (
        FLAG,
        RTL,
        "ا‎؜ b",  # LRM, ALM
        "é",  # a combining mark
        "❤️",  # a variation selector
        "co­op",  # a soft hyphen
        "؀ 1",  # an Arabic number sign
        "क्‍ष",  # ZWJ in Devanagari
        "a‌b",  # ZWNJ
    ):
        assert clean_name(kept) == kept, repr(kept)


def test_a_name_is_cut_between_graphemes():
    room = "a" * (NAME_LIMIT - 3)
    assert clean_name(room + FLAG) == room  # the flag whole or not at all
    assert clean_name(room + "ab" + "é") == room + "ab"  # not between e and its accent
    family = "👨‍👩‍👧"
    assert clean_name("a" * (NAME_LIMIT - 2) + family) == "a" * (NAME_LIMIT - 2)
    flags = "🇨🇦" * 200  # regional indicators, in pairs
    cut = clean_name("a" + flags)
    assert len(cut) <= NAME_LIMIT and (len(cut) - 1) % 2 == 0
    assert not clean_name("a" * (NAME_LIMIT - 1) + "‍" + "b").endswith("‍")


def test_a_numbered_name_stays_within_the_limit():
    long = "n" * NAME_LIMIT
    got = unique_name(long, {long})
    assert len(got) == NAME_LIMIT and got.endswith(".001")
    taken = {long, got}
    assert unique_name(long, taken).endswith(".002")


def test_each_kind_cleans_its_name_as_its_made_and_renamed(tmp_path):
    ops = make_ops(tmp_path)
    ops.save_workflow(Workflow.model_validate(test_agents.behaviour()))
    made = {
        "agent": ops.create_agent({"name": BAD, "behaviour": "lib:agentwf:root"}),
        "automation": ops.create_automation({"name": BAD}),
        "dashboard": ops.create_dashboard({"name": BAD}),
        "layout": ops.create_layout({"name": BAD}),
        "theme": ops.create_theme({"name": BAD}),
        "prompt": ops.create_prompt(BAD),
        "workspace": ops.save_workspace({**TILED, "name": BAD}),
        "project": ops.create_project({"name": BAD}),
        "task list": ops.create_task_list({"name": BAD}),
    }
    for kind, got in made.items():
        assert got["name"] == CLEAN, kind
    assert ops.create_task({"title": BAD})["title"] == CLEAN
    site = asyncio.run(ops.create_site({"name": ODD}))
    assert site["name"] == "Abcdefg"
    cat = ops.add_catalogue(f"Top{ODD.lstrip()}/{ODD}")
    assert cat["path"] == "TopAbcdefg/Abcdefg"

    renamed = {
        "agent": ops.update_agent(made["agent"]["key"], {"name": "R" + BAD.lstrip()}),
        "dashboard": ops.update_dashboard(made["dashboard"]["key"], {"name": "R" + BAD.lstrip()}),
        "layout": ops.update_layout(made["layout"]["key"], {"name": "R" + BAD.lstrip()}),
        "theme": ops.update_theme(made["theme"]["key"], {"name": "R" + BAD.lstrip()}),
        "prompt": ops.update_prompt(made["prompt"]["key"], {"name": "R" + BAD.lstrip()}),
        "workspace": ops.update_workspace(made["workspace"]["key"], {"name": "R" + BAD.lstrip()}),
        "project": ops.update_project(made["project"]["key"], {"name": "R" + BAD.lstrip()}),
        "task list": ops.update_task_list(made["task list"]["id"], {"name": "R" + BAD.lstrip()}),
    }
    for kind, got in renamed.items():
        assert got["name"] == ("R" + CLEAN)[:NAME_LIMIT], kind
    auto = ops.update_automation(made["automation"]["id"], {"name": "R" + BAD.lstrip()})
    assert auto["name"] == ("R" + CLEAN)[:NAME_LIMIT]
    site = asyncio.run(ops.update_site(site["key"], {"name": "R" + ODD.lstrip()}))
    assert site["name"] == "RAbcdefg"
    cat = ops.rename_catalogue(cat["id"], "R" + ODD.lstrip())
    assert cat["path"] == "TopAbcdefg/RAbcdefg"


def test_chat_folders_clean_their_names(tmp_path):
    with test_agents.client(tmp_path) as c:
        folder = c.post("/api/chat-folders", json={"name": BAD}).json()
        assert folder["name"] == CLEAN
        res = c.patch(f"/api/chat-folders/{folder['id']}", json={"name": "R" + ODD.lstrip()})
        assert res.json()["name"] == "RAbcdefg"


def test_a_saved_name_is_read_and_saved_again_as_it_is(tmp_path):
    c = client(tmp_path)
    d = doc("w", BAD, [node("n", "input.string", ui={"label": BAD})])
    folder = tmp_path / "data" / "workflows"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "w.json").write_text(json.dumps(d))
    got = c.get("/api/workflows/w").json()
    assert got["name"] == BAD
    assert got["groups"]["root"]["nodes"][0]["ui"]["label"] == BAD
    # Saving it again with other changes leaves the names it read.
    got["groups"]["root"]["nodes"][0]["position"] = [50, 50]
    assert c.put("/api/workflows/w", json=got).status_code == 200
    again = c.get("/api/workflows/w").json()
    assert again["name"] == BAD
    assert again["groups"]["root"]["nodes"][0]["ui"]["label"] == BAD


def test_a_save_cleans_labels_but_never_an_items_key(tmp_path):
    c = client(tmp_path)
    obj = node("o", "data.make_object")
    obj["items"] = {"fields": [{"id": "f1", "name": "id ", "type": "string"}]}
    frame = node("f", "core.frame", ui={"label": ODD + "frame"})
    labelled = node("s", "input.string", ui={"label": f"{FLAG} {RTL}\u202e!"})
    d = doc("w", "Labels", [obj, frame, labelled])
    assert c.put("/api/workflows/w", json=d).status_code == 200
    nodes = {n["id"]: n for n in c.get("/api/workflows/w").json()["groups"]["root"]["nodes"]}
    assert nodes["f"]["ui"]["label"] == "Abcdefgframe"
    assert nodes["s"]["ui"]["label"] == f"{FLAG} {RTL}!"
    assert nodes["o"]["items"]["fields"][0]["name"] == "id "


def test_synced_and_loaded_tasks_keep_their_titles():
    long = "T​" + "t" * 400
    task = Task.model_validate({"id": "t1", "title": long})
    assert task.title == long
    lst = TaskList.model_validate({"id": "l1", "name": long})
    assert lst.name == long
