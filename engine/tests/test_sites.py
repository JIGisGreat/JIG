"""Sites (docs/library/sites/README.md): the document and its addresses, pages published with a
stand-in for the publish page's browser, unpublished and moved, the files in the site's folder,
and the nodes and endpoints over them."""

from __future__ import annotations

import asyncio
import base64
import json

import pytest
from helpers import OUT, link, make_ops, node, sock, state
from test_agents import client
from test_assets import doc, grp, run

from jig import sites
from jig.operations import Invalid, NotFound
from jig.sites import files as site_files

PNG = b"\x89PNG picture"
FONT = b"wOF2 font"


def shot(text: str = "Hello", still: list[str] | None = None, picture: bytes = PNG) -> dict:
    """What the publish page would leave: a page naming a picture and a stylesheet naming a
    font, each as a hole."""
    return {
        "html": f'<div class="pub" style="--x: 1"><img src="__jig_asset_0__"><p>{text}</p></div>',
        "css": '.pub { margin: 0 }\n@font-face { src: url("__jig_asset_1__") }',
        "theme": ".pub { --colour-bg-base: #123456 }",
        "assets": [
            {"type": "image/png", "data": base64.b64encode(picture).decode()},
            {"type": "font/woff2", "data": base64.b64encode(FONT).decode()},
        ],
        "still": still or [],
        "lang": "en",
    }


class Publishing:
    """A stand-in for the browser: what it was asked to draw and what the page was given."""

    def __init__(self, ops, gives: dict | None = None):
        self.ops = ops
        self.gives = gives or shot()
        self.jobs: list[dict] = []
        self.asked: list = []
        # The site's missing page's, apart (docs/library/sites/publishing-basics.md#a-missing-page).
        self.missing: list[dict] = []

    async def draw(self, page, format: str) -> list[bytes]:
        job = self.ops.print_job(page.cookie[1])
        if job.get("missing"):
            self.missing.append(job)
            return [json.dumps({**shot("Lost?"), "title": "Page not found"}).encode()]
        self.asked.append((page, format))
        self.jobs.append(job)
        return [json.dumps(self.gives).encode()]

    async def stop(self) -> None:
        pass


def a_page(ops, **more) -> str:
    return ops.create_layout(
        {
            "type": "page",
            "name": "About",
            "description": "Who we are",
            "parameters": [{"id": "who", "name": "Who", "type": "string"}],
            **more,
        }
    )["key"]


def publishing(tmp_path, **site):
    ops = make_ops(tmp_path)
    ops.renderer = Publishing(ops)
    made = asyncio.run(ops.create_site({"name": "Blog", **site}))
    return ops, made["key"], ops.sites.files(made["id"])


# ── The document ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("/", "/"),
        ("about", "/about/"),
        ("/2026//hello/", "/2026/hello/"),
        ("a.b~c_d-e", "/a.b~c_d-e/"),
    ],
)
def test_an_address_is_kept_with_a_slash_at_each_end(given, kept):
    assert sites.address_of(given) == kept


@pytest.mark.parametrize("given", ["", "/../x/", "/a b/", "/assets/x/", "/caf%C3%A9/"])
def test_an_address_that_cant_be_is_refused(given):
    with pytest.raises(ValueError):
        sites.address_of(given)


def test_a_site_is_made_changed_and_deleted_with_its_folder(tmp_path):
    ops, key, folder = publishing(tmp_path)
    assert asyncio.run(ops.create_site({"name": "Blog"}))["name"] == "Blog.001"
    with pytest.raises(Invalid):
        asyncio.run(ops.create_site({"address": "mywebsite.com"}))
    with pytest.raises(NotFound):
        asyncio.run(ops.update_site(key, {"theme": "theme:nothing"}))
    with pytest.raises(Invalid):
        asyncio.run(ops.update_site(key, {"colour": "red"}))
    theme = ops.create_theme({"name": "Harbour"})
    got = asyncio.run(
        ops.update_site(key, {"address": "https://mywebsite.com/", "theme": theme["id"]})
    )
    assert (got["address"], got["theme"], got["folder"]) == (
        "https://mywebsite.com",
        theme["key"],
        str(folder),
    )
    asyncio.run(ops.publish_page(key, a_page(ops), "/"))
    assert folder.is_dir()
    asyncio.run(ops.delete_site(key))
    assert not folder.exists() and ops.sites.get(key) is None


