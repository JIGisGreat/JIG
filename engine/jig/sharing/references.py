"""References between documents, and renaming them for Keep Both
(docs/library/sharing/importing.md)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from ..library import link_key, parse_key
from .kinds import AUTOMATION_PREFIX, DOCUMENT_KINDS, PREFIXES

# A key to something kept one per file: `agent:<id>` and the like.
_KEY = re.compile(
    r"^(prompt|skill|agent|font|theme|layout|dashboard|workspace):([A-Za-z0-9_-]{1,64})$"
)
_KIND_OF = {v[:-1]: k for k, v in PREFIXES.items()}
# The same inside text (a prompt's or a skill's file), and link keys' workflow ids.
_TEXT_KEY = re.compile(
    r"(?<![\w:-])(?:lib:([A-Za-z0-9_-]{1,64}):"
    r"|(prompt|skill|agent|font|theme|layout|dashboard|workspace):([A-Za-z0-9_-]{1,64})(?![\w-]))"
)


def reference(s: str) -> tuple[str, str] | None:
    """The (kind, id) a string names, if it's a key; a link key names its workflow."""
    if s.startswith("lib:"):
        p = parse_key(s)
        return ("workflows", p[0]) if p else None
    m = _KEY.match(s)
    return (_KIND_OF[m.group(1)], m.group(2)) if m else None


def item_reference(s: str) -> tuple[str, str] | None:
    """The (kind, id) a package's chosen item names: a key, or an automation's `automation:<id>`,
    which nothing names by key, so no document's use of it is followed."""
    if s.startswith(AUTOMATION_PREFIX):
        pid = s[len(AUTOMATION_PREFIX) :]
        return ("automations", pid) if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", pid) else None
    return reference(s)


def group_target(wf: Any, ref: str, find: Callable[[str], Any]) -> tuple[Any, str] | None:
    """The workflow and group id an instance's group names: `ref` in `wf` for a local id, else
    the link key's workflow as `find` gives it by id, or None when it isn't there
    (docs/graph/groups.md#linked-workflows). A key back into `wf` is `wf`'s own, as `find`
    gives it."""
    key = parse_key(ref)
    if key is None:
        return wf, ref
    other = find(key[0])
    return (other, key[1]) if isinstance(other, dict) else None


# A link key inside text, whole.
_TEXT_LINK = re.compile(r"(?<![\w:-])lib:[A-Za-z0-9_-]{1,64}:[A-Za-z0-9_-]{1,64}(?![\w-])")
# An image's reference, which is an image resource's key too
# (docs/graph/images/image-values.md#references).
_IMAGE = re.compile(r"(?<![\w:-])image:[0-9a-f]{16}(?![0-9a-f])")


def image_ids(text: str) -> set[str]:
    """The ids of the images a text names (a package's documents as JSON, say)."""
    return {m[len("image:") :] for m in _IMAGE.findall(text)}


def keys_in(doc: Any) -> set[str]:
    """Every key a document names, anywhere in it, whole: a link key with its group, so a group
    asset's users are its own, and an image's reference, which an Image socket or constant holds
    as it is. Walked with a stack, as `references` is."""
    found: set[str] = set()
    if isinstance(doc, str):
        found |= {m.group(0) for m in _TEXT_LINK.finditer(doc)}
        found |= set(_IMAGE.findall(doc))
        found |= {f"{m.group(2)}:{m.group(3)}" for m in _TEXT_KEY.finditer(doc) if m.group(2)}
        return found
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(k, str) and (parse_key(k) or _KEY.match(k)):
                    found.add(k)
                stack.append(x)
        elif isinstance(v, list):
            stack.extend(v)
        elif isinstance(v, str) and (parse_key(v) or _KEY.match(v) or _IMAGE.fullmatch(v)):
            found.add(v)
    return found


def references(doc: Any) -> set[tuple[str, str]]:
    """Everything a document names by key, anywhere in it, as (kind, id): what it uses. Walked
    with a stack, since documents nest without limit. A text (a prompt's or a skill's file) is
    searched for keys."""
    found: set[tuple[str, str]] = set()
    if isinstance(doc, str):
        for m in _TEXT_KEY.finditer(doc):
            kind = "workflows" if m.group(1) else _KIND_OF[m.group(2)]
            found.add((kind, m.group(1) or m.group(3)))
        return found
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(k, str) and (r := reference(k)):
                    found.add(r)
                stack.append(x)
        elif isinstance(v, list):
            stack.extend(v)
        elif isinstance(v, str) and (r := reference(v)):
            found.add(r)
    return found


