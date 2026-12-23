"""A material as a reference (docs/nodes/materials.md#the-material-value): `material:<id>`, its
MaterialX document in the cache's `material/`, named by its content as geometry is, swept once
nothing names it. Between nodes the value is an object with the reference, its surface, how many
nodes make it and the images it names, so a Preview shows it without asking and the images are
kept while it is."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .. import references
from .document import Summary
from .value_graph import from_tree

PREFIX = "material:"
SUFFIX = ".mtlx"


def material_id(value: str) -> str | None:
    """The id of a reference, `material:<id>`, or None if `value` isn't one."""
    return references.ref_id(value, PREFIX)


def reference_of(value: Any) -> str | None:
    """The reference a material value holds: its object's or the text itself."""
    if isinstance(value, dict):
        value = value.get("material")
    return value.strip() if isinstance(value, str) and material_id(value) else None


def value(ref: str, summary: Summary, reads: Any = None) -> dict[str, Any]:
    """A Material socket's value; with what its fields read that it can't, by the attribute
    each is stored as, its field and socket type (`fields/into_material.py`)."""
    out = {
        "material": ref,
        "surface": summary.surface,
        "nodes": summary.nodes,
        "images": summary.images,
    }
    if reads:
        out["fields"] = {k: {"field": f, "type": t} for k, (f, t) in reads.items()}
    return out


def reads_of(value: Any) -> dict[str, tuple[dict[str, Any], str]]:
    """What a material value's fields read that it can't, as `value` was given it: none for a
    bare reference or a file's, which were never given a field. A field kept before H114, a
    tree, is read as a graph."""
    found = value.get("fields") if isinstance(value, dict) else None
    if not isinstance(found, dict):
        return {}
    return {
        str(k): (from_tree(v["field"]), str(v["type"]))
        for k, v in found.items()
        if isinstance(v, dict) and isinstance(v.get("field"), dict) and v.get("type")
    }


class Materials(references.Kept):
    """The materials in the cache, each a MaterialX document."""

    def put(self, document: bytes) -> str:
        """Keep a document, returning its reference."""
        found = references.content_id(document)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.write(self.folder / f"{found}{SUFFIX}", document)
        return PREFIX + found

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        path = self.folder / f"{found}{SUFFIX}"
        return path if path.is_file() else None
