"""A site's Language (docs/library/sites/publishing-basics.md#language): checked, kept as BCP 47
writes it, and said by every page's html lang and the feeds. The publish page's browser is a
stand-in."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest
from test_agents import client
from test_spans import blog, call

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
