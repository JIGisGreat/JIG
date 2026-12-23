"""What a node run inside a model's tool call would read that the call asks about first
(docs/ai/tools/asking-before-reading.md): a path outside the files folder, from its path inputs
(`subtype` `file_path` and `dir_path`) and the inputs of a kind given as a path or a reference
(`READ`: image, media, geometry and material, a Media recipe's files too), and what the node says
itself (`Node.reaches`, a secret variable's value). One check for every node, so a read reached
through a workflow, Run Node or Use Tool is asked about as one called directly is."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from .. import files
from ..references import REFERENCE

if TYPE_CHECKING:
    from ..node import NodeSpec

PATHS = ("file_path", "dir_path")
# The kinds of value a node reads from a file when given its path rather than a reference.
READ = ("image", "media", "geometry", "material")


def _outside(base: Path, given: Path) -> bool:
    """Whether a path is outside the files folder, with links followed and `..` taken out, so a
    link inside it to somewhere else counts as somewhere else."""
    inside = Path(os.path.realpath(base))
    return not Path(os.path.realpath(given)).is_relative_to(inside)


def _type_id(t: Any) -> str | None:
    return t if isinstance(t, str) else getattr(t, "id", None)


def read_paths(value: Any) -> list[str]:
    """The paths a value of a kind in `READ` names: a string that isn't a reference, each of a
    list's, and each file a Media recipe reads (given as an object or its JSON)."""
    from ..media.recipes import files_read  # media's package is heavy, and needs none of this

    found: list[str] = []
    todo = [value]
    while todo:
        v = todo.pop()
        if isinstance(v, str):
            text = v.strip()
            if text[:1] in ("{", "["):
                with contextlib.suppress(ValueError):
                    todo.append(json.loads(text))
                    continue
            if text and not REFERENCE.fullmatch(text):
                found.append(text)
        elif isinstance(v, list | tuple):
            todo += list(v)
        elif isinstance(v, dict):
            with contextlib.suppress(KeyError, TypeError, IndexError, AttributeError):
                found += [p for p in files_read(v) if isinstance(p, str)]
    return found


def _resolved(base: Path, given: list[str]) -> list[Path]:
    found: list[Path] = []
    for v in given:
        try:
            p = files.resolve(base, v)
        except ValueError:  # the node says what's wrong with it
            continue
        if p not in found:
            found.append(p)
    return found


def outside(base: Path, given: list[str]) -> list[str]:
    """Those of `given` that resolve outside the files folder, each once."""
    return [str(p) for p in _resolved(base, given) if _outside(base, p)]


def read_outside(value: Any, base: Path) -> list[str]:
    """The paths outside the files folder a value of a kind in `READ` names."""
    return outside(base, read_paths(value))


def paths_named(spec: NodeSpec, kwargs: dict[str, Any], base: Path) -> list[Path]:
    """The paths a node's path inputs name, as the node reads them: a file with the folder input
    it names (Load File's Folder and File) joined as one; and those its image, media, geometry
    and material inputs are given as paths (`read_paths`)."""
    joined = {i.folder for i in spec.inputs if i.subtype == "file_path" and i.folder}
    found: list[Path] = []
    for i in spec.inputs:
        v = kwargs.get(i.id)
        if _type_id(i.type) in READ and i.subtype not in PATHS:
            found += [p for p in _resolved(base, read_paths(v)) if p not in found]
            continue
        if i.subtype not in PATHS or i.id in joined or not isinstance(v, str):
            continue
        folder = kwargs.get(i.folder) if i.folder else None
        try:
            if isinstance(folder, str):
                p = files.join(base, folder, v)
            elif v.strip():
                p = files.resolve(base, v)
            else:
                continue
        except ValueError:  # the node says what's wrong with it
            continue
        if p not in found:
            found.append(p)
    return found


def outside_files(spec: NodeSpec, kwargs: dict[str, Any], base: Path) -> list[str]:
    """The paths a node's path inputs name outside the files folder (`paths_named`)."""
    return [str(p) for p in paths_named(spec, kwargs, base) if _outside(base, p)]


def reaches(node: Any, spec: NodeSpec, kwargs: dict[str, Any], base: Path) -> list[dict[str, str]]:
    """What a node about to run would read that a model's call asks about first: each path
    outside the files folder (`{"kind": "path", "path"}`), and what the node's own `reaches`
    gives (`{"kind": "secret", "name"}` for a secret variable)."""
    found = [{"kind": "path", "path": p} for p in outside_files(spec, kwargs, base)]
    own = getattr(node, "reaches", None)
    if callable(own):
        found += list(cast("list[dict[str, str]]", own(**kwargs)))
    return found
