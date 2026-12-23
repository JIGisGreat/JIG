"""Subpages (docs/library/sites/a-site.md#subpages): a Page's parent Page in the same site, a loop
and another site's Page refused, any depth walked with loops; a subpage's address under its
parent's, moved with it, links followed; breadcrumbs given to a page; the default menu's top Pages;
and a parent taken out of its site leaving its children to its own. The publish page's browser is a
stand-in that uses every target it's given."""

from __future__ import annotations

import json

import pytest
from helpers import OUT, node, sock
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_site_links import drawn, link, page
from test_site_links import site as linked_site
from test_spans import call

from jig import sites
from jig.operations import Invalid
from jig.sites import links, tree


def site(c):
    """A site with its home, a draft at `/`, so the Pages made after it are at their names."""
    ops, key = linked_site(c)
    call(c, ops.new_page, key, "Home")
    return ops, key


def test_a_chain_of_a_thousand_is_walked_with_loops():
    keys = [f"layout:p{i}" for i in range(1000)]
    raw = {keys[i]: keys[i - 1] for i in range(1, 1000)}
    parents = tree.effective(raw, set(keys))
    assert len(tree.ancestors(keys[-1], parents)) == 999
    assert len(tree.descendants(keys[0], parents)) == 999
    pages = [
        sites.Published(address="/" + "".join(f"p{j}/" for j in range(i + 1)), layout=k, title=k)
        for i, k in enumerate(keys)
    ]
    got = tree.crumbs(pages[-1].address, pages, parents)
    assert len(got) == 1000 and got[0] == ("layout:p0", "/p0/")
    # A loop that came some other way ends where it repeats; a parent that isn't a Page here is
    # passed over to its own.
    looped = tree.effective({"a": "b", "b": "a"}, {"a"})
    assert looped == {} and tree.ancestors("a", {"a": "b", "b": "a"}) == ["b"]
    assert tree.effective({"c": "gone", "gone": "a"}, {"a", "c"}) == {"c": "a"}


