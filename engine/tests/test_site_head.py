"""Publishing basics (docs/library/sites/publishing-basics.md): what a page's head says, the
site's icon and share picture, the sitemap and robots.txt, and the missing page, drawn by a
stand-in for the publish page's browser and read through the public server."""

from __future__ import annotations

import io
import re

import pytest
from fastapi.testclient import TestClient
from helpers import state
from PIL import Image
from starlette.testclient import TestClient as Reader
from test_agents import client
from test_sites import Publishing

from jig.operations import Invalid
from jig.sites import head, public


def call(c: TestClient, fn, *args):
    assert c.portal is not None
    return c.portal.call(fn, *args)


def png(size: tuple[int, int] = (600, 400), mode: str = "RGB") -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, (200, 80, 40, 255) if mode == "RGBA" else (200, 80, 40)).save(out, "PNG")
    return out.getvalue()


def site(c: TestClient, **fields):
    ops = state(c).ops
    ops.renderer = Publishing(ops)
    made = call(c, ops.create_site, {"name": "Blog", **fields})
    return ops, made["key"], ops.sites.files(made["id"])


def page(ops, name: str, description: str = "") -> str:
    return ops.create_layout({"type": "page", "name": name, "description": description})["key"]


def published(c: TestClient, ops, key: str, layout: str, at: str) -> str:
    call(c, ops.publish_page, key, layout, at)
    call(c, ops.spread_settled, key)
    folder = ops.sites.files(ops.sites.get(key).id)
    return (folder / at.strip("/") / "index.html").read_text()


def test_a_page_title_is_its_own_with_the_sites():
    assert head.page_title("About", "Blog", "/about/") == "About · Blog"
    assert head.page_title("Home", "Blog", "/") == "Blog"
    assert head.page_title("blog", "Blog", "/blog/") == "Blog"


def test_the_head_says_what_it_can_without_the_sites_address(tmp_path):
    with client(tmp_path) as c:
        ops, key, _ = site(c, description="Notes on making things")
        text = published(c, ops, key, page(ops, "About", "Who we are"), "/about/")
        assert "<title>About · Blog</title>" in text
        assert 'name="description" content="Who we are"' in text
        assert 'property="og:title" content="About"' in text
        assert 'property="og:site_name" content="Blog"' in text
        assert 'name="twitter:card" content="summary"' in text
        # A whole address needs the site's.
        assert "og:url" not in text and "canonical" not in text and "og:image" not in text
        # A page with no description of its own has the site's.
        home = published(c, ops, key, page(ops, "Home"), "/")
        assert "<title>Blog</title>" in home
        assert 'name="description" content="Notes on making things"' in home


def test_the_sites_icon_and_share_picture_are_published_and_said_again_in_place(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder = site(c)
        about = published(c, ops, key, page(ops, "About"), "/about/")
        assert "og:image" not in about and 'rel="icon"' not in about
        drawn = len(ops.renderer.jobs)
        ops.paths.files.mkdir(parents=True, exist_ok=True)
        (ops.paths.files / "share.png").write_bytes(png((2400, 1200)))
        icon = ops.image_resources.add(png((512, 512), "RGBA"))
        call(
            c,
            ops.update_site,
            key,
            {"address": "https://example.com", "icon": f"image:{icon}", "image": "share.png"},
        )
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert set(s.kept) == {"icon", "image"}
        text = (folder / "about" / "index.html").read_text()
        # Said again without drawing the page again.
        assert len(ops.renderer.jobs) == drawn
        assert f'<link rel="icon" type="image/png" href="../assets/{s.kept["icon"]}">' in text
        assert f'property="og:image" content="https://example.com/assets/{s.kept["image"]}"' in text
        assert 'property="og:url" content="https://example.com/about/"' in text
        assert 'rel="canonical" href="https://example.com/about/"' in text
        assert 'content="summary_large_image"' in text
        assert text.count("<title>") == 1 and text.count('rel="canonical"') == 1
        with Image.open(folder / "assets" / s.kept["icon"]) as made:
            assert made.size == (256, 256)
        with Image.open(folder / "assets" / s.kept["image"]) as made:
            assert made.format == "JPEG" and made.size == (1200, 600)
        # The resource's users name the site, so deleting it asks first.
        assert {u["key"] for u in ops.resource_users()[f"image:{icon}"]} == {key}
        # A picture that isn't there is refused.
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"icon": "nothing.png"})
        # Cleared, the head says so and the files go.
        call(c, ops.update_site, key, {"icon": "", "image": ""})
        call(c, ops.spread_settled, key)
        text = (folder / "about" / "index.html").read_text()
        assert 'rel="icon"' not in text and "og:image" not in text
        assert not (folder / "assets" / s.kept["icon"]).exists()