class Renames:
    """New ids for what an import brings (Keep Both), and catalogues that are here under other ids,
    applied to every document in it so references follow. A font is named by its family's name,
    not a key, so a copy's new name is followed by the package's themes (`families`)."""

    def __init__(self) -> None:
        self.ids: dict[str, dict[str, str]] = {k: {} for k in DOCUMENT_KINDS}
        self.catalogues: dict[str, str] = {}
        self.families: dict[str, str] = {}  # A font's name, lower-cased, to its copy's.

    def __bool__(self) -> bool:
        return any(self.ids.values()) or bool(self.catalogues)

    def key(self, s: str) -> str:
        if s.startswith("lib:"):
            p = parse_key(s)
            if p and p[0] in self.ids["workflows"]:
                return link_key(self.ids["workflows"][p[0]], p[1])
            return s
        m = _KEY.match(s)
        if m and (new := self.ids[_KIND_OF[m.group(1)]].get(m.group(2))):
            return f"{m.group(1)}:{new}"
        return self.catalogues.get(s, s)

    def document(self, doc: Any) -> Any:
        """A copy of a document with its references renamed. A workflow's `link.workflow` names
        a workflow by its id alone."""
        if not self:
            return doc
        if isinstance(doc, str):
            return self.text(doc)
        doc = json.loads(json.dumps(doc))
        stack = [doc]
        while stack:
            v = stack.pop()
            if isinstance(v, dict):
                for k in list(v):
                    x = v.pop(k)
                    if isinstance(x, str):
                        x = self.key(x)
                        if k == "workflow":
                            x = self.ids["workflows"].get(x, x)
                    else:
                        stack.append(x)
                    v[self.key(k) if isinstance(k, str) else k] = x
            elif isinstance(v, list):
                for i, x in enumerate(v):
                    if isinstance(x, str):
                        v[i] = self.key(x)
                    else:
                        stack.append(x)
        return doc

    def text(self, text: str) -> str:
        def swap(m: re.Match) -> str:
            if m.group(1):
                new = self.ids["workflows"].get(m.group(1))
                return f"lib:{new}:" if new else m.group(0)
            new = self.ids[_KIND_OF[m.group(2)]].get(m.group(3))
            return f"{m.group(2)}:{new}" if new else m.group(0)

        text = _TEXT_KEY.sub(swap, text)
        for old, new in self.catalogues.items():
            text = text.replace(old, new)
        return text

    def theme(self, doc: Any) -> Any:
        """A copy of a theme's document naming the fonts kept as copies by their new names, in
        each of its font families (docs/library/fonts.md#shared), a list or written as text
        ("Aileron, Tahoma")."""
        tokens = doc.get("tokens") if isinstance(doc, dict) else None
        if not self.families or not isinstance(tokens, dict):
            return doc

        def family(v: Any) -> Any:
            names = [n.strip() for n in v.split(",")] if isinstance(v, str) else v
            if not isinstance(names, list):
                return v
            return [
                self.families.get(n.strip().lower(), n) if isinstance(n, str) else n for n in names
            ]

        followed = {k: family(v) if k.startswith("font-family-") else v for k, v in tokens.items()}
        return {**doc, "tokens": followed}


def tool_catalogues(doc: Any) -> set[tuple[str, bool]]:
    """The catalogues a document's tool entries name, anywhere in it (an agent's `agent_tools`, an
    Agent node's `tools`, a skill's), as (catalogue id or path, with those under it): what
    *Include tools' catalogues* follows (docs/library/sharing/exporting.md#links-and-dependencies).
    Skills' catalogue entries, the same shape, are under `skills` and aren't these. Walked with a
    stack."""
    found: set[tuple[str, bool]] = set()
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            for k, x in v.items():
                tools = k == "tools" or (isinstance(k, str) and k.endswith("_tools"))
                if tools and isinstance(x, list):
                    found |= {
                        (e["ref"], e.get("children", True) is not False)
                        for e in x
                        if isinstance(e, dict)
                        and e.get("kind") == "catalogue"
                        and isinstance(e.get("ref"), str)
                        and e["ref"]
                    }
                stack.append(x)
        elif isinstance(v, list):
            stack.extend(v)
    return found