def test_a_subpage_is_under_its_parent_and_moves_with_it(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        team = call(c, ops.new_page, key, "Team", "", about)
        assert team["address"] == "/about/team/"
        assert ops.get_site(key)["parents"] == {team["layout"]: about}
        # One with an address of its own elsewhere keeps it when its parent moves.
        own = call(c, ops.new_page, key, "Jobs", "/careers/", about)["layout"]
        home = page(ops, "Home", link(f"page:{team['layout']}"))
        for layout, at in ((about, "/about/"), (team["layout"], "/about/team/"), (home, "/")):
            call(c, ops.publish_page, key, layout, at)
        call(c, ops.spread_settled, key)
        call(c, ops.move_page, key, "/about/", "/company/")
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert s.page("/company/team/") is not None and s.page("/about/team/") is None
        assert s.redirects == {"/about/": "/company/", "/about/team/": "/company/team/"}
        assert s.draft(own).address == "/careers/"
        # What links to it is drawn again with where it is now.
        assert drawn(ops, key, "/").links == {f"page:{team['layout']}": "/company/team/"}
        folder = ops.sites.files(s.id)
        assert (folder / "company" / "team" / "index.html").is_file()
        # Moved back, it's where it was and the redirects there are gone.
        call(c, ops.move_page, key, "/company/", "/about/")
        s = ops.sites.get(key)
        assert s.page("/about/team/") is not None and "/about/team/" not in s.redirects


def test_a_moved_draft_takes_its_subpages_and_a_landing_on_a_page_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        team = call(c, ops.new_page, key, "Team", "", about)["layout"]
        call(c, ops.publish_page, key, team, "/about/team/")
        call(c, ops.set_page_site, about, key, "/company/")
        s = ops.sites.get(key)
        assert s.page("/company/team/") is not None and s.draft(about).address == "/company/"
        other = page(ops, "Other")
        call(c, ops.set_page_site, other, key, "/x/")
        call(c, ops.publish_page, key, other, "/x/team/")
        with pytest.raises(Invalid, match="There's a page at /x/team/"):
            call(c, ops.set_page_site, about, key, "/x/")
        assert ops.sites.get(key).draft(about).address == "/company/"


def test_a_move_onto_the_address_of_a_subpage_moving_on_is_allowed(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        p = call(c, ops.new_page, key, "X")["layout"]
        child = call(c, ops.new_page, key, "Y", "", p)["layout"]
        call(c, ops.publish_page, key, p, "/x/")
        call(c, ops.publish_page, key, child, "/x/y/")
        call(c, ops.move_page, key, "/x/", "/x/y/")
        s = ops.sites.get(key)
        assert s.page("/x/y/").layout == p and s.page("/x/y/y/").layout == child
        assert s.page("/x/") is None
        folder = ops.sites.files(s.id)
        assert (folder / "x" / "y" / "y" / "index.html").is_file()


def test_a_loop_and_another_sites_parent_are_refused(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        a = call(c, ops.new_page, key, "A")["layout"]
        b = call(c, ops.new_page, key, "B", "", a)["layout"]
        cc = call(c, ops.new_page, key, "C", "", b)["layout"]
        with pytest.raises(Invalid, match="would be under itself"):
            call(c, ops.set_page_parent, key, a, cc)
        with pytest.raises(Invalid, match="would be under itself"):
            call(c, ops.set_page_parent, key, a, a)
        shop = call(c, ops.create_site, {"name": "Shop"})["key"]
        theirs = call(c, ops.new_page, shop, "Theirs")["layout"]
        with pytest.raises(Invalid, match="a Page of its own site"):
            call(c, ops.set_page_parent, key, a, theirs)
        with pytest.raises(Invalid, match="a Page of its own site"):
            call(c, ops.new_page, key, "D", "", theirs)


def test_setting_a_parent_moves_a_page_and_those_under_it(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        team = call(c, ops.new_page, key, "Team")["layout"]
        lead = call(c, ops.new_page, key, "Lead", "", team)["layout"]
        call(c, ops.publish_page, key, team, "/team/")
        call(c, ops.publish_page, key, lead, "/team/lead/")
        done = call(c, ops.set_page_parent, key, team, about)
        assert done["address"] == "/about/team/"
        s = ops.sites.get(key)
        assert s.page("/about/team/lead/") is not None and s.redirects["/team/"] == "/about/team/"
        # To the top again, at the address it had (as undo asks).
        call(c, ops.set_page_parent, key, team, "", "/team/")
        s = ops.sites.get(key)
        assert s.page("/team/lead/") is not None and team not in s.parents
        # A deep chain: a Page under a thousand is refused as its ancestor's parent.
        s = ops.sites.get(key)
        made = [ops.create_layout({"type": "page", "name": f"P{i}"})["key"] for i in range(1000)]
        more = [sites.Draft(layout=k, address=f"/p{i}/") for i, k in enumerate(made)]
        s.drafts = [*s.drafts, *more]
        s.parents = {**s.parents, **{made[i]: made[i - 1] for i in range(1, 1000)}}
        ops.sites.put(s)
        with pytest.raises(Invalid, match="would be under itself"):
            call(c, ops.set_page_parent, key, made[0], made[-1])
        assert len(tree.ancestors(made[-1], ops.get_site(key)["parents"])) == 999


def test_breadcrumbs_go_from_home_to_the_page_and_follow_a_move(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        home = page(ops, "Home")
        about = page(ops, "About")
        team = page(ops, "Team", names=("Breadcrumbs",))
        call(c, ops.set_page_site, about, key, "/about/")
        call(c, ops.new_page, key, "x")  # a draft that isn't in the way
        call(c, ops.set_page_site, team, key, "/about/team/")
        call(c, ops.set_page_parent, key, team, about)
        for layout, at in ((home, "/"), (about, "/about/"), (team, "/about/team/")):
            call(c, ops.publish_page, key, layout, at)
        call(c, ops.spread_settled, key)
        crumbs = drawn(ops, key, "/about/team/").values["breadcrumbs"]
        assert crumbs == [
            {"label": "Home", "link": "../../"},
            {"label": "About", "link": "../../about/"},
            {"label": "Team", "link": "../../about/team/"},
        ]
        call(c, ops.move_page, key, "/about/", "/company/")
        call(c, ops.spread_settled, key)
        crumbs = drawn(ops, key, "/company/team/").values["breadcrumbs"]
        assert crumbs[1] == {"label": "About", "link": "../../company/"}
        # A page with no parent is given none.
        top = page(ops, "Top", names=("Breadcrumbs",))
        call(c, ops.set_page_site, top, key, "/top/")
        call(c, ops.publish_page, key, top, "/top/")
        assert drawn(ops, key, "/top/").values["breadcrumbs"] == []


def test_the_default_menu_is_the_top_pages(tmp_path):
    pages = [
        sites.Published(address="/about/", layout="layout:a", title="About"),
        sites.Published(address="/about/team/", layout="layout:t", title="Team"),
    ]
    assert [p.title for p in links.menu_pages(pages, [], {"layout:t": "layout:a"})] == ["About"]
    assert len(links.menu_pages(pages, ["page:layout:t"], {"layout:t": "layout:a"})) == 1


def test_a_parent_taken_out_leaves_its_children_to_its_own(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        a = call(c, ops.new_page, key, "A")["layout"]
        b = call(c, ops.new_page, key, "B", "", a)["layout"]
        cc = call(c, ops.new_page, key, "C", "", b)["layout"]
        call(c, ops.set_page_site, b, "", "")
        assert ops.get_site(key)["parents"] == {cc: a}
        assert ops.sites.get(key).draft(cc).address == "/a/b/c/"
        # A parent deleted is passed over the same way.
        d = call(c, ops.new_page, key, "D", "", cc)["layout"]
        ops.delete_layout(cc)
        assert ops.get_site(key)["parents"] == {d: a}


def test_the_node_sets_a_pages_parent(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        team = call(c, ops.new_page, key, "Team")["layout"]
        put = node("p", "sites.page_parent", values={"site": key, "layout": team, "parent": about})
        wired = [hlink("p", "address", "out", "r")]
        root = grp([put, OUT], wired, outputs=[sock("r", "string", "R")])
        done = run(c, doc("tree", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]
        assert ops.sites.get(key).draft(team).address == "/about/team/"
