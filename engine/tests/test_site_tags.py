"""A site's tags (docs/library/sites/posts.md#tags): Rename Tag and Delete Tag take a tag, matched
as `posts.tag_key` has it, through its posts, its own templates and the Menu, its tag page
following, the posts published again in the background; refused before anything changes when a
post couldn't be, and for a name with a comma. Their nodes and endpoints, and the cases the
editor's `tagKey` is held to (`src/lib/editors/sites/tag-cases.json`). The publish page's browser is
a stand-in."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import OUT, node, sock
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_spans import blog, call, layout

from jig.operations import Invalid, NotFound
from jig.sites import posts

CASES = Path(__file__).resolve().parents[2] / "src/lib/editors/sites/tag-cases.json"


def test_a_tag_is_renamed_in_its_posts_templates_and_menu(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats", "Dogs")
        two = post("Two", "2026-02-01", "cats")
        draft = call(c, ops.create_record, ops.sites.get(key).posts, {"title": "D", "tags": "Cats"})
        own = layout(ops, "web_template", "Cat Page", "Tag", "Posts")
        call(
            c,
            ops.update_site,
            key,
            {"tag_templates": [{"tag": "Cats", "template": own}], "menu": ["tag:Cats"]},
        )
        # Another tag's name is refused; one that isn't there isn't found.
        with pytest.raises(Invalid):
            call(c, ops.rename_tag, key, "Cats", "dogs")
        with pytest.raises(NotFound):
            call(c, ops.rename_tag, key, "Birds", "Fish")
        done = call(c, ops.rename_tag, key, "Cats", "Felines")
        assert sorted(done["posts"]) == sorted([one, two, draft["id"]])
        call(c, ops.spread_settled, key)
        tags = {r: call(c, ops.get_record, r)["tags"] for r in (one, two, draft["id"])}
        assert tags == {one: ["Felines", "Dogs"], two: ["Felines"], draft["id"]: "Felines"}
        s = ops.sites.get(key)
        assert [t.tag for t in s.tag_templates] == ["Felines"] and s.menu == ["tag:Felines"]
        # The published posts were published again, so the tag page follows.
        assert s.page("/tags/cats/") is None and s.page("/tags/felines/") is not None
        assert s.page("/2026/one/").tags == ["Felines", "Dogs"]
        listed = {p["id"]: p for p in call(c, ops.list_posts, key)["posts"]}
        assert listed[one]["tags"] == ["Felines", "Dogs"] and not listed[one]["changed"]
        # Renamed back, as undo does.
        call(c, ops.rename_tag, key, "Felines", "Cats")
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/tags/cats/") is not None


def test_the_rename_tag_node_and_endpoint(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("One", "2026-01-01", "Cats")
        sid = ops.sites.get(key).id
        r = c.post(f"/api/sites/{sid}/tags/rename", json={"tag": "Cats", "to": "Kittens"})
        assert r.status_code == 200, r.text
        assert r.json()["tag"] == "Kittens"
        values = {"site": key, "tag": "Kittens", "to": "Cats"}
        put = node("r", "sites.rename_tag", values=values)
        root = grp([put, OUT], [hlink("r", "tag", "out", "t")], outputs=[sock("t", "string", "T")])
        done = run(c, doc("rename", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]


def test_a_tag_is_deleted_from_its_posts_templates_and_menu_and_put_back(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats", "Dogs")
        post("Two", "2026-02-01", "cats")
        draft = call(
            c, ops.create_record, ops.sites.get(key).posts, {"title": "D", "tags": "Cats, Owls"}
        )
        own = layout(ops, "web_template", "Cat Page", "Tag", "Posts")
        menu = ["tag:Cats", "tag:Dogs"]
        call(
            c,
            ops.update_site,
            key,
            {"tag_templates": [{"tag": "Cats", "template": own}], "menu": menu},
        )
        assert ops.sites.get(key).page("/tags/cats/") is not None
        with pytest.raises(NotFound):
            call(c, ops.delete_tag, key, "Birds")
        done = call(c, ops.delete_tag, key, "cats")
        call(c, ops.spread_settled, key)
        # Each record's tags kept as they were kept, a list or text.
        tags = {r["id"]: call(c, ops.get_record, r["id"])["tags"] for r in done["posts"]}
        assert tags[one] == ["Dogs"] and tags[draft["id"]] == "Owls" and len(tags) == 3
        s = ops.sites.get(key)
        assert s.tag_templates == [] and s.menu == ["tag:Dogs"]
        assert s.page("/tags/cats/") is None and s.page("/2026/one/").tags == ["Dogs"]
        assert sorted(done["published"]) == sorted(p for p in tags if p != draft["id"])
        assert done["menu"] == menu and done["tag_templates"][0]["tag"] == "Cats"
        # Put back as undo does: the records' tags, the site's lists, the posts published again.
        for p in done["posts"]:
            call(c, ops.update_record, p["id"], {"tags": p["tags"]})
        call(
            c, ops.update_site, key, {"tag_templates": done["tag_templates"], "menu": done["menu"]}
        )
        for rid in done["published"]:
            call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert s.page("/tags/cats/") is not None and s.menu == menu
        assert call(c, ops.get_record, draft["id"])["tags"] == "Cats, Owls"


def test_the_delete_tag_node_and_endpoint(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("One", "2026-01-01", "Cats", "Dogs")
        sid = ops.sites.get(key).id
        r = c.post(f"/api/sites/{sid}/tags/delete", json={"tag": "Cats"})
        assert r.status_code == 200, r.text
        assert r.json()["tag"] == "Cats" and len(r.json()["posts"]) == 1
        put = node("d", "sites.delete_tag", values={"site": key, "tag": "Dogs"})
        root = grp([put, OUT], [hlink("d", "tag", "out", "t")], outputs=[sock("t", "string", "T")])
        done = run(c, doc("delete", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]


def test_tags_are_one_as_the_editor_has_them():
    for c in json.loads(CASES.read_text()):
        assert (posts.tag_key(c["a"]) == posts.tag_key(c["b"])) == c["same"], c


def test_emoji_and_punctuation_tags_are_kept_apart(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        a = post("A", "2026-01-01", "🐱", "News")
        b = post("B", "2026-02-01", "🐶")
        d = post("D", "2026-03-01", "Post", "!!!")
        s = ops.sites.get(key)
        assert len({p.address for p in s.pages if p.tag}) == 5
        call(c, ops.delete_tag, key, "🐱")
        call(c, ops.spread_settled, key)
        tags = {r: call(c, ops.get_record, r)["tags"] for r in (a, b, d)}
        assert tags == {a: ["News"], b: ["🐶"], d: ["Post", "!!!"]}
        done = call(c, ops.rename_tag, key, "🐶", "Dogs")
        assert done["posts"] == [b]
        call(c, ops.spread_settled, key)
        assert call(c, ops.get_record, d)["tags"] == ["Post", "!!!"]
        assert call(c, ops.get_record, b)["tags"] == ["Dogs"]


def test_a_comma_in_a_tags_name_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats")
        with pytest.raises(Invalid, match="comma"):
            call(c, ops.rename_tag, key, "Cats", "Dogs, Birds")
        with pytest.raises(Invalid, match="comma"):
            call(c, ops.update_site, key, {"tag_templates": [{"tag": "A, B", "template": ""}]})
        assert call(c, ops.get_record, one)["tags"] == ["Cats"]


def test_a_rename_or_delete_that_could_not_publish_again_is_refused_before_any_change(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats")
        two = post("Two", "2026-02-01", "cats", "Dogs")
        s = ops.sites.get(key)
        call(c, ops.delete_layout, s.template)
        for what in (
            lambda: ops.rename_tag(key, "Cats", "Felines"),
            lambda: ops.delete_tag(key, "Cats"),
        ):
            with pytest.raises(Invalid, match="template"):
                call(c, what)
            assert call(c, ops.get_record, one)["tags"] == ["Cats"]
            assert call(c, ops.get_record, two)["tags"] == ["cats", "Dogs"]


def test_a_post_that_fails_to_publish_again_is_logged_and_the_others_are_published(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats")
        two = post("Two", "2026-02-01", "Cats")
        tried: list[str] = []
        real = ops.publish_post

        async def flaky(site, rid, cause=None):
            tried.append(rid)
            if rid == one:
                raise Invalid("No browser")
            return await real(site, rid, cause)

        ops.publish_post = flaky
        errors: list[str] = []
        ops.log.error = lambda message, **_: errors.append(message)
        done = call(c, ops.rename_tag, key, "Cats", "Felines")
        assert sorted(done["published"]) == sorted([one, two])
        call(c, ops.spread_settled, key)
        assert sorted(tried) == sorted([one, two])
        assert any("No browser" in e for e in errors)
        s = ops.sites.get(key)
        assert s.page("/2026/two/").tags == ["Felines"] and s.page("/2026/one/").tags == ["Cats"]
        assert call(c, ops.get_record, one)["tags"] == ["Felines"]


def test_a_deleted_tag_leaves_a_changed_posts_page_and_undoing_it_puts_everything_back(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats", "Dogs")
        two = post("Two", "2026-02-01", "Cats")
        # Changed since it was published: its page keeps its changes to publish.
        call(c, ops.update_record, two, {"summary": "Edited"})
        done = call(c, ops.delete_tag, key, "Cats")
        call(c, ops.spread_settled, key)
        assert done["published"] == [one]
        s = ops.sites.get(key)
        assert s.page("/2026/one/").tags == ["Dogs"] and s.page("/2026/two/").tags == ["Cats"]
        assert s.page("/tags/cats/") is not None
        # Undone as the editor does: the records' tags, the posts published again.
        for p in done["posts"]:
            call(c, ops.update_record, p["id"], {"tags": p["tags"]})
        for rid in done["published"]:
            call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert s.page("/2026/one/").tags == ["Cats", "Dogs"] and s.page("/2026/two/").tags == [
            "Cats"
        ]
        assert call(c, ops.get_record, two)["tags"] == ["Cats"]


def test_a_renames_undo_gives_each_post_its_spelling_of_the_tag_back(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats")
        two = post("Two", "2026-02-01", "cats")
        done = call(c, ops.rename_tag, key, "Cats", "Felines")
        assert done["spelled"] == [{"id": two, "tags": ["cats"]}]
        assert sorted(done["published"]) == sorted([one, two])
        call(c, ops.spread_settled, key)
        # Renamed back, then each post's own spelling, published again.
        call(c, ops.rename_tag, key, "Felines", "Cats")
        for p in done["spelled"]:
            call(c, ops.update_record, p["id"], {"tags": p["tags"]})
        call(c, ops.spread_settled, key)
        assert call(c, ops.get_record, two)["tags"] == ["cats"]
        assert call(c, ops.get_record, one)["tags"] == ["Cats"]
