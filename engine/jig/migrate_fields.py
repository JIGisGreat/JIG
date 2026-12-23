"""Workflow format steps for fields and node inputs (docs/graph/model.md#versions-and-migration),
kept apart from `migrate.py`, which lists them in `STEPS`."""

from __future__ import annotations

from typing import Any

from .migrate_ids import fresher

Doc = dict[str, Any]
STATISTIC, NAMED = "geometry.attribute_statistic", "geometry.named_attribute"


def attribute_statistic_fields(doc: Doc) -> Doc:
    """Version 13: Attribute Statistic's Name became Attribute, a field
    (docs/graph/fields.md#nodes-that-take-a-field): a Name typed or linked becomes a Named
    Attribute node of its Data Type, reading that name, linked into Attribute, so it sums up
    what it did. An empty Name, which read nothing, leaves Attribute unlinked, 0 as before."""
    for group in (doc.get("groups") or {}).values():
        nodes = group.get("nodes") or []
        links = group.setdefault("links", [])
        ids = {n.get("id") for n in nodes} | {lk.get("id") for lk in links}

        fresh = fresher(ids)

        for n in list(nodes):
            if n.get("type") != STATISTIC:
                continue
            nid = n["id"]
            values = n.get("values") or {}
            name = values.pop("name", "")
            into = [lk for lk in links if (lk.get("to") or [None])[:2] == [nid, "name"]]
            if not into and not (isinstance(name, str) and name.strip()):
                continue
            x, y = (n.get("position") or (0, 0))[:2]
            data_type = (n.get("properties") or {}).get("data_type", "float")
            reader = fresh(f"{nid}_named")
            nodes.append(
                {
                    "id": reader,
                    "type": NAMED,
                    "position": [x - 220, y + 60],
                    "properties": {"data_type": data_type},
                    "values": {"name": name if isinstance(name, str) else ""},
                    **({"parent": n["parent"]} if n.get("parent") else {}),
                }
            )
            for lk in into:
                lk["to"] = [reader, "name"]
            links.append(
                {
                    "id": fresh(f"{nid}_link"),
                    "from": [reader, "attribute"],
                    "to": [nid, "attribute"],
                }
            )
    return doc


def soft_edge_model(doc: Doc) -> Doc:
    """Version 16: Soft Edge and Scribble have only HED
    (docs/ai/models/controlnets.md#preprocessing), so their Model input is gone: a value chosen,
    PiDiNet's too, is dropped, and a link into it."""
    kinds = {"image.soft_edge", "image.scribble"}
    for group in (doc.get("groups") or {}).values():
        ids = set()
        for n in group.get("nodes") or []:
            if n.get("type") in kinds:
                ids.add(n.get("id"))
                (n.get("values") or {}).pop("model", None)
        if ids:
            group["links"] = [
                lk
                for lk in group.get("links") or []
                if (lk.get("to") or [None, None])[:2] not in ([i, "model"] for i in ids)
            ]
    return doc


# The File each kept, which was its default until version 17.
OLD_FILES = {"file.load": "notes.txt", "file.save_text": "output.txt"}


def file_names_kept(doc: Doc) -> Doc:
    """Version 17: Load File's and Save Text's File is empty by default, where it was `notes.txt`
    and `output.txt` (docs/editors/file-browser/nodes.md). A document saves only the values that
    were set, so one left at the old default, with nothing linked into File, is given it."""
    for group in (doc.get("groups") or {}).values():
        linked = {tuple((lk.get("to") or [None, None])[:2]) for lk in group.get("links") or []}
        for n in group.get("nodes") or []:
            old = OLD_FILES.get(n.get("type") or "")
            if old is None or (n.get("id"), "file") in linked:
                continue
            n.setdefault("values", {}).setdefault("file", old)
    return doc


def append_roles(doc: Doc) -> Doc:
    """Version 18: Append to Chat's Role lost System (docs/ai/agents/chats.md), which mid-history
    its agent would take as an instruction: a node set to it is set to User, whose words it was
    likely to be."""
    for group in (doc.get("groups") or {}).values():
        for n in group.get("nodes") or []:
            values = n.get("values")
            is_append = n.get("type") == "chats.append" and isinstance(values, dict)
            if is_append and values.get("role") == "system":
                values["role"] = "user"
    return doc