def test_two_sites_cant_share_an_address_and_two_from_before_are_said(tmp_path):
    """The public server serves one site at an address
    (docs/library/sites/public-server.md#which-site), so a second is refused;
    two that share one from before are read as they are, each naming the other."""
    ops, key, _ = publishing(tmp_path, address="https://mywebsite.com")
    with pytest.raises(Invalid, match="Blog"):
        asyncio.run(ops.create_site({"name": "Shop", "address": "https://MyWebsite.com/"}))
    shop = asyncio.run(ops.create_site({"name": "Shop", "address": "https://mywebsite.com/shop"}))
    with pytest.raises(Invalid):
        asyncio.run(ops.update_site(shop["key"], {"address": "http://mywebsite.com"}))
    assert ops.get_site(key)["same_address"] == []
    # Two saved before it was refused: both read, said, and changed as ever.
    other = ops.sites.get(shop["key"])
    assert other is not None
    ops.sites.put(other.model_copy(update={"address": "https://mywebsite.com"}))
    listed = {s["name"]: s["same_address"] for s in ops.list_sites()}
    assert listed == {
        "Blog": [{"key": shop["key"], "name": "Shop"}],
        "Shop": [{"key": key, "name": "Blog"}],
    }
    assert asyncio.run(ops.update_site(shop["key"], {"description": "Things"}))["same_address"]
    # Given another, neither shares one.
    asyncio.run(ops.update_site(shop["key"], {"address": "https://shop.mywebsite.com"}))
    assert ops.get_site(key)["same_address"] == []


def test_the_store_keeps_each_site_as_read_and_gives_a_copy(tmp_path):
    """A document read once until its file changes, each caller given its own copy; one saved
    `later` kept only in memory until it's flushed (H87)."""
    store = sites.SiteStore(tmp_path / "sites", tmp_path / "public")
    s = sites.Site(id="s1", pages=[sites.Published(address="/a/", layout="layout:x")])
    store.put(s)
    got = store.get("site:s1")
    assert got is not None and got == s
    got.replace(got.pages[0], unlisted=True)
    got.redirects["/b/"] = "/a/"
    got.pages.append(sites.Published(address="/c/", layout="layout:x"))
    assert store.get("s1") == s
    # Changed on disk, it's read again.
    path = tmp_path / "sites" / "s1.json"
    path.write_text(s.model_copy(update={"name": "Other"}).model_dump_json())
    assert store.get("s1").name == "Other"  # type: ignore[union-attr]
    # Saved later: read back at once, written only when flushed, marked unsaved till then; a
    # store started after one stopped with it unsaved finds it cut short.
    store.put(got, later=True)
    assert store.get("s1") == got and "Other" in path.read_text()
    assert not store.cut_short("s1")
    assert sites.SiteStore(tmp_path / "sites", tmp_path / "public").cut_short("s1")
    assert store.flush("s1") and not store.flush("s1")
    again = sites.SiteStore(tmp_path / "sites", tmp_path / "public")
    assert again.get("s1") == got and not again.cut_short("s1")
    # A file removed outside JIG leaves the list.
    path.unlink()
    assert store.list() == [] and store.get("s1") is None
    store.put(got)
    assert store.delete("s1") and store.get("s1") is None and store.list() == []


# ── Publishing ───────────────────────────────────────────────────────────────


