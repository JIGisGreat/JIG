"""Media as references (docs/graph/images/image-values.md#media-as-references): a recipe given to a
model in a tool's result is `media:<id>`, its canonical JSON kept in the cache's `media/`, so a
model passes it on whole rather than dropping its steps or retyping them wrong. Between nodes the
value is still the recipe; only the edge where a model sees it uses references."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from .. import references
from .reading import Invalid

PREFIX = "media:"
GONE = "The Media {ref} is gone: run the tool that made it again"


def media_id(value: str) -> str | None:
    """The id of a reference, `media:<id>`, or None if `value` isn't one."""
    return references.ref_id(value, PREFIX)


def ids_in(text: str) -> set[str]:
    return references.ids_in(text, PREFIX)


def canonical(recipe: Any) -> bytes:
    """A recipe's JSON with its keys in order, so the same recipe is always the same file."""
    return json.dumps(recipe, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class Recipes(references.Kept):
    """The recipes in the cache given to models, and a chat's copies of those its messages name."""

    def put(self, recipe: Any) -> str:
        """Keep a recipe, returning its reference."""
        data = canonical(recipe)
        found = references.content_id(data)
        self.write(self.folder / f"{found}.json", data)
        return PREFIX + found

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        """The file of an id: in the cache, then the folders in `also` (a chat's)."""
        if not references.ID.fullmatch(found):
            return None
        for folder in (self.folder, *also):
            path = folder / f"{found}.json"
            if path.is_file():
                return path
        return None

    def get(self, found: str, also: Iterable[Path] = ()) -> Any:
        """The recipe of an id, or None when it's gone; using it sets its time."""
        path = self.find(found, also)
        if path is None:
            return None
        try:
            recipe = json.loads(path.read_bytes())
        except (OSError, ValueError):
            return None
        self.touch(path)
        return recipe


def resolved(value: Any, find: Callable[[str], Any]) -> Any:
    """A model's Media with each reference in it, `media:<id>`, as its recipe: alone, in a list
    or inside a recipe (Concatenate's parts, Mix Audio's), or in JSON text. A reference that's
    gone is an error saying so. Walked with a stack, however deep."""
    if isinstance(value, str) and value.strip()[:1] in ("{", "[") and PREFIX in value:
        with contextlib.suppress(ValueError):
            value = json.loads(value)
    out: dict[str, Any] = {}
    todo: list[tuple[Any, Any, Any]] = [(value, out, "media")]
    while todo:
        given, into, key = todo.pop()
        if isinstance(given, str) and (found := media_id(given)) is not None:
            recipe = find(found)
            if recipe is None:
                raise Invalid(GONE.format(ref=given.strip()))
            into[key] = recipe
        elif isinstance(given, dict):
            into[key] = dict(given)
            todo += [(v, into[key], k) for k, v in given.items()]
        elif isinstance(given, list):
            into[key] = list(given)
            todo += [(v, into[key], i) for i, v in enumerate(given)]
        else:
            into[key] = given
    return out["media"]
