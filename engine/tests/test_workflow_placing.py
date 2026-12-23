"""Nodes written without a position, placed by Save Workflow
(docs/ai/building-workflows.md#placing): in columns from what feeds them, never over another,
positions given kept."""

from __future__ import annotations

from helpers import group, make_ops, node, workflow
from test_workflow_writing import lean

from jig.compiler.sockets import NodeSockets
from jig.document import Workflow
from jig.registry import default_registry
from jig.workflow_placing import GAP_X, HEADER, ROW, WIDTH, _size


def into(wf: Workflow, gid: str, nid: str) -> dict[str, int]:
    tos = [lk.to[1] for lk in wf.groups[gid].links if lk.to[0] == nid]
    return {t: tos.count(t) for t in tos}


def boxes(saved: dict, gid: str = "main") -> dict[str, tuple[float, float, float, float]]:
    wf = Workflow.model_validate(saved)
    reg = default_registry()
    sockets = NodeSockets(wf, reg)
    nodes = wf.groups[gid].nodes
    return {n.id: (*n.position, *_size(gid, n, reg, sockets, into(wf, gid, n.id))) for n in nodes}


def overlapping(b: dict) -> list[tuple[str, str]]:
    def over(p, q):
        across = p[0] < q[0] + q[2] and q[0] < p[0] + p[2]
        return across and p[1] < q[1] + q[3] and q[1] < p[1] + p[3]

    ids = sorted(b)
    return [(i, j) for k, i in enumerate(ids) for j in ids[k + 1 :] if over(b[i], b[j])]


def test_nodes_without_positions_are_placed_in_columns(tmp_path):
    ops = make_ops(tmp_path)
    saved = ops.get_workflow(ops.write_workflow(lean())["workflow"])
    b = boxes(saved)
    assert overlapping(b) == []
    # Each column after what feeds it; what feeds it beside it.
    assert b["a"][0] == b["b"][0] == 0 and b["a"][1] == 0 < b["b"][1]
    assert b["j"][0] == WIDTH + GAP_X and b["out"][0] == 2 * (WIDTH + GAP_X)
    assert b["a"][1] <= b["j"][1] <= b["b"][1] and b["out"][1] == b["j"][1]
    assert all(v % 20 == 0 for box in b.values() for v in box[:2])


def test_positions_given_are_kept_and_not_covered(tmp_path):
    ops = make_ops(tmp_path)
    d = lean()
    nodes = d["groups"]["main"]["nodes"]
    nodes[0]["position"] = [0, 0]
    nodes[1]["position"] = [0, 200]
    # Where Join would go, a node of its own, placed already.
    nodes.append({"id": "x", "type": "input.string", "position": [WIDTH + GAP_X, 60]})
    # A constant fed into the last node sits just before it, not at the far left.
    nodes.append({"id": "c", "type": "input.string"})
    nodes.append({"id": "t", "type": "text.trim"})
    d["groups"]["main"]["links"][2]["to"] = ["t", "string"]
    d["groups"]["main"]["links"].append({"from": ["t", "string"], "to": ["out", "so_1"]})
    d["groups"]["main"]["links"].append({"from": ["c", "string"], "to": ["t", "characters"]})
    saved = ops.get_workflow(ops.write_workflow(d)["workflow"])
    b = boxes(saved)
    assert overlapping(b) == []
    assert b["a"][:2] == (0, 0) and b["b"][:2] == (0, 200) and b["x"][:2] == (WIDTH + GAP_X, 60)
    assert b["j"][0] == WIDTH + GAP_X and b["j"][1] > 60
    assert b["c"][0] == b["j"][0] and b["t"][0] == b["c"][0] + WIDTH + GAP_X


def test_a_cycle_is_placed_and_saved(tmp_path):
    ops = make_ops(tmp_path)
    d = {
        "groups": {
            "main": {
                "nodes": [{"id": "p", "type": "text.trim"}, {"id": "q", "type": "text.trim"}],
                "links": [
                    {"from": ["p", "string"], "to": ["q", "string"]},
                    {"from": ["q", "string"], "to": ["p", "string"]},
                ],
            }
        }
    }
    saved = ops.get_workflow(ops.write_workflow(d)["workflow"])
    assert overlapping(boxes(saved)) == []


def test_a_frame_of_any_size_and_a_linked_entry_beside_the_root(tmp_path):
    """A frame's size that isn't a number is drawn at the default, not a crash; and a document
    with a linked group's entry beside its one group of its own takes that one as its root."""
    ops = make_ops(tmp_path)
    ops.write_workflow(lean(), "greeting")
    entry = ops.get_workflow("greeting")["groups"]["main"]
    d = {
        "groups": {
            "main": {
                "interface": {"outputs": [{"id": "so_1", "type": "string"}]},
                "nodes": [
                    {"id": "f", "type": "core.frame", "ui": {"width": "wide", "height": None}},
                    {"id": "g", "type": "core.group", "group": "lib:greeting:main"},
                    {"id": "out", "type": "core.group_output"},
                ],
                "links": [{"from": ["g", "so_1"], "to": ["out", "so_1"]}],
            },
            "lib:greeting:main": {
                "name": "Greeting",
                "interface": entry["interface"],
                "link": {"workflow": "greeting", "group": "main"},
            },
        }
    }
    saved = ops.get_workflow(ops.write_workflow(d)["workflow"])
    assert saved["root"] == "main"
    assert overlapping(boxes(saved)) == []