def test_a_page_is_published_at_its_address_with_its_files_named_by_their_contents(tmp_path):
    ops, key, folder = publishing(tmp_path, address="https://mywebsite.com")
    theme = ops.create_theme({"name": "Harbour"})["key"]
    asyncio.run(ops.update_site(key, {"theme": theme}))
    page = a_page(ops)
    done = asyncio.run(ops.publish_page(key, page, "about", {"Who": "Us"}))
    target = folder / "about" / "index.html"
    assert done == {
        "site": key,
        "address": "/about/",
        "path": str(target),
        "url": "https://mywebsite.com/about/",
        "still": [],
        "unlinked": [],
    }
    [(drawn, format)] = ops.renderer.asked
    assert format == "html" and drawn.url == f"{ops.print_base}/publish"
    [job] = ops.renderer.jobs
    assert (job["layout"], job["theme"], job["side"]) == (page, theme, "light")
    assert job["copies"][0]["values"] == {"who": "Us"}
    assert ops.passes.find(drawn.cookie[1]) is None  # the pass ended with it

    html = target.read_text()
    picture, font = site_files.named("image/png", PNG), site_files.named("font/woff2", FONT)
    assert f'<img src="../assets/{picture}">' in html
    assert "<title>About · Blog</title>" in html and 'content="Who we are"' in html
    sheets = [p for p in (folder / "assets").iterdir() if p.suffix == ".css"]
    [sheet] = [p for p in sheets if "font-face" in p.read_text()]
    [themed] = [p for p in sheets if "#123456" in p.read_text()]
    assert f'href="../assets/{sheet.name}"' in html and f'href="../assets/{themed.name}"' in html
    assert f'url("{font}")' in sheet.read_text()
    assert (folder / "assets" / picture).read_bytes() == PNG
    [record] = ops.get_site(key)["pages"]
    assert (record["address"], record["layout"], record["title"]) == ("/about/", page, "About")
    assert sorted(record["assets"]) == sorted([sheet.name, themed.name, picture, font])


def test_only_a_page_is_published(tmp_path):
    ops, key, _ = publishing(tmp_path)
    deck = ops.create_layout({"type": "layout", "name": "Deck", "page": {"w": 400, "h": 300}})
    with pytest.raises(Invalid):
        asyncio.run(ops.publish_page(key, deck["key"], "/"))
    with pytest.raises(Invalid):
        asyncio.run(ops.publish_page(key, a_page(ops), "/assets/"))


def test_what_a_reader_cant_use_is_said(tmp_path):
    ops, key, _ = publishing(tmp_path)
    ops.renderer.gives = shot(still=["Button (b1)"])
    done = asyncio.run(ops.publish_page(key, a_page(ops), "/"))
    assert done["still"] == ["Button (b1)"]
    assert ops.get_site(key)["pages"][0]["still"] == ["Button (b1)"]


def test_publishing_again_replaces_the_page_and_drops_the_files_it_no_longer_uses(tmp_path):
    ops, key, folder = publishing(tmp_path)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/"))
    old = site_files.named("image/png", PNG)
    ops.renderer.gives = shot("Changed", picture=b"another picture")
    asyncio.run(ops.publish_page(key, page, "/"))
    assert "Changed" in (folder / "index.html").read_text()
    assert not (folder / "assets" / old).exists()
    assert len(ops.get_site(key)["pages"]) == 1


# ── Unpublishing and moving ──────────────────────────────────────────────────


def test_a_move_leaves_a_redirect_and_keeps_the_way_to_its_files(tmp_path):
    ops, key, folder = publishing(tmp_path)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/about/"))
    asyncio.run(ops.publish_page(key, page, "/"))
    with pytest.raises(Invalid):
        asyncio.run(ops.move_page(key, "/about/", "/"))
    got = asyncio.run(ops.move_page(key, "/about/", "/2026/team/"))
    assert [p["address"] for p in got["pages"]] == ["/", "/2026/team/"]
    assert got["redirects"] == {"/about/": "/2026/team/"}
    moved = (folder / "2026" / "team" / "index.html").read_text()
    picture = site_files.named("image/png", PNG)
    assert f'src="../../assets/{picture}"' in moved and "../../assets/" in moved
    redirect = (folder / "about" / "index.html").read_text()
    assert 'url=../2026/team/"' in redirect

    # Moved on again, the first redirect follows it; moved back, its redirect goes.
    got = asyncio.run(ops.move_page(key, "/2026/team/", "/team/"))
    assert got["redirects"] == {"/about/": "/team/", "/2026/team/": "/team/"}
    assert "url=../team/" in (folder / "about" / "index.html").read_text()
    got = asyncio.run(ops.move_page(key, "/team/", "/about/"))
    assert got["redirects"] == {"/2026/team/": "/about/", "/team/": "/about/"}
    assert f'src="../assets/{picture}"' in (folder / "about" / "index.html").read_text()


