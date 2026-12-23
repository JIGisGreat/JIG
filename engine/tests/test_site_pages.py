"""A site's pages as the Sites editor keeps them (docs/library/sites/publishing.md#visibility):
unlisted pages left out of what lists them, what's behind its layout, theme or template, and Publish
Again; the publish page's browser a stand-in."""

from __future__ import annotations

import json

import pytest
from helpers import state
from test_agents import client
from test_sites import Publishing
from test_spans import blog, call, layout, page

from jig.operations import Invalid
from jig.sites import files


def latest(ops, key: str) -> list[str]:
    return [i["title"] for i in page(ops, key, "/").values["latest"]]


def test_an_unlisted_page_stays_but_nothing_lists_it(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        call(c, ops.publish_page, key, layout(ops, "page", "Home", "Latest"), "/")
        post("One", "2026-01-01", "Cats")
        two = post("Two", "2026-02-01", "Cats")
        assert latest(ops, key) == ["Two", "One"]

        call(c, ops.set_visibility, key, "/2026/two/", "unlisted")
        call(c, ops.spread_settled, key)
        assert page(ops, key, "/2026/two/").unlisted
        assert files.NOINDEX in (folder / "2026" / "two" / "index.html").read_text()
        assert latest(ops, key) == ["One"]
        assert [i["title"] for i in page(ops, key, "/tags/cats/").values["posts"]] == ["One"]
        index = json.loads((folder / "search.json").read_text())
        assert [p["address"] for p in index["posts"]] == ["/2026/one/"]
        # Its record follows, and isn't marked changed for it; it still has its related posts.
        info = {p["id"]: p for p in call(c, ops.list_posts, key)["posts"]}[two]
        assert (info["unlisted"], info["changed"]) == (True, False)
        assert [i["title"] for i in page(ops, key, "/2026/two/").values["related"]] == ["One"]

        call(c, ops.set_visibility, key, "/2026/two/", "public")
        call(c, ops.spread_settled, key)
        assert files.NOINDEX not in (folder / "2026" / "two" / "index.html").read_text()
        assert latest(ops, key) == ["Two", "One"]
        with pytest.raises(Invalid):
            call(c, ops.set_visibility, key, "/2026/two/", "private")


def test_a_page_changed_while_its_drawn_again_stays_as_changed(tmp_path):
    """A redraw that began before a change finds the page as it is now (F34 review)."""
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        call(c, ops.publish_page, key, layout(ops, "page", "Home", "Latest"), "/home/")
        before = ops.sites.get(key)
        home = before.page("/home/")
        call(c, ops.set_visibility, key, "/home/", "unlisted")
        call(c, ops.spread_settled, key)
        # Made unlisted meanwhile: drawn, and still unlisted.
        assert call(c, ops._drawn_again, before, home, {})
        assert page(ops, key, "/home/").unlisted
        assert files.NOINDEX in (folder / "home" / "index.html").read_text()
        # Moved meanwhile: left where it went, nothing drawn where it was.
        call(c, ops.move_page, key, "/home/", "/start/")
        call(c, ops.spread_settled, key)
        assert not call(c, ops._drawn_again, before, home, {})
        site = ops.sites.get(key)
        assert site.page("/home/") is None and site.redirects["/home/"] == "/start/"
        # Published again meanwhile: what was published since stays.
        moved = site.page("/start/")
        call(c, ops.publish_page, key, layout(ops, "page", "Other"), "/start/")
        assert not call(c, ops._drawn_again, site, moved, {})
        assert page(ops, key, "/start/").title == "Other"


def test_a_draft_unlisted_by_its_record_is_published_unlisted(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        call(c, ops.publish_page, key, layout(ops, "page", "Home", "Latest"), "/")
        post("One", "2026-01-01")
        site = ops.sites.get(key)
        made = {"title": "Quiet", "date": "2026-03-01", "unlisted": True}
        rid = call(c, ops.create_record, site.posts, made)["id"]
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        assert page(ops, key, "/2026/quiet/").unlisted
        assert latest(ops, key) == ["One"]
        # A Page isn't published over a post's page, as a post isn't over a Page.
        other = layout(ops, "page", "Other", "Latest")
        with pytest.raises(Invalid, match="a Page isn't published over it"):
            call(c, ops.publish_page, key, other, "/2026/ONE/")


def test_what_changed_since_marks_a_page_behind_and_publish_again_draws_it(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        home = layout(ops, "page", "Home", "Latest")
        call(c, ops.publish_page, key, home, "/")
        rid = post("One", "2026-01-01")

        def behind() -> dict[str, bool]:
            return {p["address"]: p["behind"] for p in ops.get_site(key)["pages"]}

        def post_behind() -> bool:
            return call(c, ops.list_posts, key)["posts"][0]["behind"]

        assert not any(behind().values()) and not post_behind()
        ops.update_layout(home, {"description": "Changed"})
        assert behind()["/"] and not behind()["/2026/one/"]
        # The site's theme is what a page without its own is drawn in: every page is behind.
        theme = ops.create_theme({"name": "Warm"})["key"]
        call(c, ops.update_site, key, {"theme": theme})
        assert all(behind().values())

        drawn = len(ops.renderer.jobs)
        done = call(c, ops.publish_again, key, ["/"])
        assert done["addresses"] == ["/"]
        call(c, ops.spread_settled, key)
        assert len(ops.renderer.jobs) == drawn + 1
        assert not behind()["/"] and behind()["/2026/one/"]

        # A post whose template is another now is drawn in it, from its record.
        other = layout(ops, "web_template", "Other", "Title")
        call(c, ops.update_site, key, {"template": other})
        assert post_behind()
        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        assert page(ops, key, "/2026/one/").layout == other
        assert not post_behind() and not any(behind().values())
        assert state(c).ops.sites.get(key).post_page(rid) is not None


def test_the_sites_skill_lends_what_runs_a_blog_and_a_post_is_written_and_published(
    tmp_path, monkeypatch
):
    """The shipped Sites skill (docs/ai/skills/features.md#the-sites-skill): loading it lends the
    nodes that run a site and write its posts' records; a post written and published from a chat;
    and JIG's Assistant has it."""
    import re
    from pathlib import Path

    from test_agents import Model, call, make_agent, replied, say, send, wait_run

    from jig import sharing

    defaults = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", defaults)
    text = (defaults / "skills" / "sites" / "SKILL.md").read_text()
    lent = re.findall(r'^  - "node:([\w.]+)"$', text, re.M)
    model = Model(
        monkeypatch,
        call("load_skill", name="Sites"),
        call("create_record", table="posts", key="first", data={"title": "First", "body": "Hi"}),
        call("publish_post", site="site:blog", post="posts:first"),
        say("Published."),
    )
    with client(tmp_path) as c:
        skill = c.get("/api/skills/sites").json()
        assert [t["ref"] for t in skill["tools"]] == lent
        assert "sites.visibility" in lent and "sites.again" in lent
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:sites" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        ops = state(c).ops
        ops.renderer = Publishing(ops)
        made = {
            "id": "blog",
            "name": "Blog",
            "template": layout(ops, "web_template", "Post", "Title"),
        }
        assert c.portal is not None
        c.portal.call(ops.create_site, made)
        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:sites"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run_id = send(c, chat["id"], "Write a first post and publish it.")["run"]
        wait_run(c, run_id)
        assert replied(c, chat["id"], run_id)["messages_list"][-1]["content"] == "Published."
        page = ops.sites.get("site:blog").post_page("posts:first")
        assert page is not None and page.title == "First"
    names = {"publish_post", "set_visibility", "publish_again", "create_record"}
    assert names <= set(model.tools(1))
