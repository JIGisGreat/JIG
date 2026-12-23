"""JIG's own docs (docs/editors/docs.md#the-docs): the doc set, its map, a page or a section by
the endpoints and the nodes."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_agents import client
from test_projects import one_node

from jig import doc_set, version
from jig.doc_set import DocSet, link_target

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(name="small_set")
def small_doc_set(tmp_path) -> DocSet:
    """A set of three pages: a map with two groups, a page with repeated headings and code,
    and one the map leaves out."""
    (tmp_path / "docs" / "sample").mkdir(parents=True)
    (tmp_path / "install").mkdir()
    (tmp_path / "install" / "README.md").write_text("# Setting up\n\nFirst.\n")
    (tmp_path / "docs" / "README.md").write_text(
        "# The map\n\n| Document | Covers | Status |\n|---|---|---|\n"
        "| **Graph** | | |\n"
        "| [sample/page.md](sample/page.md) | The `document` and [types](sample/page.md#types) "
        "| Implemented |\n"
    )
    (tmp_path / "docs" / "sample" / "page.md").write_text(
        "# Graph model\n\nSee [groups](groups.md#linked-workflows), [types](#types) and "
        "[the checklist](../../scripts/CHECKLIST.md), but not `[code](here.md)`.\n\n"
        "## Types\n\nOne.\n\n### Save & Load\n\nTwo.\n\n```md\n## Not a heading\n```\n\n"
        "## Types\n\nAgain.\n"
    )
    (tmp_path / "docs" / "sample" / "groups.md").write_text("# Groups\n\n## Linked workflows\n")
    return DocSet(tmp_path)


def test_headings_have_githubs_anchors_and_links_are_paths_in_the_set(small_set):
    page = small_set.page("docs/sample/page.md")
    assert page.title == "Graph model"
    assert [(h.depth, h.anchor) for h in page.headings] == [
        (1, "graph-model"),
        (2, "types"),
        (3, "save--load"),
        (2, "types-1"),
    ]
    assert page.lines[2] == (
        "See [groups](docs/sample/groups.md#linked-workflows), [types](docs/sample/page.md#types)"
        " and [the checklist](scripts/CHECKLIST.md), but not `[code](here.md)`."
    )


def test_links_outside_the_set_and_the_web_are_left_as_they_are():
    page = "docs/editors/chat.md"
    assert link_target("https://blender.org", page) == "https://blender.org"
    assert link_target("/mnt/photos/trip.jpg", page) == "/mnt/photos/trip.jpg"
    assert link_target("../../../outside.md", page) == "../../../outside.md"
    assert link_target("../../scripts/perf/", page) == "scripts/perf/"


def test_the_map_groups_every_page_once(small_set):
    groups = small_set.groups()
    assert [g["name"] for g in groups] == ["", "Graph"]
    assert [p["path"] for p in groups[0]["pages"]] == [
        "docs/README.md",
        "install/README.md",
        "docs/sample/groups.md",
    ]
    model = groups[1]["pages"][0]
    assert model == {
        "path": "docs/sample/page.md",
        "title": "Graph model",
        "covers": "The document and types",
        "status": "Implemented",
        "overview": "",
    }


def test_a_folder_is_its_overview_and_its_pages_come_under_it(tmp_path):
    """A long page made a folder (docs/CLAUDE.md#a-page-or-a-folder): its README is the folder's
    page and the overview its pages come under, one the map leaves out after the rest."""
    window = tmp_path / "docs" / "editors" / "window"
    window.mkdir(parents=True)
    (tmp_path / "docs" / "README.md").write_text(
        "# The map\n\n| Document | Covers | Status |\n|---|---|---|\n| **Editors** | | |\n"
        "| [editors/window/](editors/window/README.md) | The window | Implemented |\n"
        "| [editors/window/areas.md](editors/window/areas.md) | Areas | Implemented |\n"
        "| [editors/chat.md](editors/chat.md) | Chat | Implemented |\n"
    )
    (window / "README.md").write_text("# The window\n")
    (window / "areas.md").write_text("# Areas\n")
    (window / "tray.md").write_text("# The tray\n")
    (tmp_path / "docs" / "editors" / "chat.md").write_text("# Chat\n")
    docs = DocSet(tmp_path)

    assert docs.find("editors/window") == "docs/editors/window/README.md"
    assert docs.find("docs/editors/window/#areas") == "docs/editors/window/README.md"
    assert docs.find("docs") is None
    # A page that became a folder: its old names open the overview, an anchor dropped.
    for old in ("docs/editors/window.md", "editors/window.md", "editors/window.md#areas"):
        assert docs.find(old) == "docs/editors/window/README.md"
    assert docs.find("docs/editors/missing.md") is None
    assert docs.overview("docs/editors/window/areas.md") == "docs/editors/window/README.md"
    assert docs.overview("docs/editors/window/README.md") == ""
    assert docs.overview("docs/editors/chat.md") == ""

    editors = docs.groups()[-1]["pages"]
    assert [(p["path"], p["overview"]) for p in editors] == [
        ("docs/editors/window/README.md", ""),
        ("docs/editors/window/areas.md", "docs/editors/window/README.md"),
        ("docs/editors/window/tray.md", "docs/editors/window/README.md"),
        ("docs/editors/chat.md", ""),
    ]


def test_a_readme_sorts_before_its_unlisted_pages_whatever_their_names(tmp_path):
    folder = tmp_path / "docs" / "editors" / "window"
    folder.mkdir(parents=True)
    (tmp_path / "docs" / "README.md").write_text(
        "# The map\n\n| Document | Covers | Status |\n|---|---|---|\n| **Editors** | | |\n"
        "| [editors/window/](editors/window/README.md) | The window | Implemented |\n"
    )
    (folder / "README.md").write_text("# The window\n")
    (folder / "API.md").write_text("# API\n")
    (folder / "01-intro.md").write_text("# Intro\n")
    # A folder whose README the map doesn't list, but whose own overview it does.
    (tmp_path / "docs" / "editors" / "README.md").write_text("# Editors\n")
    docs = DocSet(tmp_path)

    pages = [(p["path"], p["overview"]) for p in docs.groups()[-1]["pages"]]
    assert pages[0][0] == "docs/editors/window/README.md"
    unlisted = {"docs/editors/window/API.md", "docs/editors/window/01-intro.md"}
    assert {p for p, _ in pages[1:3]} == unlisted
    assert all(o == "docs/editors/window/README.md" for _, o in pages[1:3])
    assert all(not p["path"].startswith("docs/editors/window") for p in docs.groups()[0]["pages"])


def test_a_page_is_named_as_the_docs_and_code_name_it_and_never_outside_the_set(small_set):
    assert small_set.find("sample/page") == "docs/sample/page.md"
    assert small_set.find("docs/sample/page.md#types") == "docs/sample/page.md"
    assert small_set.find("../docs/sample/page.md") is None
    with pytest.raises(KeyError):
        small_set.page("docs/../install/README.md")
    with pytest.raises(KeyError):
        small_set.page("docs/sample/missing.md")


def test_a_page_is_read_again_once_it_changes(small_set):
    file = small_set.root / "docs" / "sample" / "groups.md"
    assert small_set.page("docs/sample/groups.md").title == "Groups"
    file.write_text("# Groups and instances\n")
    assert small_set.page("docs/sample/groups.md").title == "Groups and instances"


def test_the_docs_are_the_repositorys_else_the_packages(monkeypatch, tmp_path):
    assert doc_set.where() == REPO
    monkeypatch.setattr(version, "REPO", tmp_path)
    assert doc_set.where() == version.PACKAGED / "manual"


def test_jigs_docs_are_mapped_and_read_by_the_endpoints(tmp_path):
    with client(tmp_path) as c:
        groups = c.get("/api/docs/map").json()["groups"]
        paths = [p["path"] for g in groups for p in g["pages"]]
        assert paths[:3] == ["docs/README.md", "install/README.md", "install/native.md"]
        assert len(paths) == len(set(paths))
        pages = {p.relative_to(REPO).as_posix() for p in (REPO / "docs").rglob("*.md")}
        assert pages - {"docs/CLAUDE.md"} <= set(paths)
        assert "docs/CLAUDE.md" not in paths

        overview = c.get("/api/docs/page", params={"path": "editors/window"}).json()
        assert overview["page"] == "docs/editors/window/README.md"
        assert overview["title"] == "The window"
        folder = "docs/editors/window/"
        window = [p for g in groups for p in g["pages"] if p["path"].startswith(folder)]
        assert window[0]["path"] == "docs/editors/window/README.md"
        assert {p["overview"] for p in window[1:]} == {"docs/editors/window/README.md"}

        page = c.get("/api/docs/page", params={"path": "editors/window/workspaces"}).json()
        assert page["title"] == "Workspaces and areas"
        assert page["heading"] == ""
        assert {"depth": 2, "text": "Areas", "anchor": "areas"} in page["headings"]

        part = c.get(
            "/api/docs/page", params={"path": "docs/editors/window/workspaces.md#areas"}
        ).json()
        assert part["heading"] == "areas"
        assert part["text"].startswith("## Areas\n")
        # To the next heading as high: its own subsections, and the page ends there.
        assert "### Full screen" in part["text"]
        assert "## Workspaces" not in part["text"]
        assert part["headings"][0]["anchor"] == "areas"

        by_words = c.get(
            "/api/docs/page", params={"path": "editors/window/workspaces", "heading": "AREAS"}
        ).json()
        assert by_words["text"] == part["text"]

        # Without subsections, a section's own text, and the page's headings to choose the next.
        own = c.get(
            "/api/docs/page",
            params={"path": "editors/window/workspaces#areas", "subsections": "false"},
        ).json()
        assert own["text"].startswith("## Areas\n")
        assert "### " not in own["text"]
        assert own["headings"] == page["headings"]
        opening = c.get(
            "/api/docs/page",
            params={"path": "editors/window/workspaces", "subsections": "false"},
        ).json()
        assert opening["text"].startswith("# Workspaces and areas\n")
        assert "\n## " not in opening["text"]
        assert opening["heading"] == ""
        assert opening["headings"] == page["headings"]

        assert c.get("/api/docs/page").json()["page"] == "docs/README.md"
        missing = c.get("/api/docs/page", params={"path": "../engine/pyproject.toml"})
        assert missing.status_code == 404
        no_heading = c.get(
            "/api/docs/page", params={"path": "editors/window/workspaces", "heading": "x"}
        )
        assert no_heading.status_code == 404


def test_agents_list_and_read_the_docs_with_nodes(tmp_path):
    with client(tmp_path) as c:
        count = one_node(c, "docs.list", {}, "count", "int")
        assert isinstance(count, int)
        assert count >= 70
        values = {"page": "docs/graph/groups.md#linked-workflows"}
        text = one_node(c, "docs.read", values, "text", "string")
        assert isinstance(text, str)
        assert text.startswith("## Linked workflows\n")
        values = {"page": "graph/groups", "heading": "Linked workflows"}
        assert one_node(c, "docs.read", values, "path", "string") == "docs/graph/groups.md"


def test_the_jig_docs_skill_lends_search_and_read(tmp_path, monkeypatch):
    """The shipped JIG Docs skill (docs/ai/skills/features.md#the-jig-docs-skill): loading it lends
    Search Docs and Read Doc, which answer from the docs, and JIG's Assistant has it."""
    from test_agents import Model, call, make_agent, replied, say, send, wait_run

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(
        monkeypatch,
        call("load_skill", name="JIG Docs"),
        call("search_docs", query="linked workflows", by="words"),
        call("read_doc", page="docs/graph/groups.md", heading="linked-workflows"),
        say("Link it with its key."),
    )
    with client(tmp_path) as c:
        skill = c.get("/api/skills/jig-docs").json()
        assert skill["tools"] == [
            {"kind": "node", "ref": "docs.search"},
            {"kind": "node", "ref": "docs.read", "set": {"subsections": False}},
        ]
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:jig-docs" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:jig-docs"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "How do I use a workflow inside another?")["run"]
        wait_run(c, run)
        last = replied(c, chat["id"], run)["messages_list"][-1]
        assert last["content"] == "Link it with its key."
    assert "JIG Docs" in model.sent(0)[0]["content"]
    assert model.tools(0) == ["load_skill"]
    assert {"search_docs", "read_doc"} <= set(model.tools(1))
    *_, found, read = (m for m in model.sent(3) if m["role"] == "tool")
    assert "docs/graph/groups.md" in found["content"]
    assert "## Linked workflows" in read["content"]
    # Lent with Subsections set off: one section at a time, so a model can't ask for a page whole.
    tools = model.requests[1]["tools"]
    (read_tool,) = (t["function"] for t in tools if t["function"]["name"] == "read_doc")
    assert "subsections" not in read_tool["parameters"]["properties"]