def test_a_posts_own_picture_is_its_share_picture(tmp_path):
    with client(tmp_path) as c:
        template = state(c).ops.create_layout({"type": "web_template", "name": "Post"})["key"]
        ops, key, folder = site(c, template=template, address="https://example.com")
        posts = ops.sites.get(key).posts
        rid = call(c, ops.create_record, posts, {"title": "Hello", "image": "https://x.org/a.png"})[
            "id"
        ]
        done = call(c, ops.publish_post, key, rid)
        text = (folder / done["address"].strip("/") / "index.html").read_text()
        assert "<title>Hello · Blog</title>" in text
        assert 'property="og:type" content="article"' in text
        assert 'property="og:image" content="https://x.org/a.png"' in text


def test_the_sitemap_and_robots_follow_what_is_published(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder = site(c)
        about = page(ops, "About")
        published(c, ops, key, about, "/about/")
        published(c, ops, key, page(ops, "Home"), "/")
        # No sitemap without the site's address, which it needs.
        assert not (folder / "sitemap.xml").exists()
        assert (folder / "robots.txt").read_text() == "User-agent: *\nAllow: /\n"
        call(c, ops.update_site, key, {"address": "https://example.com/"})
        call(c, ops.spread_settled, key)
        robots = (folder / "robots.txt").read_text()
        assert robots.endswith("Sitemap: https://example.com/sitemap.xml\n")
        listed = re.findall(r"<loc>([^<]+)</loc>", (folder / "sitemap.xml").read_text())
        assert listed == ["https://example.com/", "https://example.com/about/"]
        # An unlisted page isn't listed; a moved one is listed where it is.
        call(c, ops.set_visibility, key, "/", "unlisted")
        call(c, ops.move_page, key, "/about/", "/who/")
        call(c, ops.spread_settled, key)
        listed = re.findall(r"<loc>([^<]+)</loc>", (folder / "sitemap.xml").read_text())
        assert listed == ["https://example.com/who/"]
        moved = (folder / "who" / "index.html").read_text()
        assert 'property="og:url" content="https://example.com/who/"' in moved
        # With no page, neither is there.
        for at in ("/", "/who/", "/about/"):
            call(c, ops.unpublish_page, key, at)
        call(c, ops.spread_settled, key)
        assert not (folder / "sitemap.xml").exists() and not (folder / "robots.txt").exists()


def test_a_missing_address_is_answered_with_the_sites_missing_page(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder = site(c)
        published(c, ops, key, page(ops, "Home"), "/")
        [job] = ops.renderer.missing
        assert job["home"] == "/" and job["side"] == "light"
        text = (folder / "404.html").read_text()
        assert "<title>Page not found · Blog</title>" in text and 'name="robots"' in text
        assert re.search(r'href="/assets/[0-9a-f]{16}\.css"', text)
        s = ops.sites.get(key)
        # Read at its id, its files are named from there, with a 404.
        reader = Reader(
            public.Public(ops.sites.folder, ops.sites.public), base_url="http://localhost"
        )
        got = reader.get(f"/{s.id}/nothing/here/")
        assert got.status_code == 404 and "Lost?" in got.text
        assert f'href="/{s.id}/assets/' in got.text
        sheet = re.search(r'href="(/[^"]+\.css)"', got.text)
        assert sheet and reader.get(sheet.group(1)).status_code == 200
        # Drawn again only when what it's drawn from changes; gone with the last page.
        published(c, ops, key, page(ops, "About"), "/about/")
        assert len(ops.renderer.missing) == 1
        call(c, ops.update_site, key, {"side": "dark"})
        call(c, ops.spread_settled, key)
        assert len(ops.renderer.missing) == 2 and ops.renderer.missing[-1]["side"] == "dark"
        for at in ("/", "/about/"):
            call(c, ops.unpublish_page, key, at)
        call(c, ops.spread_settled, key)
        assert not (folder / "404.html").exists() and ops.sites.get(key).missing == []


def test_a_missing_page_at_a_path_is_named_from_it(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder = site(c, address="https://example.com/blog")
        published(c, ops, key, page(ops, "Home"), "/")
        assert ops.renderer.missing[-1]["home"] == "/blog/"
        assert 'href="/blog/assets/' in (folder / "404.html").read_text()
        reader = Reader(
            public.Public(ops.sites.folder, ops.sites.public), base_url="http://example.com"
        )
        got = reader.get("/blog/nothing/")
        assert got.status_code == 404 and 'href="/blog/assets/' in got.text


def test_an_svg_icon_is_refused_and_a_failed_missing_page_is_tried_once(tmp_path):
    from jig import rendering

    with client(tmp_path) as c:
        ops, key, folder = site(c)
        with pytest.raises(ValueError):
            head.icon_file(b"<svg/>", True)
        # A missing page that can't be drawn is tried and logged once for what it's drawn from.
        tries = []

        class Failing(Publishing):
            async def draw(self, page, format):
                if self.ops.print_job(page.cookie[1]).get("missing"):
                    tries.append(1)
                    raise rendering.RenderError("no browser")
                return await super().draw(page, format)

        ops.renderer = Failing(ops)
        published(c, ops, key, page(ops, "Home"), "/")
        call(c, ops.spread_settled, key)
        call(c, ops.spread_settled, key)
        assert len(tries) == 1
        call(c, ops.update_site, key, {"side": "dark"})
        call(c, ops.spread_settled, key)
        assert len(tries) == 2


@pytest.mark.parametrize(
    "address",
    ["https://exa mple.com", "https://", "http:///x", "ftp://example.com", "https://a.com/\nx"],
)
def test_a_sites_address_is_a_whole_web_address(tmp_path, address):
    with client(tmp_path) as c:
        ops, key, _ = site(c)
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"address": address})
        call(c, ops.update_site, key, {"address": "https://example.com/blog/"})


def test_a_sites_source_code_link_ends_its_pages_when_on(tmp_path):
    from jig import version

    with client(tmp_path) as c:
        ops, key, folder = site(c)
        about = published(c, ops, key, page(ops, "About"), "/about/")
        assert "data-jig-source" not in about
        drawn = len(ops.renderer.jobs)
        # Turned on, every page and the missing page end with it, without drawing pages again.
        call(c, ops.update_site, key, {"source_link": True})
        call(c, ops.spread_settled, key)
        link = f'<a href="{version.SOURCE}" rel="noopener">Source code</a></div>\n</body>'
        text = (folder / "about" / "index.html").read_text()
        assert link in text and text.count("data-jig-source") == 1
        assert len(ops.renderer.jobs) == drawn
        assert link in (folder / "404.html").read_text()
        # A page published and one moved while it's on keep it once.
        assert link in published(c, ops, key, page(ops, "Home"), "/")
        call(c, ops.move_page, key, "/about/", "/who/")
        call(c, ops.spread_settled, key)
        assert (folder / "who" / "index.html").read_text().count("data-jig-source") == 1
        # Turned off, it's taken out.
        call(c, ops.update_site, key, {"source_link": False})
        call(c, ops.spread_settled, key)
        for at in ("who", ""):
            assert "data-jig-source" not in (folder / at / "index.html").read_text()
        assert "data-jig-source" not in (folder / "404.html").read_text()


def test_the_foot_is_said_again_in_place():
    body = "\n<body>\n<main></main>\n</body>\n</html>\n"
    end = '<div data-jig-source style="x"><a href="y">Source code</a></div>\n'
    on = head.with_foot(body, end)
    assert on == "\n<body>\n<main></main>\n" + end + "</body>\n</html>\n"
    assert head.with_foot(on, end) == on and head.with_foot(on, "") == body