def test_unpublishing_removes_the_page_and_the_folders_it_leaves_empty(tmp_path):
    ops, key, folder = publishing(tmp_path)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/2026/hello/"))
    asyncio.run(ops.publish_page(key, page, "/2026/"))
    asyncio.run(ops.move_page(key, "/2026/hello/", "/hello/"))
    asyncio.run(ops.unpublish_page(key, "/2026/hello/"))  # the redirect
    assert (folder / "2026" / "index.html").is_file()
    assert not (folder / "2026" / "hello").exists()
    got = asyncio.run(ops.unpublish_page(key, "/hello/"))
    assert [p["address"] for p in got["pages"]] == ["/2026/"]
    assert not (folder / "hello").exists()
    asyncio.run(ops.unpublish_page(key, "/2026/"))
    assert sorted(p.name for p in folder.iterdir()) == ["assets"]
    assert list((folder / "assets").iterdir()) == []
    with pytest.raises(NotFound):
        asyncio.run(ops.unpublish_page(key, "/2026/"))


# ── Nodes and endpoints ──────────────────────────────────────────────────────


def test_the_nodes_make_a_site_and_publish_a_page_in_it(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        page = a_page(ops)
        made = run(
            c,
            doc(
                "pub",
                {
                    "root": grp(
                        [
                            node("s", "sites.create", values={"name": "Blog"}),
                            node("p", "sites.publish", values={"layout": page, "address": "hi"}),
                            OUT,
                        ],
                        [link("s", "site", "p", "site"), link("p", "address", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", json.dumps(made)[:2000]
        assert made["outputs"]["r"] == "/hi/"
        [site] = c.get("/api/sites").json()["sites"]
        assert [p["address"] for p in site["pages"]] == ["/hi/"]

        sid = site["id"]
        moved = c.post(f"/api/sites/{sid}/pages/move", json={"address": "/hi/", "to": "/x/"})
        assert moved.status_code == 200 and moved.json()["redirects"] == {"/hi/": "/x/"}
        gone = c.post(f"/api/sites/{sid}/pages/unpublish", json={"address": "/nothing/"})
        assert gone.status_code == 404
        assert c.delete(f"/api/sites/{sid}").status_code == 200
        assert c.get("/api/sites").json()["sites"] == []


def test_undoing_a_move_can_remove_only_the_redirects_it_left(tmp_path):
    ops, key, _ = publishing(tmp_path)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/about/"))
    asyncio.run(ops.publish_page(key, page, "/team/"))
    # Another tab, or an automation, moves another page meanwhile.
    other = a_page(ops, name="Other")
    asyncio.run(ops.publish_page(key, other, "/other/"))
    first = asyncio.run(ops.move_page(key, "/about/", "/crew/"))
    assert first["redirects_left"] == ["/about/"]
    elsewhere = asyncio.run(ops.move_page(key, "/other/", "/others/"))
    assert elsewhere["redirects_left"] == ["/other/"]
    # Moved back, as undo does: only its own is reported, so only it is removed.
    back = asyncio.run(ops.move_page(key, "/crew/", "/about/"))
    assert back["redirects_left"] == ["/crew/"]
    assert set(back["redirects"]) == {"/other/", "/crew/"}
    assert asyncio.run(ops.move_page(key, "/about/", "/about/"))["redirects_left"] == []
