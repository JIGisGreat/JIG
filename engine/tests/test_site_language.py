"""A site's Language (docs/library/sites/publishing-basics.md#language): checked, kept as BCP 47
writes it, and said by every page's html lang and the feeds; and its other languages, its pages'
and posts' translations under their prefixes (docs/library/sites/languages.md). The publish
page's browser is a stand-in."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest
from helpers import OUT, node, sock
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_spans import blog, call, layout

from jig import sites
from jig.operations import Invalid
from jig.sites import files


@pytest.mark.parametrize(
    ("given", "kept"),
    [("en-ca", "en-CA"), ("FR", "fr"), ("zh-hant-tw", "zh-Hant-TW"), ("", ""), ("pt_BR", "pt-BR")],
)
def test_a_language_is_kept_as_bcp_47_writes_it(given, kept):
    assert sites.language_of(given) == kept


def test_a_sites_language_is_each_pages_lang_and_its_feeds(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"language": "not a tag!"})
        call(c, ops.update_site, key, {"language": "fr-ca", "address": "https://blog.example"})
        assert ops.get_site(key)["language"] == "fr-CA"
        post("Bonjour", "2026-01-01", "Chats")
        text = files.page_file(folder, "/2026/bonjour/").read_text()
        assert '<html lang="fr-CA"' in text
        feed = ET.fromstring((folder / "feed.xml").read_text())
        assert feed.get("{http://www.w3.org/XML/1998/namespace}lang") == "fr-CA"
        # Changed, what's published says the new one, without drawing it again.
        drawn = len(ops.renderer.jobs)
        call(c, ops.update_site, key, {"language": "en-CA"})
        call(c, ops.spread_settled, key)
        assert '<html lang="en-CA"' in files.page_file(folder, "/2026/bonjour/").read_text()
        assert '<html lang="en-CA"' in files.page_file(folder, "/tags/chats/").read_text()
        assert len(ops.renderer.jobs) == drawn


# ── More than one language (docs/library/sites/languages.md) ─────────────────────────


def test_a_sites_other_languages_are_checked_against_what_it_has(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        with pytest.raises(Invalid, match="needs its main Language first"):
            call(c, ops.update_site, key, {"languages": ["fr"]})
        call(c, ops.update_site, key, {"language": "en-CA", "languages": "FR, pt_br fr"})
        assert ops.get_site(key)["languages"] == ["fr", "pt-BR"]
        with pytest.raises(Invalid, match="is the site's main Language"):
            call(c, ops.update_site, key, {"languages": ["en-ca"]})
        # A page of the main language under a prefix keeps that language from being added.
        home = layout(ops, "page", "De", "Pages")
        call(c, ops.publish_page, key, home, "/de/")
        with pytest.raises(Invalid, match="a site's de pages are under /de/"):
            call(c, ops.update_site, key, {"languages": ["fr", "de"]})
        # And a main-language page can't go under another's prefix.
        with pytest.raises(Invalid, match="is under /fr/"):
            call(c, ops.publish_page, key, home, "/fr/x/")


def test_a_pages_translation_is_a_copy_under_its_languages_prefix(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _ = blog(c)
        call(c, ops.update_site, key, {"language": "en-CA", "languages": ["fr"]})
        home = layout(ops, "page", "Home", "Pages")
        about = layout(ops, "page", "About", "Pages", "Breadcrumbs")
        call(c, ops.publish_page, key, home, "/")
        call(c, ops.publish_page, key, about, "/about/")
        team = layout(ops, "page", "Team", "Breadcrumbs")
        call(c, ops.publish_page, key, team, "/team/")
        call(c, ops.set_page_parent, key, team, about)

        made = call(c, ops.new_translation, key, about, "fr")
        assert (made["address"], made["language"], made["of"]) == (
            "/fr/about/",
            "fr",
            f"page:{about}",
        )
        w = ops.layouts.get(made["layout"])
        assert w.name == "About (fr)" and [p.name for p in w.parameters] == ["Pages", "Breadcrumbs"]
        with pytest.raises(Invalid, match="has a translation in fr already"):
            call(c, ops.new_translation, key, about, "fr")
        with pytest.raises(Invalid, match="is in en-CA already"):
            call(c, ops.new_translation, key, about, "en-CA")
        with pytest.raises(Invalid, match="isn't in de"):
            call(c, ops.new_translation, key, about, "de")
        # A subpage's is under its parent's translation there; a home's is the language's home.
        fr_team = call(c, ops.new_translation, key, team, "fr")
        assert fr_team["address"] == "/fr/about/team/"
        assert ops.sites.get(key).parents[fr_team["layout"]] == made["layout"]
        fr_home = call(c, ops.new_translation, key, f"page:{home}", "fr")
        assert fr_home["address"] == "/fr/"
        # Published at an address given without its prefix, it's under it, and says so.
        done = call(c, ops.publish_page, key, made["layout"], "/about/")
        assert done["address"] == "/fr/about/"
        call(c, ops.publish_page, key, fr_home["layout"], "/fr/")
        call(c, ops.publish_page, key, fr_team["layout"], "/fr/about/team/")
        call(c, ops.spread_settled, key)
        text = files.page_file(folder, "/fr/about/").read_text()
        assert '<html lang="fr"' in text and "<title>About (fr) · Blog</title>" in text
        assert "<title>Blog</title>" in files.page_file(folder, "/fr/").read_text()
        assert '<html lang="en-CA"' in files.page_file(folder, "/about/").read_text()
        # Each language's menu and breadcrumbs are its own pages.
        s = ops.sites.get(key)
        menu = [i["address"] for i in s.page("/fr/").values["pages"]]
        assert menu == ["/fr/about/", "/fr/"]
        assert [i["address"] for i in s.page("/").values["pages"]] == ["/about/", "/"]
        crumbs = [i["label"] for i in s.page("/fr/about/team/").values["breadcrumbs"]]
        assert crumbs == ["Home (fr)", "About (fr)", "Team (fr)"]
        # A Menu names the originals, and each language shows its own versions of them.
        call(c, ops.update_site, key, {"menu": [f"page:{about}", f"page:{home}"]})
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert [i["address"] for i in s.page("/fr/").values["pages"]] == ["/fr/about/", "/fr/"]
        # Its language can't change while it's published; a language with pages stays.
        with pytest.raises(Invalid, match="unpublish it first"):
            call(c, ops.set_translation, key, made["layout"], "", "")
        with pytest.raises(Invalid, match="fr has a published page"):
            call(c, ops.update_site, key, {"languages": []})
        with pytest.raises(Invalid, match="can't change while a page is published in another"):
            call(c, ops.update_site, key, {"language": "en-GB"})
        with pytest.raises(Invalid, match="a Page's parent is in its own"):
            call(c, ops.set_page_parent, key, fr_team["layout"], about)


def test_an_original_deleted_or_unpublished_leaves_its_translations(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _ = blog(c)
        call(c, ops.update_site, key, {"language": "en", "languages": ["fr", "de"]})
        about = layout(ops, "page", "About")
        call(c, ops.publish_page, key, about, "/about/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        call(c, ops.publish_page, key, fr, "/fr/about/")
        call(c, ops.unpublish_page, key, "/about/")
        assert ops.sites.get(key).page("/fr/about/") is not None
        ops.delete_layout(about)
        # Still one group: another translation joins the French one, of the original gone.
        de = call(c, ops.new_translation, key, fr, "de")
        assert de["of"] == f"page:{about}" and de["address"] == "/de/about/"
        with pytest.raises(Invalid, match="has a translation in fr already"):
            call(c, ops.new_translation, key, de["layout"], "fr")
        # Made the original with no other, the French page is one of its own.
        call(c, ops.unpublish_page, key, "/fr/about/")
        done = call(c, ops.set_translation, key, fr, "de", "")
        assert done["address"] == "/de/about-2/"
        assert ops.sites.get(key).translations[f"page:{fr}"].of == ""


def test_a_posts_translation_is_a_record_listed_with_its_languages_posts(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        call(
            c,
            ops.update_site,
            key,
            {"language": "en", "languages": ["fr"], "address": "https://b.example"},
        )
        one = post("Hello", "2026-01-01", "Cats")
        post("Two", "2026-02-01", "Cats")
        made = call(c, ops.new_translation, key, one, "fr")
        assert made["address"] == "/fr/2026/hello/" and made["target"] == f"post:{made['post']}"
        r = call(c, ops.get_record, made["post"])
        assert (r["title"], r["status"], r.get("date")) == ("Hello", "draft", None)
        call(c, ops.update_record, made["post"], {"title": "Bonjour", "date": "2026-01-02"})
        done = call(c, ops.publish_post, key, made["post"])
        assert done["address"] == "/fr/2026/hello/" and done["language"] == "fr"
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        # A French post's lists are French posts; an English one's English.
        assert s.page("/fr/2026/hello/").values["latest"][0]["title"] == "Bonjour"
        assert [i["title"] for i in s.page("/fr/2026/hello/").values["latest"]] == ["Bonjour"]
        assert [i["title"] for i in s.page("/2026/two/").values["latest"]] == ["Two", "Hello"]
        assert "Bonjour" not in (folder / "feed.xml").read_text()
        assert '<html lang="fr"' in files.page_file(folder, "/fr/2026/hello/").read_text()
        # One with no address of its own is given its language's under the prefix.
        other = post("Three", "2026-03-01")
        de = call(c, ops.new_translation, key, f"post:{other}", "fr")
        call(c, ops.update_record, de["post"], {"address": None, "title": "Trois"})
        assert call(c, ops.publish_post, key, de["post"])["address"].startswith("/fr/")
        with pytest.raises(Invalid, match="is under /fr/"):
            call(c, ops.move_post, key, other, "/fr/elsewhere/")


def test_an_older_site_reads_in_one_language_and_the_nodes_translate(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        s = ops.sites.get(key)
        assert (s.version, s.languages, s.translations) == (5, [], {})
        call(c, ops.update_site, key, {"language": "en", "languages": ["fr"]})
        about = call(c, ops.new_page, key, "About", "/about/")["layout"]
        made = node(
            "n", "sites.new_translation", values={"site": key, "of": about, "language": "fr"}
        )
        root = grp(
            [made, OUT], [hlink("n", "address", "out", "r")], outputs=[sock("r", "string", "R")]
        )
        done = run(c, doc("translate", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]
        assert [d.address for d in ops.sites.get(key).drafts][-1] == "/fr/about/"
