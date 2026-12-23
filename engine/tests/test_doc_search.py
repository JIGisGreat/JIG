"""JIG's docs searched (docs/editors/docs.md#search): sections found by words, pages embedded
while nothing runs and made again when they change, found by meaning, and Search Docs."""

from __future__ import annotations

from helpers import state
from test_agents import Model, client
from test_branches import on_loop
from test_chat_chunks import default_embedding, embedder
from test_docs import small_doc_set  # noqa: F401  (the `small_set` fixture)
from test_projects import make, one_node

from jig import doc_set
from jig.operations.chat_chunks import ChatChunkOps
from jig.operations.doc_search import DocSearchOps

# As the engine has it: conftest.py holds it in every test.
EMBED_DOCS = DocSearchOps._embed_docs


async def held(self) -> None:
    """The embedding loop, doing nothing."""


def docs_query(c, text: str, **variables):
    return on_loop(c, state(c).ops.doc_chunks._run, text, variables)


def embed_all(c) -> None:
    """Embed every page due, as the loop does while nothing runs."""
    ops = state(c).ops
    ops.look_at_docs()
    while on_loop(c, ops._embed_docs):
        pass


def test_a_page_is_cut_into_sections_each_headings_own_text(small_set):
    page = small_set.page("docs/sample/page.md")
    got = [(s.anchor, s.name, s.text) for s in page.sections()]
    assert [g[:2] for g in got] == [
        ("graph-model", "Graph model"),
        ("types", "Types"),
        ("save--load", "Save & Load"),
        ("types-1", "Types"),
    ]
    # A heading's own text, not that under the next, and a fence's heading isn't one.
    assert got[1][2] == "One."
    assert got[2][2] == "Two.\n\n```md\n## Not a heading\n```"


def test_sections_are_found_by_words_best_first(tmp_path, small_set, monkeypatch):
    monkeypatch.setattr(doc_set, "JIG", small_set)
    with client(tmp_path) as c:
        found = c.get("/api/docs/search", params={"query": "TYPES"}).json()["found"]
        # In the heading first, then the text; every word must be there.
        assert [f["id"] for f in found[:2]] == [
            "docs/sample/page.md#types",
            "docs/sample/page.md#types-1",
        ]
        first = found[0]
        assert first["page"] == "docs/sample/page.md" and first["title"] == "Graph model"
        assert first["heading"] == "types" and first["name"] == "Types"
        assert first["text"] == "One." and first["distance"] is None
        both = c.get("/api/docs/search", params={"query": "types again"}).json()["found"]
        assert [f["id"] for f in both] == ["docs/sample/page.md#types-1"]
        limited = c.get("/api/docs/search", params={"query": "types", "limit": 1}).json()
        assert len(limited["found"]) == 1
        assert c.get("/api/docs/search", params={"query": " "}).json() == {"found": []}
        # Stop words are left out (Q-30h): "the" says nothing, and would be found in "Themes".
        the = c.get("/api/docs/search", params={"query": "the types again?"}).json()["found"]
        assert [f["id"] for f in the] == ["docs/sample/page.md#types-1"]
        assert c.get("/api/docs/search", params={"query": "the"}).json() == {"found": []}
        wrong = c.get("/api/docs/search", params={"query": "x", "by": "colour"})
        assert wrong.status_code == 400


