"""Node types looked up, as an agent building a workflow needs them
(docs/ai/building-workflows.md#looking-up-node-types): found by words, and each described as
`/api/nodes` gives it to the editor."""

from __future__ import annotations

import re
from functools import cache
from typing import TYPE_CHECKING, Any

from .. import matching
from ..workflow_writing import alike
from .base import NotFound, OperationsBase

if TYPE_CHECKING:
    from ..registry import Registry

# The end of a description's first sentence.
SENTENCE = re.compile(r"(?<=[.!?])\s")


class NodeTypeOps(OperationsBase):
    def find_node_types(self, query: str = "", limit: int = 20) -> list[dict[str, Any]]:
        """Node types by words, as the Add menu's search finds them: each word in the label, the
        id, the category, the words it's also known by or the description. Each found has its
        id, label, category and the first sentence of its description, the closest first; with
        no words, every type in the registry's order. A legacy one isn't found. At most
        `limit`."""
        reg = self._node_types()
        found = []
        for k, spec in enumerate(reg.nodes.values()):
            if spec.legacy:  # what another node now does
                continue
            text = reg.text(spec.description)
            known = " ".join((spec.id, spec.category, *spec.search))
            score = matching.score(query, spec.label, known, text)
            if score:
                found.append((-score, k, spec.id, text))
        found.sort()
        out = []
        for _, _, type_id, text in found[: max(1, limit)]:
            spec = reg.nodes[type_id]
            first = SENTENCE.split(" ".join(text.split()), maxsplit=1)[0]
            out.append(
                {
                    "id": spec.id,
                    "label": spec.label,
                    "category": spec.category,
                    "description": first,
                }
            )
        return out

    def describe_node_type(self, type_id: str) -> dict[str, Any]:
        """A node type as the editor is given it (docs/graph/nodes/README.md): its label,
        description, properties, inputs and outputs with their ids, types, options and defaults, and
        its item lists. Named by its id, or its label when no id is."""
        reg = self._node_types()
        wanted = type_id.strip()
        spec = reg.nodes.get(wanted)
        if spec is None:
            labelled = [s for s in reg.nodes.values() if s.label.lower() == wanted.lower()]
            spec = labelled[0] if len(labelled) == 1 else None
        if spec is None:
            raise NotFound(
                "There's no node type {type}. {fix}", type=repr(wanted), fix=alike(wanted, reg)
            )
        return reg.described(spec)

    def _node_types(self) -> Registry:
        # An engine's operations always have the node types; tests' may not.
        return self.registry or _builtin_types()

    def _node_label(self, type_id: str) -> str:
        spec = self.registry.nodes.get(type_id) if self.registry else None
        return spec.label if spec else type_id


@cache
def _builtin_types() -> Registry:
    from ..registry import default_registry

    return default_registry()
