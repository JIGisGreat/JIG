"""A Page's Order (docs/library/sites/a-site.md#order): kept by layout key, and the default menu
sorted by it then title. The publish page's browser is a stand-in."""

from __future__ import annotations

import json

import pytest
from helpers import OUT, node, sock
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_site_tree import site as tree_site
from test_spans import call, layout

from jig.operations import Invalid


def test_a_pages_order_is_kept_and_the_menu_goes_by_it_then_title(tmp_path):
    with client(tmp_path) as c:
        ops, key = tree_site(c)
        made = {n: call(c, ops.new_page, key, n)["layout"] for n in ("Zoo", "About", "Blog")}
        home = layout(ops, "page", "Menu", "Pages")
        for name, w in made.items():
            call(c, ops.publish_page, key, w, f"/{name.lower()}/")
        call(c, ops.publish_page, key, home, "/menu/")
        call(c, ops.spread_settled, key)

        def titles() -> list[str]:
            return [i["title"] for i in ops.sites.get(key).page("/menu/").values["pages"]]

        # With none, by title (Home is a draft, so not listed).
        assert titles() == ["About", "Blog", "Menu", "Zoo"]
        got = call(c, ops.set_page_order, key, {made["Zoo"]: 1, made["Blog"]: 2})
        assert got["order"] == {made["Zoo"]: 1, made["Blog"]: 2}
        call(c, ops.spread_settled, key)
        # Order 0 (none) comes before 1, so the others first, by title, then Zoo and Blog.
        assert titles() == ["About", "Menu", "Zoo", "Blog"]
        assert ops.get_site(key)["order"] == {made["Zoo"]: 1, made["Blog"]: 2}
        # 0 takes it away; what isn't a Page of the site, or a whole number, is refused.
        call(c, ops.set_page_order, key, {made["Zoo"]: 0})
        assert ops.sites.get(key).order == {made["Blog"]: 2}
        other = layout(ops, "page", "Elsewhere")
        for wrong in ({other: 1}, {made["Zoo"]: 1.5}, {made["Zoo"]: True}, {}):
            with pytest.raises(Invalid):
                call(c, ops.set_page_order, key, wrong)


def test_the_set_page_order_node_and_endpoint(tmp_path):
    with client(tmp_path) as c:
        ops, key = tree_site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        sid = ops.sites.get(key).id
        r = c.post(f"/api/sites/{sid}/pages/order", json={"order": {about: 3}})
        assert r.status_code == 200, r.text
        assert r.json()["order"] == {about: 3}
        put = node("p", "sites.page_order", values={"site": key, "layout": about, "order": 5})
        root = grp([put, OUT], [hlink("p", "order", "out", "r")], outputs=[sock("r", "json", "R")])
        done = run(c, doc("order", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]
        assert ops.sites.get(key).order == {about: 5}


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_an_order_that_is_not_a_finite_number_is_refused(tmp_path, value):
    with client(tmp_path) as c:
        ops, key = tree_site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        with pytest.raises(Invalid):
            call(c, ops.set_page_order, key, {about: value})
        sid = ops.sites.get(key).id
        r = c.post(
            f"/api/sites/{sid}/pages/order",
            content=f'{{"order": {{"{about}": {json.dumps(value)}}}}}',
            headers={"content-type": "application/json"},
        )
        assert r.status_code == 400, r.text
