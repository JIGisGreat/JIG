"""What the workflow format's steps share (docs/graph/model.md#versions-and-migration): new ids
for the nodes and links a step adds, in `migrate.py`, `migrate_fields.py`,
`migrate_materials.py` and `migrate_agents.py`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def fresher(ids: set[Any]) -> Callable[[str], str]:
    """A maker of ids a group hasn't, `<base>_1`, `<base>_2`…, each added to `ids` as it's
    made."""

    def fresh(base: str) -> str:
        i = 1
        while f"{base}_{i}" in ids:
            i += 1
        ids.add(f"{base}_{i}")
        return f"{base}_{i}"

    return fresh
