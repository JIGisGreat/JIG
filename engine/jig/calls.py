"""A node's call: what it's given and what it returns, for the executor
(docs/graph/execution/running.md#pipeline)."""

from __future__ import annotations

import re
from typing import Any

from .compiler import FlatNode, Plan
from .messages import Said, msg, saying

# After a failed pass's error, its pass (docs/graph/zones/how-zones-run.md#running-a-zone).
PASS = ", in pass "


class Held(Exception):
    """A live run reached a slow or side-effect node with no cached result: it stops there, and
    the node is marked as needing a Run (docs/graph/execution/caching-and-live-runs.md#live-runs).
    Raised once the run's other branches have finished, naming every node held."""

    def __init__(self, paths: list[str]) -> None:
        super().__init__(", ".join(paths))
        self.paths = paths


class NodeError(Said, Exception):
    """A node's run failed: its path, and why, a message id with values (`messages.py`), or the
    message of the error it was raised for (`of`). Raised from a zone's pass, the passes it was
    in follow it, the outer zone's first ("…, in pass 0, in pass 2"), and the editor adds them
    to the message translated."""

    def __init__(
        self,
        path: str,
        text: str,
        /,
        passes: tuple[int, ...] = (),
        detail: str | None = None,
        **values: object,
    ):
        super().__init__(text, **values)
        self.path = path
        self.passes = passes
        # Python's own words for an error said in JIG's, kept for the log (Info's details).
        self.detail = detail
        self.message = str(self) + "".join(f"{PASS}{n}" for n in passes)
        self.args = (self.message,)

    def said(self) -> dict[str, Any]:
        return {**super().said(), **({"passes": list(self.passes)} if self.passes else {})}

    def in_pass(self, n: int) -> NodeError:
        """This error, from pass `n` of the zone it's in."""
        return NodeError(
            self.path, self.key, passes=(n, *self.passes), detail=self.detail, **self.values
        )

    @classmethod
    def of(cls, path: str, e: BaseException) -> NodeError:
        """For an error in a node's run: a message's own text and id, or another error's type
        and text, as code's errors read."""
        said = saying(e)
        if said is not None:
            values: dict[str, Any] = dict(said.values)
            return cls(path, said.key, **values)
        raw = f"{type(e).__name__}: {e}"
        plain = plain_words(e)
        return cls(path, plain, detail=raw) if plain else cls(path, raw)


# Python's own words for NaN or infinity where a whole number was wanted (`int(float("nan"))`,
# `round(inf)`), not any message that happens to mention them.
_PYTHON_NAN = re.compile(r"^cannot convert float (?:NaN|-?inf(?:inity)?) to integer(?: ratio)?$")


def plain_words(e: BaseException) -> str | None:
    """JIG's words for what Python's own errors of working something out mean, where its words
    are a library's (`OverflowError: (34, 'Numerical result out of range')`, `cannot convert
    float NaN to integer`); None for the rest, a script's own `ValueError` among them, whose text
    says what its author meant."""
    text = str(e)
    if isinstance(e, OverflowError):
        return msg("A number is too large to work with")
    if isinstance(e, ZeroDivisionError):
        return msg("A number was divided by zero")
    if isinstance(e, MemoryError):
        return msg("There isn't enough memory for it")
    if isinstance(e, ValueError | TypeError) and _PYTHON_NAN.match(text):
        return msg("A value isn't a number it can use (NaN or infinity)")
    return None


def items_returned(node: FlatNode, result: dict[str, Any]) -> dict[str, Any]:
    """A result with each output list's values, returned by name under the list's id, under
    their items' socket ids (docs/graph/nodes/item-lists.md#output-items)."""
    if not node.output_items:
        return result
    out = {k: v for k, v in result.items() if k not in node.output_items}
    for lid, its in node.output_items.items():
        given = result.get(lid)
        if not isinstance(given, dict):
            raise NodeError(
                node.path, "run() did not return {lid} as a dict of its items", lid=repr(lid)
            )
        missing = [name for _, name, _ in its if name not in given]
        if missing:
            raise NodeError(
                node.path,
                "run() did not return items {missing} of {lid}",
                missing=missing,
                lid=repr(lid),
            )
        out.update({sid: given[name] for sid, name, _ in its})
    return out


def lazy_inputs(node: FlatNode) -> dict[str, str | tuple[str, str]]:
    """A node's lazy inputs, as keys of `node.inputs`, each with what `needs()` names it by: an
    input's id, or an item's `(list id, item name)`."""
    found: dict[str, str | tuple[str, str]] = {i.id: i.id for i in node.spec.inputs if i.lazy}
    for lst in node.spec.items:
        if lst.lazy:
            found.update({sid: (lst.id, name) for sid, name in node.items.get(lst.id, [])})
    return found


def observed_outputs(plan: Plan) -> dict[str, set[str]]:
    """For each node, the outputs the run returns or shows whatever runs: the Group Output's,
    and a Preview's or watched node's. Previews never make a node run
    (docs/graph/execution/README.md# previews-are-observers), but an output one watches is computed
    when its node runs anyway."""
    used: dict[str, set[str]] = {}
    sources = [*plan.outputs.values(), *(s for s in plan.previews.values() if s is not None)]
    sources += [p.source for p in [*plan.probes, *(p for w in plan.watched.values() for p in w)]]
    for src in sources:
        if src.kind == "ref":
            used.setdefault(src.node, set()).add(src.output)
    return used


def asked(
    node: FlatNode,
    lazy: dict[str, str | tuple[str, str]],
    kwargs: dict[str, Any],
    pulled: frozenset,
) -> set[str]:
    """The keys of `node.inputs` its `needs()` asks for, called with `kwargs`, the lazy inputs not
    pulled None, and `pulled`, those pulled so far as it names them."""
    try:
        instance = node.spec.cls()
        instance.pulled = pulled  # a value pulled may be None too (docs/graph/nodes/README.md)
        wanted = instance.needs(**kwargs)
    except Exception as e:  # node code is user code, as in run()
        raise NodeError(
            node.path, "needs(): {type}: {error}", type=type(e).__name__, error=e
        ) from e
    # A list of its lazy inputs, or the run would quietly give the node Nones.
    if not isinstance(wanted, (list, tuple)):
        raise NodeError(
            node.path, "needs() returned {wanted}, not a list of lazy inputs", wanted=repr(wanted)
        )
    tokens = list(lazy.values())  # compared, not hashed: a value may not hash
    named = [tuple(w) if isinstance(w, list) else w for w in wanted]
    if unknown := [w for w in named if w not in tokens]:
        raise NodeError(
            node.path, "needs() asked for {unknown}, not a lazy input", unknown=repr(unknown[0])
        )
    return {k for k, token in lazy.items() if token in named}
