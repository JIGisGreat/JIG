"""Workflow format steps for behaviours (docs/graph/model.md#versions-and-migration), kept apart
from `migrate.py`, which lists them in `STEPS`."""

from __future__ import annotations

from typing import Any

from .migrate_ids import fresher

Doc = dict[str, Any]


def agent_profile(doc: Doc) -> Doc:
    """Version 15: Agent Input has Profile, the model profile an agent picks
    (docs/ai/models/nodes.md#model-profiles), and the Agent node a Profile input. In a behaviour,
    each Agent node that Agent Input's Message feeds gets it linked, where it isn't linked already,
    so an agent's profile reaches it without the behaviour being edited."""
    for group in (doc.get("groups") or {}).values():
        if group.get("usage") != "behaviour":
            continue
        nodes = group.get("nodes") or []
        inputs = {n.get("id") for n in nodes if n.get("type") == "agent.input"}
        links = group.setdefault("links", [])
        fresh = fresher({n.get("id") for n in nodes} | {lk.get("id") for lk in links})
        fed: dict[Any, Any] = {}
        for lk in links:
            source, socket = (lk.get("from") or [None, None])[:2]
            if source in inputs and socket == "agent_message":
                fed.setdefault((lk.get("to") or [None])[0], source)
        linked = {tuple((lk.get("to") or [])[:2]) for lk in links}
        for n in nodes:
            nid = n.get("id")
            if nid not in fed or n.get("type") != "ai.agent" or (nid, "profile") in linked:
                continue
            links.append(
                {
                    "id": fresh(f"{nid}-profile"),
                    "from": [fed[nid], "agent_profile"],
                    "to": [nid, "profile"],
                }
            )
    return doc
