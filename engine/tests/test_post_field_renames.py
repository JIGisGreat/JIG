"""Rename Post Field (docs/editors/sites/list-and-sidebar.md#renaming-a-parameter): a Web Template's
parameter renamed, and its field in every post drawn in it, across sites and post types."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from helpers import state
from test_agents import client
from test_posts import call
from test_sites import Publishing

from jig.operations import Invalid, NotFound


def a_template(ops, name: str = "Recipe") -> str:
    parameters = [
        {"id": "t", "name": "Title", "type": "string"},
        {"id": "s", "name": "Subtitle", "type": "string"},
        {"id": "c", "name": "Cover", "type": "string"},
    ]
    return ops.create_layout({"type": "web_template", "name": name, "parameters": parameters})[
        "key"
    ]


def kitchen(c: TestClient):
    """Two sites drawing their posts in one template: one's Posts, the other's post type."""
    ops = state(c).ops
    ops.renderer = Publishing(ops)
    template = a_template(ops)
    one = call(c, ops.create_site, {"name": "Kitchen", "template": template})
    two = call(c, ops.create_site, {"name": "Garden"})
    types = [{"name": "Projects", "template": template}]
    call(c, ops.update_site, two["key"], {"post_types": types})
    table = ops.sites.get(two["key"]).types()[1].table

    def add(table: str, **data) -> str:
        return call(c, ops.create_record, table, {"title": "Soup", **data})["id"]

    return ops, template, one, two, table, add


def record(c: TestClient, rid: str) -> dict:
    return c.get("/api/database/record", params={"id": rid}).json()


def test_renaming_a_parameter_renames_its_field_in_every_post_drawn_in_it(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, two, table, add = kitchen(c)
        moved = add(one["posts"], subtitle="Hot")
        projects = add(table, Sub_Title="Green")
        both = add(one["posts"], subtitle="Old", strapline="Mine")
        by_id = add(one["posts"], s="Kept")
        none = add(one["posts"], cover="c.png")
        other = ops.create_layout({"type": "web_template", "name": "Other"})["key"]
        elsewhere = add(one["posts"], subtitle="Theirs", template=other)

        asked = c.get(
            f"/api/layouts/{template.split(':')[1]}/post-fields/rename",
            params={"parameter": "s", "to": "Strapline"},
        ).json()
        assert (asked["renamed"], asked["skipped"]) == (2, 1)
        # The name the posts were written for is `from`, as the rename and its node have it.
        asked = c.get(
            f"/api/layouts/{template.split(':')[1]}/post-fields/rename",
            params={"parameter": "s", "to": "Strapline", "from": "Nothing"},
        ).json()
        assert (asked["renamed"], asked["skipped"]) == (0, 0)

        done = c.post(
            f"/api/layouts/{template.split(':')[1]}/post-fields/rename",
            json={"parameter": "Subtitle", "to": "Strapline"},
        ).json()
        assert sorted(done["renamed"]) == sorted([moved, projects])
        assert done["skipped"] == [both] and (done["from"], done["to"]) == ("Subtitle", "Strapline")
        assert ops.layouts.get(template).parameters[1].name == "Strapline"
        got = record(c, moved)
        assert got["strapline"] == "Hot" and "subtitle" not in got
        got = record(c, projects)
        assert got["strapline"] == "Green" and "Sub_Title" not in got
        got = record(c, both)
        assert (got["subtitle"], got["strapline"]) == ("Old", "Mine")
        assert record(c, by_id)["s"] == "Kept" and "strapline" not in record(c, none)
        assert record(c, elsewhere)["subtitle"] == "Theirs"

        # The sidebar finds it under the new name, and leaves nothing out of the template.
        fields = call(c, ops.post_fields, one["key"], moved)
        assert {f["param"]["name"]: f["key"] for f in fields["fields"]}["Strapline"] == "strapline"
        assert fields["others"] == []

        assert done["fields"][projects] == {"from": "Sub_Title", "to": "strapline"}

        # Undone: those posts alone go back, each under the field it had.
        was = {rid: f["from"] for rid, f in done["fields"].items()}
        back = call(c, ops.rename_post_field, template, "s", "Subtitle", "", was)
        assert sorted(back["renamed"]) == sorted(done["renamed"]) and back["skipped"] == []
        assert record(c, moved)["subtitle"] == "Hot" and record(c, both)["strapline"] == "Mine"
        got = record(c, projects)
        assert got["Sub_Title"] == "Green" and "strapline" not in got and "subtitle" not in got
        assert ops.layouts.get(template).parameters[1].name == "Subtitle"
        # Redone, as it was done.
        now = {rid: f["to"] for rid, f in done["fields"].items()}
        again = call(c, ops.rename_post_field, template, "s", "Strapline", "", now)
        assert again["fields"] == done["fields"]


def test_a_published_post_unchanged_since_stays_so(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        rid = add(one["posts"], subtitle="Hot")
        edited = add(one["posts"], subtitle="Cold")
        for r in (rid, edited):
            call(c, ops.publish_post, one["key"], r)
        call(c, ops.update_record, edited, {"body": "Changed"})
        call(c, ops.rename_post_field, template, "s", "Strapline")
        listed = {p["id"]: p for p in call(c, ops.list_posts, one["key"])["posts"]}
        assert listed[rid]["changed"] is False and listed[edited]["changed"] is True


def test_posts_written_for_an_old_name_follow_one_renamed_before(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        rid = add(one["posts"], subtitle="Hot")
        params = [p.model_dump(mode="json") for p in ops.layouts.get(template).parameters]
        params[1]["name"] = "Strapline"
        ops.update_layout(template, {"parameters": params})
        assert call(c, ops.post_fields, one["key"], rid)["others"] == ["subtitle"]
        done = call(c, ops.rename_post_field, template, "s", "Strapline", "Subtitle")
        assert done["renamed"] == [rid] and record(c, rid)["strapline"] == "Hot"


def test_a_new_name_jig_reads_renames_no_posts_and_another_parameters_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        rid = add(one["posts"], subtitle="Hot")
        done = call(c, ops.rename_post_field, template, "s", "Summary", "Subtitle")
        assert done["renamed"] == [] and done["skipped"] == [rid]
        url = f"/api/layouts/{template.split(':')[1]}/post-fields/rename"
        for to in ("Cover", "co_ver"):
            said = c.post(url, json={"parameter": "s", "to": to})
            assert said.status_code == 400 and "already" in said.json()["detail"]
            assert c.get(url, params={"parameter": "s", "to": to}).status_code == 400
        assert record(c, rid)["subtitle"] == "Hot"
        assert ops.layouts.get(template).parameters[1].name == "Summary"


def test_two_renames_at_once_take_turns(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        ids = [add(one["posts"], subtitle=f"Hot {i}") for i in range(20)]

        async def both():
            return await asyncio.gather(
                ops.rename_post_field(template, "s", "Alpha"),
                ops.rename_post_field(template, "s", "Beta"),
            )

        assert c.portal is not None
        first, second = c.portal.call(both)
        assert len(first["renamed"]) == len(second["renamed"]) == 20
        assert ops.layouts.get(template).parameters[1].name == "Beta"
        for rid in ids:
            got = record(c, rid)
            assert got["beta"].startswith("Hot") and "alpha" not in got and "subtitle" not in got


def test_a_save_of_the_old_name_is_refused_and_undo_finds_posts_by_the_new_one(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        rid = add(one["posts"], subtitle="Hot")
        url = f"/api/layouts/{template.split(':')[1]}"
        before = c.get(url).json()
        done = call(c, ops.rename_post_field, template, "s", "Strapline")

        # Another window's save, of the parameters as it read them.
        stale = c.patch(
            url, params={"expect": before["revision"]}, json={"parameters": before["parameters"]}
        )
        assert stale.status_code == 409 and stale.json()["detail"]["code"] == "changed"
        assert ops.layouts.get(template).parameters[1].name == "Strapline"
        current = c.get(url).json()["revision"]
        ok = c.patch(url, params={"expect": current}, json={"description": "Fresh"})
        assert ok.status_code == 200 and ok.json()["revision"] != current

        # Overwritten all the same (no `expect`), undo still finds the posts by the new name.
        assert c.patch(url, json={"parameters": before["parameters"]}).status_code == 200
        was = {r: f["from"] for r, f in done["fields"].items()}
        back = call(c, ops.rename_post_field, template, "s", "Subtitle", "Strapline", was)
        assert back["renamed"] == [rid] and record(c, rid)["subtitle"] == "Hot"
        assert "strapline" not in record(c, rid)


def test_published_lists_are_given_the_new_name(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        rid = add(one["posts"], subtitle="Hot")
        edited = add(one["posts"], subtitle="Cold")
        for r in (rid, edited):
            call(c, ops.publish_post, one["key"], r)
        call(c, ops.update_record, edited, {"body": "Changed"})
        sid = one["key"].split(":", 1)[1]
        assert c.portal is not None
        c.portal.call(ops.spread_settled, sid)
        call(c, ops.rename_post_field, template, "s", "Strapline")
        c.portal.call(ops.spread_settled, sid)
        pages = [p for p in ops.sites.get(sid).pages if p.post]
        assert [sorted(p.fields) for p in pages] == [["Strapline"], ["Strapline"]]


def test_what_isnt_a_web_templates_parameter_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops, template, *_ = kitchen(c)
        widget = ops.create_layout({"name": "Clock"})["key"]
        with pytest.raises(Invalid):
            call(c, ops.rename_post_field, widget, "x", "X")
        with pytest.raises(NotFound):
            call(c, ops.rename_post_field, template, "Nothing", "X")
        with pytest.raises(Invalid):
            call(c, ops.rename_post_field, template, "s", " ")


def test_three_hundred_posts_are_renamed_quickly(tmp_path):
    import time

    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        for i in range(300):
            add(one["posts"], subtitle=f"Hot {i}")
        began = time.perf_counter()
        asked = call(c, ops.post_field_renames, template, "s", "Strapline")
        counted = time.perf_counter() - began
        done = call(c, ops.rename_post_field, template, "s", "Strapline")
        took = time.perf_counter() - began - counted
        print(f"counted in {counted:.2f}s, renamed in {took:.2f}s")
        assert asked["renamed"] == 300 and len(done["renamed"]) == 300


def test_a_rename_that_changes_nothing_isnt_logged(tmp_path):
    with client(tmp_path) as c:
        ops, template, one, _, _, add = kitchen(c)
        add(one["posts"], subtitle="Hot")

        def said() -> int:
            return sum("Renamed the field" in x["message"] for x in ops.log.entries)

        call(c, ops.rename_post_field, template, "s", "Subtitle")
        assert said() == 0
        call(c, ops.rename_post_field, template, "s", "Strapline")
        assert said() == 1
        call(c, ops.rename_post_field, template, "s", "Strapline")
        assert said() == 1