def test_pages_are_embedded_while_idle_and_again_when_they_change(tmp_path, small_set, monkeypatch):
    monkeypatch.setattr(doc_set, "JIG", small_set)
    # The loop held, so what's embedded is what the test embeds.
    monkeypatch.setattr(ChatChunkOps, "embed_chats", held)
    monkeypatch.setattr(DocSearchOps, "_embed_docs", EMBED_DOCS)
    embedded = embedder(Model(monkeypatch), monkeypatch)
    with client(tmp_path) as c:
        # Nothing before there's a model: JIG's own isn't downloaded for this.
        embed_all(c)
        assert not docs_query(c, "SELECT * FROM doc_chunk")
        default_embedding(c, "ollama:embedder")
        embed_all(c)
        pages = docs_query(c, "SELECT path, model FROM doc_page ORDER BY path")
        assert [p["path"] for p in pages] == sorted(small_set.paths())
        assert {p["model"] for p in pages} == {"ollama:embedder"}
        chunks = docs_query(c, "SELECT * FROM doc_chunk WHERE page = 'docs/sample/page.md'")
        assert sorted((ch["at"], ch["n"]) for ch in chunks) == [
            ("graph-model", 0),
            ("save--load", 0),
            ("types", 0),
            ("types-1", 0),
        ]
        assert all(len(ch["v3"]) == 3 for ch in chunks)
        # Each chunk is embedded under its page's title and heading.
        assert "Graph model › Types\n\nOne." in embedded

        # Unchanged pages aren't embedded again; a changed one is, and one gone is forgotten.
        embedded.clear()
        embed_all(c)
        assert embedded == []
        root = small_set.root
        (root / "docs" / "sample" / "groups.md").write_text("# Groups\n\nInstances now.\n")
        (root / "install" / "README.md").unlink()
        embed_all(c)
        assert embedded == ["Groups\n\nInstances now."]
        paths = docs_query(c, "SELECT VALUE path FROM doc_page")
        assert "install/README.md" not in paths
        assert not docs_query(c, "SELECT * FROM doc_chunk WHERE page = 'install/README.md'")

        # Another model embeds them all again, its chunks in place of the other's.
        default_embedding(c, "ollama:other")
        embed_all(c)
        models = docs_query(c, "SELECT VALUE model FROM doc_chunk")
        assert set(models) == {"ollama:other"}

        # Found by meaning, each with its distance, and by both.
        params = {"query": "Instances now.", "by": "meaning"}
        meant = c.get("/api/docs/search", params=params).json()["found"]
        assert meant and all(isinstance(f["distance"], float) for f in meant)
        assert {f["page"] for f in meant} <= set(small_set.paths())
        params = {"query": "types", "by": "both", "limit": 10}
        both = c.get("/api/docs/search", params=params).json()["found"]
        assert {"docs/sample/page.md#types", "docs/sample/page.md#types-1"} <= {
            f["id"] for f in both
        }
        nearest = min(f["distance"] for f in meant)
        within = {"query": "Instances now.", "by": "meaning", "within": nearest, "limit": 10}
        close = c.get("/api/docs/search", params=within).json()["found"]
        assert close and all(f["distance"] <= nearest for f in close) and len(close) < len(meant)


def test_agents_search_the_docs_with_a_node(tmp_path):
    with client(tmp_path) as c:
        values = {"query": "linked workflows", "by": "words"}
        found = one_node(c, "docs.search", values, "found", "json")
        assert isinstance(found, list)
        assert found[0]["id"] == "docs/graph/groups.md#linked-workflows"
        assert "lib:" in found[0]["text"]
        # An agent asked for a workflow that remembers finds the State zone (F31e).
        values = {"query": "keep a value between runs", "by": "words"}
        found = one_node(c, "docs.search", values, "found", "json")
        assert isinstance(found, list)
        # Among the first three: the geometry page's "The value" heading now ranks first.
        assert "docs/graph/zones/kinds.md#state" in [f["id"] for f in found[:3]]
        assert "logic.state_input" in docs_read(c, "docs/graph/zones/kinds.md#zones")


def docs_read(c, page: str) -> str:
    text = one_node(c, "docs.read", {"page": page}, "text", "string")
    assert isinstance(text, str)
    return text


def test_pages_are_a_kind_find_anything_finds_in_every_project(tmp_path, small_set, monkeypatch):
    monkeypatch.setattr(doc_set, "JIG", small_set)
    with client(tmp_path) as c:
        here = {"x-jig-project": make(c, name="Orchard")["key"]}
        # By its title, and by what the map says it covers, whatever the window's project.
        for q in ("graph model", "document types"):
            got = c.get("/api/search", params={"q": q, "kinds": "doc"}, headers=here).json()
            assert [r["key"] for r in got["results"]] == ["doc:docs/sample/page.md"]
        page = got["results"][0]
        assert page["kind"] == "doc" and page["id"] == "docs/sample/page.md"
        assert page["name"] == "Graph model" and page["description"] == "The document and types"


def test_the_editors_stop_words_are_the_engines():
    # `doc-search.ts` centres a snippet by hand-kept twin of STOP_WORDS.
    import re
    from pathlib import Path

    from jig.operations.doc_search import STOP_WORDS

    ts = (Path(__file__).parents[2] / "src/lib/editors/docs/doc-search.ts").read_text()
    words = re.search(r"STOP_WORDS = new Set\(\s*'([^']*)'", ts)
    assert words and set(words.group(1).split()) == set(STOP_WORDS)
