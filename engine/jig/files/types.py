"""Load Folder's Types (docs/editors/file-browser/nodes.md): the extensions a listing keeps or
leaves out, as a person or a model writes them."""

from __future__ import annotations

from collections.abc import Iterable

# What a person or a model writes for every type: none of them is an extension.
EVERY_TYPE = frozenset({"all", "any", "*", "*.*", ".*"})


def _type_entries(types: str | Iterable[str]) -> set[str]:
    parts = (
        types.replace(";", ",").replace(" ", ",").split(",") if isinstance(types, str) else types
    )
    return {t.strip().lower() for t in parts if t.strip()}


def names_every_type(types: str | Iterable[str]) -> bool:
    """Whether `types` names every type: `all`, `any`, `*`, `*.*` or `.*`, alone or among others."""
    return not EVERY_TYPE.isdisjoint(_type_entries(types))


def parse_types(types: str | Iterable[str]) -> set[str]:
    """`"md, .txt;*.JSON"` → `{"md", "txt", "json"}`: extensions, compared without case. Empty,
    no filter, when it names every type (`names_every_type`), even among extensions."""
    entries = _type_entries(types)
    if not EVERY_TYPE.isdisjoint(entries):
        return set()
    # A glob with more than one dot (`*.tar.gz`) is its last extension, `gz`: what JIG compares
    # (`paths.extension`).
    return {e for e in (t.rpartition(".")[2].lstrip("*") for t in entries) if e}
