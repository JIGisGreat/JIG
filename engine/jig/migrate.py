"""Workflow document migrations (docs/graph/model.md#versions-and-migration).

A saved document carries the `version` of the format it was written in. Older documents are
brought up to date as they're read (`Workflow` runs `migrate` before validating), one version at a
time, so each step only knows the one before it. A document newer than this engine understands is
refused rather than guessed at.

Each step is a function from a document of version N to one of version N + 1, working on plain
JSON. Add a step to `STEPS` and raise `document.Version` and `VERSION` with it.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from .messages import Said
from .migrate_agents import agent_profile
from .migrate_fields import (
    append_roles,
    attribute_statistic_fields,
    file_names_kept,
    soft_edge_model,
)
from .migrate_ids import fresher
from .migrate_materials import materials_merged
from .old_names import layout_nodes

Doc = dict[str, Any]


class TooNew(Said, ValueError):
    """A document from a newer version of JIG."""


def _join_strings_multi_input(doc: Doc) -> Doc:
    """Version 2: Join Strings' two inputs, String (`a`) and String (`b`), become one multi-input
    socket, `strings` (docs/graph/nodes/special-sockets.md#multi-input-sockets). Their links become
    the first two in order. A value typed into one that wasn't linked becomes a String node linked
    in its place, so the result is the same; an empty one is dropped."""
    for group in (doc.get("groups") or {}).values():
        nodes = group.get("nodes") or []
        links = group.get("links") or []
        ids = {n.get("id") for n in nodes} | {lk.get("id") for lk in links}

        fresh = fresher(ids)

        for n in list(nodes):
            if n.get("type") != "text.join":
                continue
            nid = n["id"]
            values = n.get("values") or {}
            x, y = (n.get("position") or (0, 0))[:2]
            order = 0
            for k, sid in enumerate(("a", "b")):
                into = [lk for lk in links if lk.get("to") == [nid, sid]]
                if into:
                    for lk in into:
                        lk["to"] = [nid, "strings"]
                        lk["order"] = order
                        order += 1
                elif values.get(sid):
                    sn = fresh(f"{nid}_string")
                    nodes.append(
                        {
                            "id": sn,
                            "type": "input.string",
                            "position": [x - 220, y + 90 * k],
                            "values": {"string": values[sid]},
                            **({"parent": n["parent"]} if n.get("parent") else {}),
                        }
                    )
                    links.append(
                        {
                            "id": fresh(f"{nid}_link"),
                            "from": [sn, "string"],
                            "to": [nid, "strings"],
                            "order": order,
                        }
                    )
                    order += 1
                values.pop(sid, None)
    return doc


def _file_nodes(doc: Doc) -> Doc:
    """Version 3: the file nodes take a Folder and a File (docs/editors/file-browser/nodes.md).
    Read Text File (`file.read_text`: Path in, Text out) becomes Load File (`file.load`): its Path
    becomes File and links from Text come from Contents. Save Text's Path input becomes File."""
    for group in (doc.get("groups") or {}).values():
        nodes = group.get("nodes") or []
        links = group.get("links") or []
        renamed = {
            n["id"]: n["type"]
            for n in nodes
            if n.get("type") in ("file.read_text", "file.save_text")
        }
        for n in nodes:
            if n.get("id") not in renamed:
                continue
            values = n.get("values") or {}
            if "path" in values:
                values["file"] = values.pop("path")
            if n["type"] == "file.read_text":
                n["type"] = "file.load"
        for lk in links:
            to, frm = lk.get("to") or [None, None], lk.get("from") or [None, None]
            if to[0] in renamed and to[1] == "path":
                lk["to"] = [to[0], "file"]
            if renamed.get(frm[0]) == "file.read_text" and frm[1] == "text":
                lk["from"] = [frm[0], "contents"]
    return doc


def _behaviours(doc: Doc) -> Doc:
    """Version 4: agent workflows are behaviours (docs/ai/agents/behaviours.md). Usage `agent`
    becomes `behaviour`, Create Agent's Workflow input becomes Behaviour, and links to the shipped
    `default-agent` go to `default-behaviour`."""
    for group in (doc.get("groups") or {}).values():
        if group.get("usage") == "agent":
            group["usage"] = "behaviour"
        link = group.get("link") or {}
        if link.get("workflow") == "default-agent":
            link["workflow"] = "default-behaviour"
        created = set()
        for n in group.get("nodes") or []:
            if (n.get("group") or "").startswith("lib:default-agent:"):
                n["group"] = "lib:default-behaviour:" + n["group"].split(":", 2)[2]
            if n.get("type") != "agents.create":
                continue
            created.add(n.get("id"))
            values = n.get("values") or {}
            if "workflow" in values:
                values["behaviour"] = values.pop("workflow")
        for lk in group.get("links") or []:
            to = lk.get("to") or [None, None]
            if to[0] in created and to[1] == "workflow":
                lk["to"] = [to[0], "behaviour"]
    groups = doc.get("groups") or {}
    for key in [k for k in groups if k.startswith("lib:default-agent:")]:
        groups["lib:default-behaviour:" + key.split(":", 2)[2]] = groups.pop(key)
    return doc


def _save_if_exists(doc: Doc) -> Doc:
    """Version 5: Save Text's and Save JSON's Overwrite becomes If Exists (on: Overwrite, off:
    Error; a link into it is dropped, leaving Overwrite), and Export Database's and Import
    Database's Path becomes File, beside a new Folder (docs/editors/file-browser/nodes.md)."""
    saves, database = ("file.save_text", "file.save_json"), ("database.export", "database.import")
    for group in (doc.get("groups") or {}).values():
        nodes = group.get("nodes") or []
        kinds = {n.get("id"): n.get("type") for n in nodes}
        for n in nodes:
            values = n.get("values") or {}
            if n.get("type") in saves and "overwrite" in values:
                values["if_exists"] = "overwrite" if values.pop("overwrite") else "error"
            if n.get("type") in database and "path" in values:
                values["file"] = values.pop("path")
        links = []
        for lk in group.get("links") or []:
            to = lk.get("to") or [None, None]
            if kinds.get(to[0]) in saves and to[1] == "overwrite":
                continue
            if kinds.get(to[0]) in database and to[1] == "path":
                lk["to"] = [to[0], "file"]
            links.append(lk)
        if "links" in group:
            group["links"] = links
    return doc


# Agent Input's sockets that version 6 links to the Agent node it feeds: the node's input, and
# the socket's name and type.
_AGENT_SETTINGS = {
    "agent_max_steps": ("max_steps", "Max Steps", "int"),
    "agent_thinking": ("thinking", "Thinking", "bool"),
    "agent_temperature": ("temperature", "Temperature", "float"),
    "agent_context": ("context_length", "Context Length", "int"),
}


def _agent_settings(doc: Doc) -> Doc:
    """Version 6: Agent Input has Max Steps, Thinking, Temperature and Context Length, so an
    agent can set them (docs/ai/agents/behaviours.md). In a behaviour, each Agent node that Agent
    Input's Message feeds gets them linked, where they aren't linked already; a value set on the
    node moves to the behaviour's input, so the behaviour runs as it did."""
    for group in (doc.get("groups") or {}).values():
        if group.get("usage") != "behaviour":
            continue
        nodes = group.get("nodes") or []
        inputs = {n.get("id") for n in nodes if n.get("type") == "agent.input"}
        links = group.setdefault("links", [])
        fed = {
            lk["to"][0]
            for lk in links
            if (lk.get("from") or [None])[0] in inputs
            and (lk.get("from") or [None, None])[1] == "agent_message"
        }
        linked = {tuple(lk.get("to") or ()) for lk in links}
        ids = {lk.get("id") for lk in links}
        sockets = (group.setdefault("interface", {})).setdefault("inputs", [])
        by_id = {s.get("id"): s for s in sockets}
        for n in nodes:
            if n.get("id") not in fed or n.get("type") != "ollama.agent":
                continue
            source = next(
                lk["from"][0]
                for lk in links
                if lk["to"][0] == n["id"] and (lk.get("from") or [None])[0] in inputs
            )
            values = n.get("values") or {}
            for socket, (field, name, type_) in _AGENT_SETTINGS.items():
                if (n["id"], field) in linked:
                    continue
                link_id = f"{n['id']}-{field}"
                while link_id in ids:
                    link_id += "_"
                ids.add(link_id)
                links.append({"id": link_id, "from": [source, socket], "to": [n["id"], field]})
                if field in values and socket not in by_id:
                    by_id[socket] = {
                        "id": socket,
                        "name": name,
                        "type": type_,
                        "default": values[field],
                    }
                    sockets.append(by_id[socket])
    return doc


def _list_formats(doc: Doc) -> Doc:
    """Version 7: Get List Item's, List Length's and Parse List's Format is an input, not a
    property (docs/nodes/data.md#lists), so it can be linked and a model can set it: a format
    picked moves from the node's properties to its values."""
    kinds = ("data.get_list_item", "data.list_length", "data.parse_list")
    for group in (doc.get("groups") or {}).values():
        for n in group.get("nodes") or []:
            properties = n.get("properties") or {}
            if n.get("type") in kinds and "format" in properties:
                n.setdefault("values", {})["format"] = properties.pop("format")
    return doc


def _node_library(doc: Doc) -> Doc:
    """Version 8: Compress's, Encrypt's and Decrypt's Overwrite becomes If Exists, as the save
    nodes' did in version 5 (on: Overwrite, off: Error; a link into it is dropped, leaving
    Error, its default). Run Command's Fail on Error is on by default, as HTTP Request's is, so
    one left at the old default, off, is kept off."""
    kinds = ("file.compress", "file.encrypt", "file.decrypt")
    for group in (doc.get("groups") or {}).values():
        nodes = group.get("nodes") or []
        ids = {n.get("id") for n in nodes if n.get("type") in kinds}
        for n in nodes:
            values = n.get("values") or {}
            if n.get("id") in ids and "overwrite" in values:
                values["if_exists"] = "overwrite" if values.pop("overwrite") else "error"
            if n.get("type") == "system.run_command":
                n.setdefault("values", {}).setdefault("fail_on_error", False)
        if "links" in group:
            group["links"] = [
                lk
                for lk in group["links"]
                if (lk.get("to") or [None])[0] not in ids
                or (lk.get("to") or [None, None])[1] != "overwrite"
            ]
    return doc


def _model_values(doc: Doc) -> Doc:
    """Version 9: Embed's Model is a model value, empty for the default embedding model
    (docs/ai/models/connections.md#the-model-value), where it was nomic-embed-text: one left at that
    default keeps it."""
    for group in (doc.get("groups") or {}).values():
        for n in group.get("nodes") or []:
            if n.get("type") == "ollama.embed":
                n.setdefault("values", {}).setdefault("model", "nomic-embed-text")
    return doc


_AI_NODES = {
    "ollama.chat": "ai.chat",
    "ollama.agent": "ai.agent",
    "ollama.embed": "ai.embed",
    "ollama.list_models": "ai.list_models",
    "ollama.loaded_models": "ai.loaded_models",
    "ollama.model_info": "ai.model_info",
}
# The settings each became an option of, and whether any value of it is kept (or only one
# that isn't 0, which wasn't sent).
_AI_OPTIONS: dict[str, tuple[tuple[str, str, str, bool], ...]] = {
    "ollama.chat": (
        ("temperature", "Temperature", "float", True),
        ("max_tokens", "Max Tokens", "int", False),
        ("context_length", "Context Length", "int", False),
    ),
    "ollama.agent": (
        ("temperature", "Temperature", "float", True),
        ("context_length", "Context Length", "int", False),
    ),
}


def _ai_nodes(doc: Doc) -> Doc:
    """Version 10: the Ollama nodes are the AI nodes, for any connection
    (docs/ai/models/nodes.md). Chat's and Agent's Temperature, Max Tokens and Context
    Length are options (docs/ai/models/nodes.md#options): one linked or set is picked, a number at 0
    wasn't sent and isn't. List Models' and Loaded Models' Names are Values."""
    for group in (doc.get("groups") or {}).values():
        links = group.get("links") or []
        for n in group.get("nodes") or []:
            old = n.get("type")
            if old not in _AI_NODES:
                continue
            n["type"] = _AI_NODES[old]
            values = n.get("values") or {}
            linked = {(lk.get("to") or [None, None])[1] for lk in links if lk["to"][0] == n["id"]}
            picked = [
                {"id": field, "name": name, "type": type_}
                for field, name, type_, any_value in _AI_OPTIONS.get(old, ())
                if field in linked or (field in values and (any_value or values[field]))
            ]
            for field, *_ in _AI_OPTIONS.get(old, ()):
                if field not in {p["id"] for p in picked}:
                    values.pop(field, None)
            if picked:
                n.setdefault("items", {})["options"] = picked
            if old in ("ollama.list_models", "ollama.loaded_models"):
                for lk in links:
                    if lk["from"] == [n["id"], "names"]:
                        lk["from"] = [n["id"], "values"]
    return doc


def _task_list_update(doc: Doc) -> Doc:
    """Version 11: Rename Task List became Update Task List (`tasks.rename_list` →
    `tasks.update_list`, docs/automation/tasks.md#operations-and-nodes), whose fields are picked:
    its Name is picked, so it renames as it did, and one left at the old default, List, is given
    it."""
    for group in (doc.get("groups") or {}).values():
        for n in group.get("nodes") or []:
            if n.get("type") == "tasks.rename_list":
                n["type"] = "tasks.update_list"
                n.setdefault("items", {})["fields"] = [
                    {"id": "name", "name": "Name", "type": "string"}
                ]
                n.setdefault("values", {}).setdefault("name", "List")
    return doc


# STEPS[n] turns version n + 1 into version n + 2.
STEPS: list[Callable[[Doc], Doc]] = [
    _join_strings_multi_input,
    _file_nodes,
    _behaviours,
    _save_if_exists,
    _agent_settings,
    _list_formats,
    _node_library,
    _model_values,
    _ai_nodes,
    _task_list_update,
    layout_nodes,
    attribute_statistic_fields,
    materials_merged,
    agent_profile,
    soft_edge_model,
    file_names_kept,
    append_roles,
]
LATEST = len(STEPS) + 1


def migrate(doc: Doc) -> Doc:
    """`doc` brought up to the latest version (a copy, if anything changed)."""
    version = doc.get("version", 1)
    if not isinstance(version, int) or version < 1:
        return doc  # validation reports it
    if version > LATEST:
        raise TooNew(
            "this workflow was saved by a newer version of JIG (format version {version}; this "
            "one reads up to {latest})",
            version=version,
            latest=LATEST,
        )
    if version == LATEST:
        return doc
    doc = copy.deepcopy(doc)
    for step in STEPS[version - 1 :]:
        doc = step(doc)
    doc["version"] = LATEST
    return doc
