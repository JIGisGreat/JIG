"""A translation group kept sound (docs/library/sites/languages.md#translations): what's deleted
leaves it, Set Translation keeps a language to one member and a Page under its own language, and
every address stays under its own language's prefix."""

from __future__ import annotations

from functools import partial

import pytest
from test_agents import client
from test_site_language_published import bilingual
from test_spans import blog, call, layout

from jig.operations import Invalid
from jig.sites import files


def draft(c, ops, key: str, title: str, *tags: str) -> str:
    """A post not yet published."""
    made = {"title": title, "date": "2026-01-01", "tags": list(tags)}
    return call(c, ops.create_record, ops.sites.get(key).posts, made)["id"]


def head(folder, at: str) -> str:
    return files.page_file(folder, at).read_text()


def test_a_deleted_translation_leaves_its_group_to_its_replacement(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = bilingual(c)
        one = post("Hello", "2026-01-01")
        made = call(c, ops.new_translation, key, one, "fr")
        call(c, ops.delete_record, made["post"])
        assert ops.sites.get(key).translations == {}

        again = call(c, ops.new_translation, key, one, "fr")
        call(c, ops.publish_post, key, again["post"])
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        at = next(p.address for p in s.pages if p.post == one)
        assert 'hreflang="fr"' in head(folder, at)


def test_a_deleted_page_leaves_its_group_and_an_original_keeps_it(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.set_page_site, about, key, "/about/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        target = f"page:{fr}"
        call(c, ops.delete_layout, fr)
        call(c, ops.renames_settled)
        # Its draft is still at /fr/about/, so it keeps its language, out of the group.
        assert ops.sites.get(key).translations[target].model_dump() == {"language": "fr", "of": ""}
        other = call(c, ops.new_translation, key, about, "fr")["layout"]
        call(c, ops.delete_layout, about)
        call(c, ops.renames_settled)
        kept = ops.sites.get(key).translations[f"page:{other}"]
        assert kept.of == f"page:{about}"


def test_an_original_cant_take_a_language_its_group_has(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.set_page_site, about, key, "/about/")
        call(c, ops.new_translation, key, about, "fr")
        with pytest.raises(Invalid, match="has a translation in fr already"):
            call(c, ops.set_translation, key, about, "fr", "")


def test_set_translation_keeps_a_drafts_parent_in_its_language(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        top = layout(ops, "page", "Top")
        call(c, ops.set_page_site, top, key, "/top/")
        top_key = top
        kid = call(c, ops.new_page, key, "Kid", "", top)["layout"]
        kid_key = kid
        call(c, ops.set_translation, key, kid, "fr", "")
        assert kid_key not in ops.sites.get(key).parents

        call(c, ops.set_translation, key, kid, "", "")
        call(c, ops.set_page_parent, key, kid, top)
        fr_top = call(c, ops.new_translation, key, top, "fr")["layout"]
        assert ops.sites.get(key).parents[kid_key] == top_key
        call(c, ops.set_translation, key, kid, "fr", "")
        assert ops.sites.get(key).parents[kid_key] == fr_top


def test_linking_published_pages_says_their_heads_again(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.publish_page, key, about, "/about/")
        apart = layout(ops, "page", "A propos")
        call(c, ops.set_page_site, apart, key, "/a-propos/")
        call(c, ops.set_translation, key, apart, "fr", "")
        call(c, ops.publish_page, key, apart, "/fr/a-propos/")
        call(c, ops.spread_settled, key)
        assert 'hreflang="fr"' not in head(folder, "/about/")

        call(c, ops.set_translation, key, apart, "fr", about)
        call(c, ops.spread_settled, key)
        assert 'hreflang="fr"' in head(folder, "/about/")
        call(c, ops.set_translation, key, apart, "fr", "")
        call(c, ops.spread_settled, key)
        assert 'hreflang="fr"' not in head(folder, "/about/")


def test_post_and_index_addresses_cant_be_under_a_languages_prefix(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = bilingual(c)
        for changes in (
            {"post_address": "/fr/{year}/{slug}/"},
            {"index_address": "/FR/all/"},
            {"post_types": [{"name": "Projects", "address": "/fr/p/{slug}/"}]},
            {"post_types": [{"name": "Projects", "index_address": "/fr/p/"}]},
        ):
            with pytest.raises(Invalid, match="is under /fr/"):
                call(c, ops.update_site, key, changes)
        call(c, ops.update_site, key, {"post_address": "/de/{slug}/"})
        with pytest.raises(Invalid, match="is under /de/"):
            call(c, ops.update_site, key, {"languages": ["fr", "de"]})

        call(c, ops.update_site, key, {"post_address": "/{slug}/"})
        one = post("fr", "2026-01-01")
        s = ops.sites.get(key)
        assert next(p.address for p in s.pages if p.post == one) == "/fr-2/"


def test_a_translation_takes_every_languages_prefix_off(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        call(c, ops.update_site, key, {"languages": ["fr", "de", "pt"]})
        about = layout(ops, "page", "About")
        call(c, ops.set_page_site, about, key, "/x/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        call(c, ops.set_page_site, fr, key, "/fr/de/x/")
        assert call(c, ops.new_translation, key, fr, "pt")["address"] == "/pt/x/"


def test_removing_a_language_leaves_one_main_page_to_a_group(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        first = draft(c, ops, key, "Bonjour")
        call(c, ops.set_translation, key, first, "fr", "")
        call(c, ops.new_translation, key, first, "en-CA")
        call(c, ops.update_site, key, {"languages": []})
        assert ops.sites.get(key).translations == {}


def test_moving_a_french_tag_page_says_its_address_is_its_tags(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        tag_page = layout(ops, "web_template", "Tag", "Tag", "Posts")
        call(c, ops.update_site, key, {"tag_template": tag_page})
        one = draft(c, ops, key, "Bonjour", "chats")
        call(c, ops.set_translation, key, one, "fr", "")
        call(c, ops.publish_post, key, one)
        call(c, ops.spread_settled, key)
        with pytest.raises(Invalid, match="tag's"):
            call(c, ops.move_page, key, "/fr/tags/chats/", "/chats/")


def test_each_page_and_draft_is_said_to_be_in_its_language(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        about = layout(ops, "page", "About")
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.new_translation, key, about, "fr")
        got = ops.get_site(key)
        assert [p["language"] for p in got["pages"]] == ["en-CA"]
        assert [d["language"] for d in got["drafts"]] == ["fr"]


def test_a_posts_translation_made_again_with_its_id_is_linked_again(tmp_path):
    """What New Translation's redo does."""
    with client(tmp_path) as c:
        ops, key, _, post = bilingual(c)
        one = post("Hello", "2026-01-01")
        made = call(c, ops.new_translation, key, one, "fr")
        was = call(c, ops.delete_record, made["post"])
        fields = {k: v for k, v in was.items() if k != "id" and not k.startswith("$")}
        table = was["id"].split(":", 1)[0]
        call(c, partial(ops.create_record, table, fields, rid=was["id"]))
        again = call(c, ops.set_translation, key, made["target"], "fr", made["of"])
        assert again["address"] == made["address"]
        got = ops.sites.get(key).translations[made["target"]]
        assert (got.language, got.of) == ("fr", made["of"])


def test_a_new_page_under_a_languages_prefix_is_in_that_language(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        call(c, ops.update_site, key, {"language": "en-CA", "languages": ["fr"]})
        made = call(c, ops.new_page, key, "Salut", "/fr/salut/")
        assert made["address"] == "/fr/salut/"
        assert ops.get_site(key)["drafts"][-1]["language"] == "fr"
        # Taken out and given back at its address (New Page's redo), it's French again.
        call(c, ops.set_page_site, made["layout"], "", "")
        call(c, ops.set_page_site, made["layout"], key, made["address"])
        assert ops.get_site(key)["drafts"][-1]["language"] == "fr"
        # A Page that's in the site already keeps its language.
        home = call(c, ops.new_page, key, "About", "/about/")
        with pytest.raises(Invalid, match="is under /fr/"):
            call(c, ops.set_page_site, home["layout"], key, "/fr/about/")


def test_a_translation_is_named_from_its_groups_original(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        call(c, ops.update_site, key, {"language": "en-CA", "languages": ["fr", "de"]})
        about = layout(ops, "page", "About", "Pages")
        call(c, ops.set_page_site, about, key, "/about/")
        french = call(c, ops.new_translation, key, about, "fr")["layout"]
        german = call(c, ops.new_translation, key, french, "de")["layout"]
        assert ops.layouts.get(german).name == "About (de)"
        # A refusal names the page by its title.
        with pytest.raises(Invalid, match="has a translation in fr already: “About \\(fr\\)”"):
            call(c, ops.new_translation, key, german, "fr")
        with pytest.raises(Invalid, match="The original, “About”, is in en-CA"):
            call(c, ops.set_translation, key, french, "en-CA", about)


def test_a_translations_suffix_follows_its_language_while_it_is_the_one_given(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        call(c, ops.update_site, key, {"languages": ["fr", "de"]})
        about = layout(ops, "page", "About")
        call(c, ops.set_page_site, about, key, "/about/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]

        def name() -> str:
            return ops.layouts.get(fr).name

        assert name() == "About (fr)"
        call(c, ops.set_translation, key, fr, "de", about)
        assert name() == "About (de)"
        # Made a page of its own as its language changes, too.
        call(c, ops.set_translation, key, fr, "fr", "")
        assert name() == "About (fr)"
        call(c, ops.update_layout, fr, {"name": "À propos"})
        call(c, ops.set_translation, key, fr, "de", about)
        assert name() == "À propos"


def test_a_translation_moved_to_another_site_loses_its_languages_ending(tmp_path):
    # QA-11: it's a page of its own there, in the main language.
    with client(tmp_path) as c:
        ops, key, _, _ = bilingual(c)
        other = call(c, ops.create_site, {"name": "Other"})["key"]
        about = layout(ops, "page", "About")
        call(c, ops.set_page_site, about, key, "/about/")
        fr = call(c, ops.new_translation, key, about, "fr")["layout"]
        done = call(c, ops.set_page_site, fr, other, "")
        assert ops.layouts.get(fr).name == "About" and done["renamed_from"] == "About (fr)"
        assert done["address"] == "/about/"
        # One named since keeps its name.
        two = call(c, ops.new_translation, key, about, "fr")["layout"]
        call(c, ops.update_layout, two, {"name": "À propos"})
        done = call(c, ops.set_page_site, two, other, "")
        assert ops.layouts.get(two).name == "À propos" and "renamed_from" not in done
