"""The search shared with the editor (docs/editors/window/area-header.md#search-and-filter)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from jig import matching

# A query and the fields it's matched against.
CASES: list[tuple[str, list[str | None]]] = [
    ("", ["Anything"]),
    ("text", ["Text"]),
    ("text", ["Save Text File"]),
    ("TEXT", ["Save Text"]),
    ("clear chats", ["Clear Temporary Chats"]),
    ("chats clear", ["Clear Temporary Chats"]),
    ("emp", ["Clear Temporary Chats"]),
    ("ctc", ["Clear Temporary Chats"]),
    ("cltemp", ["Clear Temporary Chats"]),
    ("svtxt", ["Save Text"]),
    ("scheduel", ["Schedule"]),
    ("imgae", ["Image Input"]),
    ("descriptoin", ["Node", "A long description"]),
    ("mth", ["Math"]),
    ("mth", ["Map Range"]),
    ("xyz", ["Save Text"]),
    ("save", [None, "Save Text"]),
    ("save", [None, None]),
    ("weekly report", ["Report", "Every week", "weekly"]),
    ("café", ["Café Notes"]),
    ("schedulx", ["Schedule"]),
    ("qzxwv", ["Schedule", "Save Text"]),
    ("tset", ["Save Text"]),
    ("ssave", ["a b Save"]),
]


def test_the_closest_match_scores_highest():
    s = matching.score
    assert s("text", "Text") > s("text", "Save Text File") > s("text", "Context") > 0
    assert s("svtxt", "Save Text") > 0
    assert s("ctc", "Clear Temporary Chats") > s("svtxt", "Save Text")
    assert s("save", "Save Text") > s("save", "Load", "Save it")
    assert not matching.matches("mth", "Map Range")
    assert not matching.matches("xyz", "Save Text")
    assert matching.matches("", "Anything")


def test_matches_says_what_score_says():
    for q, fields in CASES:
        assert matching.matches(q, *fields) == (matching.score(q, *fields) > 0), (q, fields)


def test_the_editor_matches_as_the_engine_does():
    """Lists in the editor are searched by `search.ts`, which must score as `matching.py` does,
    so the engine's task filter finds what the Task editor's search finds."""
    node_js = shutil.which("node")
    if node_js is None:
        pytest.skip("Node.js isn't installed")
    module = Path(__file__).parents[2] / "src" / "lib" / "utils" / "search.ts"
    script = (
        "import { readFileSync } from 'node:fs';"
        f"import {{ matches, score }} from {json.dumps(module.as_uri())};"
        "const cases = JSON.parse(readFileSync(0, 'utf8'));"
        "console.log(JSON.stringify(cases.map(([q, f]) => [score(q, ...f), matches(q, ...f)])));"
    )
    done = subprocess.run(
        [node_js, "--input-type=module", "-e", script],
        input=json.dumps(CASES),
        capture_output=True,
        text=True,
        check=True,
    )
    editor = json.loads(done.stdout)
    engine = [[matching.score(q, *f), matching.matches(q, *f)] for q, f in CASES]
    for (q, fields), e, p in zip(CASES, editor, engine, strict=True):
        assert e == pytest.approx(p), (q, fields)


def test_list_nodes_finds_node_types_as_the_add_menu_does():
    """Each word in any order, fuzzily too, the closest first."""
    from types import SimpleNamespace

    from jig import default_registry
    from jig.nodes.agents.nodes import ListNodes

    list_nodes = ListNodes()
    list_nodes.ctx = SimpleNamespace(ops=SimpleNamespace(registry=default_registry()))  # type: ignore[assignment]

    def names(query: str, category: str = "") -> list[str]:
        return [n["name"] for n in list_nodes.run(category, query)["nodes"]]

    assert names("text save")[0] == "Save Text"
    assert "Save Text" in names("svtxt")
    assert "Save Text" in names("text")
    assert names("chats list")[:2] == ["List Chats", "List Chat Folders"]
    assert names("xyzzyq") == []
    assert set(names("", "Chats")) >= {"List Chats", "New Chat"}
