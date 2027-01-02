"""A site in more than one language, published in each
(docs/library/sites/languages.md#published-in-each-language): links to the site's pages go to
their versions in the page's language, each page's head and the sitemap name its versions by
hreflang, a Language Switcher is given them, and each language has its own tag and index pages,
feeds and search index. The publish page's browser is a stand-in."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest
from test_agents import client
from test_sites import Publishing
from test_spans import blog, call, layout

from jig.operations import Invalid
from jig.sites import files

ATOM = "{http://www.w3.org/2005/Atom}"
XHTML = "{http://www.w3.org/1999/xhtml}"


class Linking(Publishing):
    """The stand-in browser, each layout using the links `uses` names for it."""

    def __init__(self, ops):
        super().__init__(ops)
        self.uses: dict[str, list[str]] = {}

    async def draw(self, page, format: str) -> list[bytes]:
        job = self.ops.print_job(page.cookie[1])
        [got] = await super().draw(page, format)
        if job.get("missing"):
            return [got]
        return [json.dumps({**json.loads(got), "links": self.uses.get(job["layout"], [])}).encode()]


def bilingual(c):
    ops, key, folder, post = blog(c)
    ops.renderer = Linking(ops)
    call(
        c,
        ops.update_site,
        key,
        {"language": "en-CA", "languages": ["fr"], "address": "https://b.example"},
    )
    return ops, key, folder, post


def drawn_at(ops) -> list[str]:
    return [j["at"] for j in ops.renderer.jobs]


def test_a_link_goes_to_its_pages_version_in_the_language_its_on(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        home = layout(ops, "page", "Home")
        ops.renderer.uses[home] = [f"page:{about}"]
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_page, key, home, "/")
        fr_home = call(c, ops.new_translation, key, home, "fr")["layout"]
        ops.renderer.uses[fr_home] = [f"page:{about}"]
        call(c, ops.publish_page, key, fr_home, "/fr/")
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        # With no French About yet, the French home links the original.
        assert s.page("/fr/").links == {f"page:{about}": "/about/"}
        assert ops.renderer.jobs[-1]["links"][f"page:{about}"] == "/about/"

        # Its translation published, the French home alone is drawn again, linking it.
        fr_about = call(c, ops.new_translation, key, about, "fr")["layout"]
        before = len(ops.renderer.jobs)
        call(c, ops.publish_page, key, fr_about, "/fr/about/")
        call(c, ops.spread_settled, key)
        assert drawn_at(ops)[before:] == ["/fr/about/", "/fr/"]
        s = ops.sites.get(key)
        assert s.page("/fr/").links == {f"page:{about}": "/fr/about/"}
        assert s.page("/").links == {f"page:{about}": "/about/"}
        # Nothing more to draw: a spread after draws nothing.
        before = len(ops.renderer.jobs)
        call(c, ops.spread, key)
        assert len(ops.renderer.jobs) == before

        # Unpublished, the French home goes back to the original.
        call(c, ops.unpublish_page, key, "/fr/about/")
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/fr/").links == {f"page:{about}": "/about/"}


def test_each_pages_head_and_the_sitemap_name_its_versions(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.spread_settled, key)
        assert "hreflang" not in files.page_file(folder, "/about/").read_text()
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        call(c, ops.publish_page, key, fr, "/fr/about/")
        call(c, ops.spread_settled, key)
        want = [
            '<link rel="alternate" hreflang="en-CA" href="https://b.example/about/">',
            '<link rel="alternate" hreflang="fr" href="https://b.example/fr/about/">',
            '<link rel="alternate" hreflang="x-default" href="https://b.example/about/">',
        ]
        for at in ("/about/", "/fr/about/"):
            text = files.page_file(folder, at).read_text()
            assert all(line in text for line in want), at
        # Each in the sitemap, with its versions.
        urls = ET.fromstring((folder / "sitemap.xml").read_text())
        [first] = [u for u in urls if u[0].text == "https://b.example/about/"]
        named = {x.get("hreflang"): x.get("href") for x in first.iter(f"{XHTML}link")}
        assert named == {
            "en-CA": "https://b.example/about/",
            "fr": "https://b.example/fr/about/",
            "x-default": "https://b.example/about/",
        }
        # Unlisted, the French one is named nowhere, and the heads are said again in place.
        before = len(ops.renderer.jobs)
        call(c, ops.set_visibility, key, "/fr/about/", "unlisted")
        call(c, ops.spread_settled, key)
        assert "hreflang" not in files.page_file(folder, "/about/").read_text()
        assert "xhtml:link" not in (folder / "sitemap.xml").read_text()
        assert len(ops.renderer.jobs) == before
        assert ops.sites.get(key).page("/about/").alternates == ""


def test_a_language_switcher_is_given_the_pages_versions(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        ops.renderer.uses[about] = ["versions"]
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.spread_settled, key)
        job = ops.renderer.jobs[-1]
        assert (job["versions"], job["language_home"]) == ({"en-CA": "/about/"}, "/")
        assert ops.sites.get(key).page("/about/").links == {"versions": "en-CA=/about/"}
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        before = len(ops.renderer.jobs)
        call(c, ops.publish_page, key, fr, "/fr/about/")
        call(c, ops.spread_settled, key)
        # The original draws its switcher again, now with the French one.
        assert sorted(drawn_at(ops)[before:]) == ["/about/", "/fr/about/"]
        fr_job = next(j for j in ops.renderer.jobs[before:] if j["at"] == "/fr/about/")
        assert fr_job["versions"] == {"en-CA": "/about/", "fr": "/fr/about/"}
        assert fr_job["language_home"] == "/fr/"
        assert ops.sites.get(key).page("/about/").links == {
            "versions": "en-CA=/about/ fr=/fr/about/"
        }


def test_each_language_has_its_tag_pages_feeds_and_search(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = bilingual(c)
        one = post("Hello", "2026-01-01", "Cats")
        made = call(c, ops.new_translation, key, one, "fr")
        call(c, ops.update_record, made["post"], {"title": "Bonjour", "tags": ["Chats"]})
        call(c, ops.publish_post, key, made["post"])
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert s.page("/fr/tags/chats/") is not None and s.page("/tags/cats/") is not None
        assert s.page("/tags/chats/") is None
        assert [i["title"] for i in s.page("/fr/tags/chats/").values["posts"]] == ["Bonjour"]
        # Each language's feed, in its own language.
        feed = ET.fromstring((folder / "fr" / "feed.xml").read_text())
        assert feed.get("{http://www.w3.org/XML/1998/namespace}lang") == "fr"
        assert [e.findtext(f"{ATOM}title") for e in feed.iter(f"{ATOM}entry")] == ["Bonjour"]
        assert "Bonjour" not in (folder / "feed.xml").read_text()
        text = files.page_file(folder, "/fr/2026/hello/").read_text()
        assert 'href="https://b.example/fr/feed.xml"' in text
        # And its search index.
        found = json.loads((folder / "fr" / "search.json").read_text())["posts"]
        assert [p["title"] for p in found] == ["Bonjour"]
        assert [p["title"] for p in json.loads((folder / "search.json").read_text())["posts"]] == [
            "Hello"
        ]
        # Published Posts lists a language's, the main one's with none.
        got = call(c, ops.published_posts, key, "", "", 5, "newest", "published", "fr")
        assert [p["title"] for p in got["posts"]] == ["Bonjour"]
        got = call(c, ops.published_posts, key, "", "", 5, "newest", "published", "")
        assert [p["title"] for p in got["posts"]] == ["Hello"]
        with pytest.raises(Invalid, match="isn't in de"):
            call(c, ops.published_posts, key, "", "", 5, "newest", "published", "de")
        # Unpublished, its tag page, feed and index go.
        call(c, ops.unpublish_post, key, made["post"])
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/fr/tags/chats/") is None
        assert not (folder / "fr" / "feed.xml").exists()
        assert not (folder / "fr" / "search.json").exists()


def test_a_languages_index_page_is_under_its_prefix(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = bilingual(c)
        index = layout(ops, "web_template", "Index", "Posts", "Type")
        call(c, ops.update_site, key, {"index_template": index})
        one = post("Hello", "2026-01-01")
        assert ops.sites.get(key).page("/posts/") is not None
        assert ops.sites.get(key).page("/fr/posts/") is None
        made = call(c, ops.new_translation, key, one, "fr")
        call(c, ops.update_record, made["post"], {"title": "Bonjour"})
        call(c, ops.publish_post, key, made["post"])
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert [i["title"] for i in s.page("/fr/posts/").values["posts"]] == ["Bonjour"]
        assert [i["title"] for i in s.page("/posts/").values["posts"]] == ["Hello"]


def test_a_languages_own_files_are_no_pages_address(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.publish_page, key, about, "/about/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        with pytest.raises(Invalid, match="can't start with /fr/feeds/"):
            call(c, ops.publish_page, key, fr, "/fr/feeds/x/")


def test_a_post_type_is_named_in_each_language(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = bilingual(c)
        index = layout(ops, "web_template", "Index", "Type")
        call(c, ops.update_site, key, {"index_template": index})
        one = post("Hello", "2026-01-01")
        french = call(c, ops.new_translation, key, one, "fr")["post"]
        call(c, ops.publish_post, key, one)
        call(c, ops.publish_post, key, french)
        call(c, ops.spread_settled, key)

        def titles() -> dict[str, str]:
            return {p.address: p.title for p in ops.sites.get(key).pages if p.index}

        assert titles() == {"/posts/": "Posts", "/fr/posts/": "Posts"}
        names = {"posts": {"fr": " Les  articles ", "en-CA": ""}}
        call(c, ops.update_site, key, {"type_names": names})
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).type_names == {"posts": {"fr": "Les articles"}}
        assert titles() == {"/posts/": "Posts", "/fr/posts/": "Les articles"}
        at = next(j for j in reversed(ops.renderer.jobs) if j["at"] == "/fr/posts/")
        assert "Les articles" in json.dumps(at, ensure_ascii=False)
        with pytest.raises(Invalid, match="no post type nope"):
            call(c, ops.update_site, key, {"type_names": {"nope": {"fr": "x"}}})


def test_type_names_keep_to_the_sites_types_and_languages(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        call(c, ops.update_site, key, {"post_types": [{"name": "Projects"}]})

        def named(names: dict) -> None:
            call(c, ops.update_site, key, {"type_names": names})

        def kept() -> dict:
            return ops.sites.get(key).type_names

        with pytest.raises(Invalid, match="de isn't one of the site's languages"):
            named({"posts": {"de": "Beiträge"}})
        with pytest.raises(Invalid, match="Only Posts is named for the main Language"):
            named({"projects": {"en-CA": "Works"}})
        named({"posts": {"en-CA": "News", "fr": "Articles"}, "projects": {"fr": "Projets"}})
        # A new main Language takes the old one's names.
        call(c, ops.update_site, key, {"language": "en-GB"})
        assert kept()["posts"] == {"en-GB": "News", "fr": "Articles"}
        # Unless it has a name of its own there.
        call(c, ops.update_site, key, {"language": "fr", "languages": []})
        assert kept() == {"posts": {"fr": "Articles"}}
        call(c, ops.update_site, key, {"language": "en-CA", "languages": ["fr"]})
        named({"posts": {"fr": "Articles"}, "projects": {"fr": "Projets"}})
        # A post type or a language taken away takes its names.
        call(c, ops.update_site, key, {"post_types": []})
        assert kept() == {"posts": {"fr": "Articles"}}
        with pytest.raises(Invalid, match="no post type projects"):
            named({"projects": {"fr": "Projets"}})
        call(c, ops.update_site, key, {"languages": []})
        assert kept() == {}
