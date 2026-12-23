"""Agent memory as a graph (docs/ai/agents/agents.md#memory): the shipped Remember and Recall's
SurrealQL, run as their Execute and Query nodes run it."""

from __future__ import annotations

import json
from typing import Any

from test_database import DEFAULTS, app_client, execute


def shipped_query(name: str, node: str) -> str:
    shipped = DEFAULTS / "workflows" / f"default-{name}.json"
    nodes = json.loads(shipped.read_text())["groups"]["root"]["nodes"]
    return next(n for n in nodes if n["id"] == node)["values"]["query"]


def test_remember_links_a_memory_and_recall_follows_its_edges(tmp_path):
    """Remember relates a memory to the records and topics it's about and to the memories it
    follows from; Recall gives the closest, then those their edges reach (F30h). Recall reads
    `memory` only once there is one, as SurrealDB 3 refuses to read a table never made."""
    remember, recall = shipped_query("remember", "save"), shipped_query("recall", "find")
    with app_client(tmp_path) as c:

        def find(v):
            res = c.post("/api/database/query", json={"query": recall, "variables": {"v": v}})
            assert res.status_code == 200, res.text
            return res.json()["statements"][-1]["result"]

        def save(text, v, about: Any = (), follows: Any = ()):
            got = execute(
                c,
                remember,
                {"text": text, "embedding": v, "about": about, "follows": list(follows)},
            )
            return got[-1]["result"]

        assert find([1.0, 0.0]) == []
        execute(c, "CREATE people:tim SET name = 'Tim'")
        tea = save("Tim likes tea", [1.0, 0.0], ["people:tim", "Tea", " tea ", "people:nobody"])
        assert tea["id"].startswith("memory:")
        # A record named by its id, a topic by its name, once; an id that isn't there, left out.
        assert sorted(tea["about"]) == ["Tea", "people:tim"]
        # Text that only looks like an id, its table not there or its key no plain one, a topic.
        odd = save("Odd", [0.0, 0.0], ["https://example.com/a", "Python:typing", "people:a/b"])
        assert sorted(odd["about"]) == ["Python:typing", "https://example.com/a", "people:a/b"]
        execute(c, "DELETE memory WHERE text = 'Odd'")
        mint = save("Grows mint for it", [0.0, 1.0], "TEA", [tea["id"], "memory:gone", "junk"])
        assert (mint["about"], mint["follows"]) == (["Tea"], [tea["id"]])
        # Far from either, but about Tim.
        save("Tim's birthday is in May", [-1.0, 0.0], ["people:tim"])
        for n in range(4):
            save(f"Filler {n}", [0.9, 0.1])
        got = find([1.0, 0.0])
        near, linked = got[:5], got[5:]
        assert near[0]["text"] == "Tim likes tea" and near[0]["score"] > 0.99
        assert sorted(near[0]["about"]) == ["Tea", "people:tim"]
        assert all("score" in m for m in near)
        assert {m["text"] for m in linked} == {"Grows mint for it", "Tim's birthday is in May"}
        assert not any("score" in m for m in linked)
        # Deleting what it's about deletes the edge, and the memory stays.
        execute(c, "DELETE people:tim")
        assert find([1.0, 0.0])[0]["about"] == ["Tea"]