def fitted(saved: dict, b: dict, gid: str = "main") -> dict:
    """Each frame with nodes in it as the editor fits it round them, inner frames first."""
    parent = {n["id"]: n.get("parent") for n in saved["groups"][gid]["nodes"]}
    out = dict(b)
    frames = {p for p in parent.values() if p}

    def depth(f: str) -> int:
        d = 0
        while parent.get(f):
            f, d = parent[f], d + 1
        return d

    for f in sorted(frames, key=depth, reverse=True):
        kids = [out[k] for k, p in parent.items() if p == f]
        x, y = min(k[0] for k in kids) - 16, min(k[1] for k in kids) - 40
        right, low = max(k[0] + k[2] for k in kids), max(k[1] + k[3] for k in kids)
        out[f] = (x, y, right + 16 - x, low + 16 - y)
    return out


def test_a_frames_nodes_are_placed_together_clear_of_the_rest(tmp_path):
    """A frame's nodes are placed as a block, its inner frames' too, so the frame fitted round
    them covers nothing else, even when what feeds one of them is outside it (H76)."""
    ops = make_ops(tmp_path)
    trim = "text.trim"
    d = {
        "groups": {
            "main": {
                "interface": {"outputs": [{"id": "so_1", "type": "string"}]},
                "nodes": [
                    {"id": "a", "type": "input.string", "values": {"string": " x "}},
                    {"id": "f", "type": "core.frame"},
                    {"id": "g", "type": "core.frame", "parent": "f"},
                    {"id": "r", "type": trim, "parent": "f"},
                    {"id": "c", "type": "text.case", "parent": "g"},
                    {"id": "m", "type": trim},
                    {"id": "t", "type": trim, "parent": "f"},
                    {"id": "out", "type": "core.group_output"},
                ],
                "links": [
                    {"from": ["a", "string"], "to": ["r", "string"]},
                    {"from": ["r", "string"], "to": ["c", "string"]},
                    # Out of the frame and back in: placed by itself, it would land in between.
                    {"from": ["c", "string"], "to": ["m", "string"]},
                    {"from": ["m", "string"], "to": ["t", "string"]},
                    {"from": ["t", "string"], "to": ["out", "so_1"]},
                ],
            }
        }
    }
    saved = ops.get_workflow(ops.write_workflow(d)["workflow"])
    b = boxes(saved)
    whole = fitted(saved, {k: v for k, v in b.items() if k not in ("f", "g")})
    outside = [k for k in whole if k not in ("f", "g", "r", "c", "t")]
    assert overlapping({k: whole[k] for k in [*outside, "f"]}) == []
    assert overlapping({k: whole[k] for k in [*outside, "r", "c", "t"]}) == []
    assert overlapping({k: whole[k] for k in ("g", "r", "t")}) == []
    # Inside it, in columns as anywhere: Change Case after Trim, and the frame's to the right of
    # what feeds it.
    assert whole["c"][0] > whole["r"][0] + whole["r"][2] and whole["f"][0] > b["a"][0] + b["a"][2]
    assert all(v % 20 == 0 for k in ("r", "c", "t") for v in b[k][:2])


def test_a_nodes_folded_panels_are_a_row_each():
    # docs/graph/nodes/menus-and-panels.md#panels: Save Media's Encoding and Advanced folded are
    # their headers; Encoding opened, its five inputs too.
    reg = default_registry()
    folded = workflow({"main": group([node("s", "media.save")], [])}, root="main")
    sockets = NodeSockets(folded, reg)
    n = folded.groups["main"].nodes[0]
    shut = _size("main", n, reg, sockets, {})[1]
    opened = n.model_copy(update={"ui": {"panels": {"encoding": True}}})
    assert _size("main", opened, reg, sockets, {})[1] == shut + 5 * ROW
    # Seven inputs outside, two panels' headers, five outputs.
    assert shut == HEADER + (7 + 2 + 5) * ROW


def test_a_list_in_a_folded_panel_is_counted_only_opened():
    # docs/graph/nodes/menus-and-panels.md#panels: Agent's Options are in Advanced, so its items
    # only while open.
    reg = default_registry()
    options = {"options": [{"id": "temperature", "name": "Temperature", "type": "float"}]}
    wf = workflow({"main": group([node("a", "ai.agent", items=options)], [])}, root="main")
    sockets = NodeSockets(wf, reg)
    n = wf.groups["main"].nodes[0]
    bare = n.model_copy(update={"items": {}})
    shut = _size("main", n, reg, sockets, {})[1]
    assert shut == _size("main", bare, reg, sockets, {})[1]
    opened = n.model_copy(update={"ui": {"panels": {"advanced": True}}})
    bare_open = bare.model_copy(update={"ui": {"panels": {"advanced": True}}})
    assert (
        _size("main", opened, reg, sockets, {})[1]
        == _size("main", bare_open, reg, sockets, {})[1] + ROW
    )
