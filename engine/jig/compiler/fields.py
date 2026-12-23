"""Where a field may go (docs/graph/fields.md#where-a-field-goes), worked out on the plan as
Blender infers its sockets' shapes: an output is a field when it's always one (Position) or
when its node's field inputs are given one (Math), but for one worked out on another geometry
(Sample Index's Value), and a field linked into an input that takes one value, a zone's items or
the workflow's outputs is refused. The plan is flat, so groups are
looked through; zones' bodies are walked with a stack. `src/lib/graph/fields.ts` is the editor's
twin, for drawing the sockets' shapes."""

from __future__ import annotations

from ..fields.value import TYPES
from ..messages import Message
from ..node import TypeFrom
from .plan import FlatNode, Issue, Plan, Source, socket_of


def _takes(node: FlatNode) -> set[str]:
    """The inputs that take a field: those that say so, but one whose type a property gives
    and that type is no field's (a Switch of Text). A zone's step takes none."""
    if node.zone is not None:
        return set()
    out = set()
    for i in node.spec.inputs:
        if not i.field:
            continue
        if isinstance(i.type, TypeFrom):
            prop = next((p for p in node.spec.properties if p.id == i.type.property), None)
            chosen = node.properties.get(i.type.property, prop.default if prop else None)
            if chosen not in TYPES:
                continue
        out.add(i.id)
    return out


def _refused(node: FlatNode, key: str) -> Issue:
    sid = socket_of(key)
    inp = next((i for i in node.spec.inputs if i.id == sid), None)
    said = Message(
        "{node} takes one value in {socket}, not a field: link it to a node that works one out",
        node=node.label or node.spec.label,
        socket=inp.name if inp is not None else sid,
    )
    return Issue(said, path=node.path, socket=sid)


def field_issues(plan: Plan) -> list[Issue]:
    """The links that give a field where one can't go, in the plan and its zones' bodies."""
    found: set[tuple[str, str]] = set()
    issues: list[Issue] = []

    def given(src: Source) -> bool:
        return src.kind == "ref" and (src.node, src.output) in found

    # Each plan being walked, from where it's up to, and the zone step whose body it is.
    stack: list[tuple[Plan, int, FlatNode | None]] = [(plan, 0, None)]
    while stack:
        body, at, step = stack.pop()
        for k in range(at, len(body.order)):
            node = body.nodes[body.order[k]]
            takes = _takes(node)
            elsewhere = {i.id for i in node.spec.inputs if i.field_on}
            fed = False
            for key, src in node.inputs.items():
                if not given(src) or key.startswith("@"):  # what a body reads from outside
                    continue
                if socket_of(key) in takes:
                    fed = fed or socket_of(key) not in elsewhere
                else:
                    issues.append(_refused(node, key))
            for out in node.spec.outputs:
                if out.field == "source" or (out.field == "dependent" and fed):
                    found.add((node.path, out.id))
            if node.zone is not None:  # its body, then the rest of this plan
                stack.append((body, k + 1, step))
                stack.append((node.zone.body, 0, node))
                break
        else:  # a body walked: what its Output takes each pass
            if step is not None:
                issues += [_refused(step, sid) for sid, src in body.outputs.items() if given(src)]
    for sid, src in plan.outputs.items():
        if given(src):
            said = Message("The workflow's output {socket} can't be a field", socket=sid)
            issues.append(Issue(said, socket=sid))
    return issues
