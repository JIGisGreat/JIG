"""Building a workflow at scale (docs/ai/building-workflows.md): a document of 500 nodes written
as an agent writes one, without positions or link ids, checked, saved with every node placed
clear of the rest and after what feeds it, and run. `npm run perf -- building` times it."""

from __future__ import annotations

import time

from helpers import state
from test_import_export import client, run
from test_workflow_placing import boxes, overlapping

BRANCHES = 124
TEXT = "a 1 b 2"


def built_big() -> dict:
    """124 branches of four string nodes from one input, joined by one Join Strings: 500 nodes
    (scripts/perf/building.mjs writes the same)."""
    nodes: list[dict] = [{"id": "in", "type": "core.group_input"}]
    links: list[dict] = []
    for i in range(BRANCHES):
        nodes += [
            {"id": f"r{i}", "type": "text.replace", "values": {"find": str(i), "replace": "#"}},
            {"id": f"t{i}", "type": "text.trim"},
            {"id": f"c{i}", "type": "text.case", "values": {"case": "upper"}},
            {"id": f"s{i}", "type": "text.slice", "values": {"length": 20}},
        ]
        chain = ["in", f"r{i}", f"t{i}", f"c{i}", f"s{i}"]
        sockets = ["si_1", "string", "string", "string", "string"]
        links += [
            {"from": [a, out], "to": [b, "string"]}
            for a, b, out in zip(chain, chain[1:], sockets, strict=False)
        ]
        links.append({"from": [f"s{i}", "string"], "to": ["join", "strings"]})
    nodes += [
        {"id": "join", "type": "text.join", "values": {"delimiter": ", "}},
        {"id": "end", "type": "text.trim"},
        {"id": "out", "type": "core.group_output"},
    ]
    links += [
        {"from": ["join", "string"], "to": ["end", "string"]},
        {"from": ["end", "string"], "to": ["out", "so_1"]},
    ]
    face = {
        "inputs": [{"id": "si_1", "type": "string", "name": "Text", "default": TEXT}],
        "outputs": [{"id": "so_1", "type": "string", "name": "Result"}],
    }
    return {
        "name": "Built Big",
        "groups": {"main": {"interface": face, "nodes": nodes, "links": links}},
    }


def test_a_500_node_workflow_is_checked_placed_and_run(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    d = built_big()
    assert len(d["groups"]["main"]["nodes"]) == 500
    t = time.perf_counter()
    assert ops.check_workflow(d) == {"ok": True, "problems": []}
    done = ops.write_workflow(d)
    # Far quicker than an agent's turn; about 100 ms here, so only a gross slowdown fails.
    assert time.perf_counter() - t < 5
    assert done["saved"] and not done["warnings"]
    saved = c.get(f"/api/workflows/{done['workflow']}").json()
    b = boxes(saved)
    assert len(b) == 500 and overlapping(b) == []
    for lk in saved["groups"]["main"]["links"]:
        a, z = b[lk["from"][0]], b[lk["to"][0]]
        assert a[0] + a[2] < z[0], lk  # each node in a column after what feeds it
    want = ", ".join(TEXT.replace(str(i), "#").upper()[:20] for i in range(BRANCHES))
    assert run(c, saved)["outputs"] == {"so_1": want}
    # Saved again as it is, positions kept, it's unchanged.
    assert ops.write_workflow(saved)["saved"] is False
