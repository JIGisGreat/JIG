"""Multi-input sockets (docs/graph/nodes/special-sockets.md#multi-input-sockets)."""

from __future__ import annotations

from helpers import link, node, sock
from test_import_export import client, doc, run


def ordered(frm: tuple[str, str], to: tuple[str, str], order: int, lid: str) -> dict:
    return {"id": lid, "from": list(frm), "to": list(to), "order": order}


def strings(*texts: str) -> list[dict]:
    return [node(f"s{i}", "input.string", values={"string": t}) for i, t in enumerate(texts)]


def test_a_multi_input_takes_its_links_in_order(tmp_path):
    c = client(tmp_path)
    d = doc(
        "m",
        "Multi",
        [*strings("a", "b", "c"), node("j", "text.join", values={"delimiter": "-"})],
        [
            # Saved out of order on purpose: `order` decides, not the list.
            ordered(("s2", "string"), ("j", "strings"), 1, "l2"),
            ordered(("s0", "string"), ("j", "strings"), 2, "l0"),
            ordered(("s1", "string"), ("j", "strings"), 0, "l1"),
            # The same output twice.
            ordered(("s1", "string"), ("j", "strings"), 3, "l3"),
            link("j", "string", "out", "r"),
        ],
        [sock("r", "string", "R")],
        version=2,
    )
    assert run(c, d)["outputs"] == {"r": "b-c-a-b"}
    # Unlinked, it's an empty list.
    empty = doc(
        "e",
        "E",
        [node("j", "text.join")],
        [link("j", "string", "out", "r")],
        [sock("r", "string", "R")],
        version=2,
    )
    assert run(c, empty)["outputs"] == {"r": ""}

    nodes = {n["id"]: n for n in c.get("/api/nodes").json()["nodes"]}
    multi = nodes["text.join"]["inputs"][0]
    assert multi["multi"] is True and multi["default"] == [] and nodes["text.join"]["version"] == 2

    # Saved with each link's order; other links have none.
    c.put("/api/workflows/m", json=d)
    saved = c.get("/api/workflows/m").json()
    links = saved["groups"]["root"]["links"]
    assert next(lk for lk in links if lk["id"] == "l2")["order"] == 1
    assert "order" not in next(lk for lk in links if lk["to"] == ["out", "r"])


def test_a_muted_join_passes_its_first_link_through(tmp_path):
    c = client(tmp_path)
    d = doc(
        "m",
        "Muted",
        [*strings("first", "second"), {**node("j", "text.join"), "mute": True}],
        [
            ordered(("s1", "string"), ("j", "strings"), 1, "l1"),
            ordered(("s0", "string"), ("j", "strings"), 0, "l0"),
            link("j", "string", "out", "r"),
        ],
        [sock("r", "string", "R")],
        version=2,
    )
    assert run(c, d)["outputs"] == {"r": "first"}
