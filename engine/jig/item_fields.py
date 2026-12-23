"""A List parameter's Item Field renamed in the values already given it
(docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field): the records of a
list, each keeping its value under the new name. Without the stores, so `operations/item_fields.py`
walks them and the tests read it alone. The editor's twin for a value it holds itself is
`renamedField` (src/lib/graph/list-items.ts)."""

from __future__ import annotations

from typing import Any


def plain(text: str) -> str:
    """A name as fields and parameters are matched by it: case, spaces, `_` and `-` aside."""
    return "".join(c for c in text.lower() if c not in " _-")


def _key(item: dict[Any, Any], name: str) -> Any:
    """The key a record keeps a field under: its own name, or one that matches it."""
    if name in item:
        return name
    want = plain(name)
    return next((k for k in item if plain(str(k)) == want), None)


def renamed_record(item: Any, old: str, new: str) -> Any:
    """A record with its field `old` kept under `new`, in its place, or the item itself when
    nothing changes: one that isn't a record, one without `old`, and one that has `new` already,
    whose `new` is the value read and whose `old` is left as it is, read by nothing (so renaming
    back puts every record back as it was)."""
    if not isinstance(item, dict):
        return item
    k = _key(item, old)
    if k is None or k == new:
        return item
    if plain(old) != plain(new) and _key(item, new) is not None:
        return item
    return {(new if key == k else key): v for key, v in item.items()}


def renamed_items(value: Any, old: str, new: str) -> Any:
    """A List's items with the field `old` renamed `new` in each record, or `value` itself when
    none changed. Anything but a list (text, which a List reads as its lines, or nothing) is left
    as it is."""
    if not isinstance(value, list):
        return value
    out: list[Any] | None = None
    for i, item in enumerate(value):
        got = renamed_record(item, old, new)
        if got is not item:
            if out is None:
                out = list(value)
            out[i] = got
    return value if out is None else out


def renamed_per_item(items: Any, pid: str, name: str, old: str, new: str) -> Any:
    """A Repeat's own items, each a record setting the widget's parameters by id or name (as
    `layout_filling._item_values` reads them), with the field renamed inside the list each gives
    the parameter `pid` (named `name`); `items` itself when none changed."""
    if not isinstance(items, list):
        return items
    out: list[Any] | None = None
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        k = _key(item, pid)
        if k is None:
            k = _key(item, name)
        if k is None:
            continue
        got = renamed_items(item[k], old, new)
        if got is not item[k]:
            if out is None:
                out = list(items)
            out[i] = {**item, k: got}
    return items if out is None else out
